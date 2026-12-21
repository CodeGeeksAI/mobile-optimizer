"""Owner-facing trash management without ADB or an attached phone."""

import io
import json
import sys
import time
from pathlib import Path

import pytest

from fakes import FakePhone
from mobopt import trash
from mobopt.cli import main
from test_deletion import screenshot, selected

SERIAL = "FAKE123"
START = 1723456789
DAY = 86400


@pytest.fixture
def cli(capsys):
    def invoke(*args, serial=SERIAL, command="trash", code=0):
        status = main(["--serial", serial, "--json", command, *map(str, args)])
        output = capsys.readouterr()
        assert status == code, output.err
        return output.err if code else json.loads(output.out)["data"]

    return invoke


@pytest.fixture
def disk(tmp_path, cli, monkeypatch):
    folder = tmp_path / "Disk"
    folder.mkdir()
    phone = FakePhone({screenshot(0): b"example"})
    monkeypatch.setattr(time, "time", lambda: START)
    with monkeypatch.context() as setup:
        setup.setattr("mobopt.deletion.select_device", lambda serial: phone)
        setup.setattr(sys, "stdin", io.StringIO(json.dumps(selected(phone))))
        plan = cli("plan", "--dest", folder, command="delete")
        cli(
            "run",
            "--plan",
            plan["plan"],
            "--confirm",
            "--allow-media",
            command="delete",
        )
    monkeypatch.setenv("PATH", "")
    (record,) = trash.records(SERIAL)
    return folder, Path(record["path"]), cli("list")["volumes"][0]["id"]


def apply(cli, *args):
    preview = cli(*args)
    assert preview["status"] == "preview"
    return cli(*args, "--review", preview["review"], "--confirm")


def trash_recovery(cli):
    # A later retention change may sort ahead of the original trash entry.
    entries = cli(command="journal")["entries"]
    (original,) = [row for row in entries if row["action"] == "trash"]
    return original["recovery"]


@pytest.mark.parametrize("days", [7, 15, 30, 60, 90])
def test_exact_expiry(cli, disk, monkeypatch, days):
    folder, source, volume = disk
    neighbor = source.parent / "other.bin"
    neighbor.write_bytes(source.read_bytes())
    assert cli("list")["volumes"][0]["days"] == "30"
    assert cli("list", serial="OTHER")["volumes"] == []
    apply(cli, "retention", "--volume", volume, "--days", days)
    action = ("expire", "--volume", volume)
    monkeypatch.setattr(time, "time", lambda: START + days * DAY - 1)
    assert apply(cli, *action)["count"] == 0
    monkeypatch.setattr(time, "time", lambda: START + days * DAY)
    assert cli("list")["volumes"][0]["items"][0]["eligible"]
    assert cli(*action)["bytes"] == len(source.read_bytes())
    assert trash_recovery(cli)
    assert apply(cli, *action)["items"][0]["outcome"] == "expired"
    assert not source.exists() and neighbor.read_bytes() == b"example"
    result = cli("list")["volumes"][0]
    assert result["recoverable"] == result["used_bytes"] == 0
    assert result["items"][0]["status"] == "expired"
    assert trash_recovery(cli) is False


def test_manual_and_offline(cli, disk, monkeypatch):
    folder, source, volume = disk
    apply(cli, "retention", "--volume", volume, "--days", "manual")
    monkeypatch.setattr(time, "time", lambda: START + 900 * DAY)
    assert apply(cli, "expire", "--volume", volume)["count"] == 0
    assert cli("retention", "--volume", volume, "--days", "7")["count"] == 1
    assert cli("list")["volumes"][0]["items"][0]["expires_at"] is None
    action = ("empty", "--volume", volume)
    preview = cli(*action)
    cli(*action, "--confirm", code=2)
    assert source.exists()
    moved = folder.rename(folder.with_name("Offline"))
    folder.mkdir()
    result = cli("list")["volumes"][0]
    assert not result["available"]
    assert result["recoverable"] is result["used_bytes"] is None
    assert result["items"][0]["status"] == "unavailable"
    assert trash_recovery(cli) is None
    cli(*action, "--confirm", "--review", preview["review"], code=2)
    folder.rmdir()
    moved.rename(folder)
    assert apply(cli, *action)["items"][0]["outcome"] == "emptied"


def test_failed_purge_and_substitution(cli, disk, monkeypatch):
    folder, source, volume = disk
    action = ("empty", "--volume", volume)
    unlink = Path.unlink

    def fail(path, **kwargs):
        if path == source:
            raise OSError("read only")
        unlink(path, **kwargs)

    monkeypatch.setattr(Path, "unlink", fail)
    preview = cli(*action)
    args = (*action, "--confirm", "--review", preview["review"])
    assert cli(*args)["status"] == "partial"
    cli(*args, code=2)
    assert source.read_bytes() == b"example"
    assert cli("list")["volumes"][0]["recoverable"] == 1
    assert any(
        e["status"] == "failed" and e["recovery"]
        for e in cli(command="journal")["entries"]
    )
    preview = cli(*action)
    neighbor = source.rename(source.with_name("neighbor"))
    source.symlink_to(neighbor)
    cli(*action, "--confirm", "--review", preview["review"], code=2)
    assert cli(*action)["count"] == 0
    assert source.is_symlink() and neighbor.read_bytes() == b"example"


def recover_args(cli, folder):
    item = cli("list")["volumes"][0]["items"][0]
    return "recover", "--record", item["id"], "--dest", folder


def test_recover_offline_and_never_overwrite(cli, disk, tmp_path):
    folder, source, volume = disk
    action = recover_args(cli, tmp_path)
    preview = cli(*action)
    target = tmp_path.resolve() / Path(screenshot(0)).name
    assert preview["destination"] == str(target) and not target.exists()
    assert preview["outcome"] == "ready" and source.read_bytes() == b"example"
    cli(*action, "--confirm", code=2)
    cli(*action, "--review", preview["review"], "--confirm", serial="OTHER", code=2)
    target.write_bytes(b"other")
    assert cli(*action)["status"] == "blocked"
    collision = cli(*action, "--confirm", "--review", preview["review"])
    assert collision["outcome"] == "collision" and collision["status"] == "failed"
    assert target.read_bytes() == b"other" and source.read_bytes() == b"example"
    target.unlink()
    assert apply(cli, *action)["outcome"] == "recovered"
    assert target.read_bytes() == source.read_bytes() == b"example"
    entries = [e for e in cli(command="journal")["entries"] if e["action"] == "recover"]
    assert {e["status"] for e in entries} == {"failed", "complete"}
    assert all(e["recovery"] and e["detail"] == str(target) for e in entries)


@pytest.mark.parametrize(
    "failure", ["interrupted", "hash", "unplugged", "missing", "corrupt", "expired"]
)
def test_failed_recovery(cli, disk, monkeypatch, tmp_path, failure):
    folder, source, volume = disk
    action = recover_args(cli, tmp_path)
    preview = cli(*action)

    def interrupt(src, dst):
        dst.write(b"changed")
        if failure == "interrupted":
            raise OSError("interrupted")

    monkeypatch.setattr("mobopt.recovery.shutil.copyfileobj", interrupt)
    if failure == "unplugged":
        folder.rename(folder.with_name("disconnected"))
    elif failure == "missing":
        source.unlink()
    elif failure == "corrupt":
        source.write_bytes(b"changed")
    elif failure == "expired":
        monkeypatch.setattr(time, "time", lambda: START + 31 * DAY)
        apply(cli, "expire", "--volume", volume)
    result = cli(*action, "--review", preview["review"], "--confirm")
    expected = {
        "hash": "unverified",
        "interrupted": "failed",
        "unplugged": "unavailable",
        "expired": "expired_copy",
    }
    assert result["status"] == "failed" and result["outcome"] == expected.get(
        failure, failure
    )
    assert not Path(preview["destination"]).exists() and not list(
        tmp_path.glob(".mobopt-*")
    )
    if failure in {"hash", "interrupted"}:
        assert source.read_bytes() == b"example"
        assert cli("list")["volumes"][0]["recoverable"] == 1
    else:
        status = "unavailable" if failure == "unplugged" else failure
        assert cli("list")["volumes"][0]["items"][0]["status"] == status


def test_recovery_rechecks_disk_and_destination(cli, disk, tmp_path):
    folder, source, volume = disk
    dest = tmp_path / "Output"
    dest.mkdir()
    action = recover_args(cli, dest)
    preview = cli(*action)
    dest.rename(tmp_path / "Gone")
    dest.mkdir()
    cli(*action, "--confirm", "--review", preview["review"], code=2)
    assert not list(dest.iterdir()) and source.read_bytes() == b"example"
