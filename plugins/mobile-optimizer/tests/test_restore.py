"""Only a confirmed, verified trash entry may create a file on the original phone."""

import io
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from fakes import FakePhone
from mobopt import runlog, selection, transfer_plan, trash
from mobopt.android import adb, restore
from mobopt.errors import OptimizerError
from mobopt.cli import main
from test_deletion import selected

SERIAL = FakePhone.serial
FILE = "/sdcard/Pictures/Owner's $photo $(false).png"
CONTENT = b"\x00\xff\n\x1a\r\nexample"


@pytest.fixture
def cli(capsys):
    def invoke(*args, serial=SERIAL, command="trash", code=0):
        status = main(["--serial", serial, "--json", command, *args])
        output = capsys.readouterr()
        assert status == code, output.err
        return output.err if code else json.loads(output.out)["data"]

    return invoke


@pytest.fixture
def entry(cli, monkeypatch):
    phone = FakePhone({FILE: CONTENT})
    monkeypatch.setattr("mobopt.deletion.select_device", lambda serial: phone)
    # This synthetic PNG has no photo origin. The owner marks it individually
    # before the recoverable deletion that creates the restore fixture.
    files = selected(phone)["files"]
    marked = selection.edit(
        dict(serial=phone.serial, action="mark", files=files, id=files[0]["id"])
    )
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(marked)))
    plan = cli("plan", command="delete")
    result = cli(
        "run", "--plan", plan["plan"], "--confirm", "--allow-media", command="delete"
    )
    assert result["removed"] == 1 and not phone.files
    record = trash.load_record(SERIAL, result["items"][0]["record"])
    return ("restore", "--record", record["id"]), Path(record["path"])


@pytest.fixture
def phone(monkeypatch, tmp_path):
    """Run the actual Android guards against a disposable simulated shared root."""
    if os.name == "nt":
        pytest.skip("shell fixture requires a Unix shell")
    root = tmp_path / "sdcard"
    folder = root / "Pictures"
    folder.mkdir(parents=True)
    target = folder / Path(FILE).name
    shell = subprocess.run

    def simulate(args, **kwargs):
        assert args[:4] == ["simulated-adb", "-s", SERIAL, "shell"]
        command = args[-1]
        assert command.startswith("root=/sdcard\n")
        if "stdin" in kwargs:
            assert args[4] == "-T" and "set -C" in command
            assert 'sha256sum < "$file"' in command
        else:
            assert "cat >" not in command
        script = command.replace("root=/sdcard", "root=" + shlex.quote(str(root)), 1)
        if sys.platform == "darwin":
            script = script.replace("sha256sum", "shasum -a 256")
        return shell(["/bin/sh", "-c", script], **kwargs)

    monkeypatch.setattr(adb, "adb_executable", lambda: "simulated-adb")
    monkeypatch.setattr(
        adb, "attached_devices", lambda: [adb.AttachedDevice(SERIAL, "device")]
    )
    monkeypatch.setattr(subprocess, "run", simulate)
    return target


def confirm(cli, action):
    preview = cli(*action)
    assert preview["status"] == "preview"
    return *action, "--confirm", "--review", preview["review"]


def test_read_only_until_explicit_one_time_approval(cli, entry, phone):
    action, source = entry
    assert cli("list")["volumes"][0]["items"][0]["status"] == "available"
    cancelled = cli(*action)
    assert cancelled["path"] == cancelled["destination"] == FILE
    assert cancelled["serial"] == SERIAL and cancelled["size"] == len(CONTENT)
    assert cancelled["outcome"] == "ready" and cancelled["review"]
    cli(*action, "--confirm", code=2)
    assert not phone.exists() and len(runlog.read_journal()) == 1
    approved = confirm(cli, action)
    cli(*approved, serial="OTHER", code=2)
    assert not phone.exists()
    result = cli(*approved)
    assert result["status"] == "complete" and result["outcome"] == "restored"
    assert phone.read_bytes() == source.read_bytes() == CONTENT
    cli(*approved, code=2)
    assert cli(*action)["status"] == "blocked"
    assert cli(*action)["review"] is None
    entries = [e for e in cli(command="journal")["entries"] if e["action"] == "restore"]
    assert len(entries) == 1 and entries[0]["recovery"]
    assert entries[0]["status"] == "complete" and entries[0]["detail"] == FILE


@pytest.mark.parametrize(
    "reason",
    [
        "collision",
        "parent_link",
        "missing_folder",
        "dangling",
        "race",
        "disconnected",
        "wrong_phone",
        "interrupted",
        "changed",
        "different_inode",
        "hash_mismatch",
    ],
)
def test_failure_never_overwrites_or_purges(
    cli, entry, phone, monkeypatch, tmp_path, reason
):
    action, source = entry
    approved = confirm(cli, action)
    expected = "collision"
    if reason == "collision":
        phone.write_bytes(b"replacement")
    elif reason in {"parent_link", "missing_folder"}:
        original = phone.parent.rename(tmp_path / "Moved")
        if reason == "parent_link":
            phone.parent.symlink_to(original)
        expected = "folder_unavailable"
    elif reason == "dangling":
        phone.symlink_to(tmp_path / "other")
    elif reason in {"disconnected", "wrong_phone"}:
        attached = (
            [] if reason == "disconnected" else [adb.AttachedDevice("OTHER", "device")]
        )
        monkeypatch.setattr(adb, "attached_devices", lambda: attached)
        expected = "phone_unavailable"
    elif reason == "changed":
        source.write_bytes(b"x" * len(CONTENT))
        expected = "corrupt"
    elif reason == "different_inode":
        source.rename(tmp_path / "original")
        source.write_bytes(CONTENT)
        expected = "changed"
    else:
        run = subprocess.run

        def interrupt(args, **kwargs):
            if "stdin" in kwargs:
                if reason == "interrupted":
                    raise subprocess.TimeoutExpired(args, 1)
                if reason == "race":
                    # Simulate another writer *after* the presence check.
                    args[-1] = args[-1].replace(
                        "set -C", 'printf replacement > "$file"\nset -C'
                    )
                else:
                    args[-1] = args[-1].replace('cat > "$file"', 'printf bad > "$file"')
            return run(args, **kwargs)

        monkeypatch.setattr(subprocess, "run", interrupt)
        expected = "unverified"
    result = cli(*approved)
    assert result["status"] == "failed" and result["outcome"] == expected
    cli(*approved, code=2)
    if reason in {"collision", "race"}:
        assert phone.read_bytes() == b"replacement"
    elif reason == "hash_mismatch":
        assert phone.read_bytes() == b"bad"
    else:
        assert not phone.exists()
    assert not (tmp_path / "other").exists()
    if reason != "changed":
        assert source.read_bytes() == CONTENT
    journal = [e for e in cli(command="journal")["entries"] if e["action"] == "restore"]
    assert len(journal) == 1 and journal[0]["status"] == "failed"


def test_reject_altered_or_invented_records(cli, entry, monkeypatch):
    action, source = entry
    monkeypatch.setenv("PATH", "")
    path = trash.catalog(SERIAL) / (action[-1] + ".json")
    record = json.loads(path.read_bytes())
    record["item"]["path"] = "/sdcard/Android/data/forbidden"
    path.write_text(json.dumps(record))
    cli(*action, code=2)
    record["item"]["path"] = FILE
    record["stored_at"] += 1
    forged = transfer_plan.fingerprint(record)
    transfer_plan.write_json(path.with_name(forged + ".json"), record)
    cli("restore", "--record", forged, code=2)
    assert source.read_bytes() == CONTENT and len(runlog.read_journal()) == 1


@pytest.mark.parametrize(
    "path",
    [
        "/sdcard/Android/data/a",
        "/sdcard/../data/x",
        "/storage/emulated/0/a",
        "/sdcard/Android/obb/cache",
        "/data/x",
        "/sdcard//folder",
        "/sdcard/a\nx",
    ],
)
def test_write_boundary_rejects_nonpublic_paths(path):
    with pytest.raises(OptimizerError):
        restore._destination(path)
