"""Simulate exact screenshot deletion through the approved CLI surface."""

import io
import json
import sys
from pathlib import Path

import pytest

from fakes import MODIFIED, FakePhone
from mobopt import runlog, selection, transfer_plan, trash
from mobopt.android.browser import file_id
from mobopt.cli import main
from mobopt.errors import OptimizerError


def screenshot(n):
    return f"/sdcard/Pictures/Screenshots/Screenshot_{n}.png"


def selected(phone):
    files = [
        dict(
            id=file_id(phone.serial, path),
            path=path,
            size=len(content),
            modified=MODIFIED,
        )
        for path, content in phone.files.items()
    ]
    return selection.edit(
        dict(
            serial=phone.serial,
            action="select-matching",
            files=files,
            scan_status="complete",
        )
    )


@pytest.fixture
def phone(monkeypatch):
    device = FakePhone({screenshot(i): bytes([i]) for i in range(2)})
    monkeypatch.setattr("mobopt.deletion.select_device", lambda serial: device)
    return device


@pytest.fixture
def cli(capsys, monkeypatch, phone):
    def invoke(*args, request=None, code=0):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
        result = main(["--serial", phone.serial, "--json", "delete", *map(str, args)])
        output = capsys.readouterr()
        assert result == code, output.err
        return output.err if code else json.loads(output.out)["data"]

    return invoke


def apply(cli, plan, *args, code=0):
    return cli(
        "run", "--plan", plan["plan"], "--allow-media", "--confirm", *args, code=code
    )


def test_reviewed_338_screenshots_and_3_late_arrivals(cli, phone, optimizer_home):
    phone.files = {screenshot(i): f"image-{i}".encode() for i in range(348)}
    marked = selected(phone)
    for i in range(10):
        marked = selection.edit(
            dict(
                serial=phone.serial,
                action="unmark",
                selection=marked,
                id=file_id(phone.serial, screenshot(i)),
            )
        )
    preview = cli("plan", request=marked)
    assert preview["count"] == 338 and preview["mode"] == "trash"
    assert Path(preview["destination"]) == optimizer_home.resolve() / trash.FOLDER
    assert not Path(preview["destination"]).exists()
    assert cli("run", "--plan", preview["plan"], "--allow-media")["status"] == "dry_run"
    cli("run", "--plan", preview["plan"], "--confirm", code=2)
    assert len(phone.files) == 348 and not runlog.read_journal()
    for i in range(348, 351):
        phone.files[screenshot(i)] = b"new"
    result = apply(cli, preview)
    assert result["removed"] == 338 and result["outstanding"] == 0
    assert set(phone.files) == {screenshot(i) for i in [*range(10), 348, 349, 350]}
    records = list(trash.records(phone.serial))
    assert len(records) == 338 and len(runlog.read_journal()) == 338
    for record in records:
        i = int(record["item"]["path"].split("_")[-1].split(".")[0])
        assert Path(record["path"]).read_bytes() == f"image-{i}".encode()
        assert record["serial"] == phone.serial and record["plan"] == preview["plan"]


def test_replaced_file_and_external_trash(cli, phone, tmp_path):
    target = tmp_path / "Disk"
    target.mkdir()
    preview = cli("plan", "--dest", target, request=selected(phone))
    phone.files[screenshot(0)] = b"?"
    result = apply(cli, preview)
    assert result["removed"] == result["outstanding"] == 1
    assert result["items"][0]["outcome"] == "changed"
    assert phone.files == {screenshot(0): b"?"}
    (record,) = trash.records(phone.serial)
    assert Path(record["path"]).is_relative_to(target.resolve())
    path = trash.catalog(phone.serial) / (record["id"] + ".json")
    path.write_text(path.read_text().replace("Screenshot_1", "Screenshot_9"))
    with pytest.raises(OptimizerError):
        trash.load_record(phone.serial, record["id"])


@pytest.mark.parametrize("reason", ["full", "unavailable", "unverified"])
def test_failed_trash_never_falls_back(cli, phone, tmp_path, monkeypatch, reason):
    target = tmp_path / "Disk"
    target.mkdir()
    preview = cli("plan", "--dest", target, request=selected(phone))
    if reason == "full":
        monkeypatch.setattr(transfer_plan, "available", lambda _: 0)
    elif reason == "unavailable":
        target.rename(tmp_path / "lost")
        target.mkdir()
    else:
        phone.corrupt_on_pull.add(screenshot(0))
    result = apply(cli, preview)
    assert result["removed"] == 0 and result["outstanding"] == len(phone.files) == 2
    assert not list(trash.records(phone.serial))
    assert [json.loads(e["detail"])["outcome"] for e in runlog.read_journal()] == [
        reason,
        "pending",
    ]


def test_recovery_record_precedes_removal_even_when_reply_is_lost(
    cli, phone, monkeypatch
):
    from mobopt.android.adb import AdbError

    preview = cli("plan", request=selected(phone))
    shell = phone.shell

    def interrupt(command, **kwargs):
        if "then echo removed" in command:
            (record,) = trash.records(phone.serial)
            (entry,) = runlog.read_journal(phone.serial)
            assert json.loads(entry["detail"])["record"] == record["id"]
            assert (
                Path(record["path"]).read_bytes() == phone.files[record["item"]["path"]]
            )
            shell(command, **kwargs)
            raise AdbError("lost USB")
        return shell(command, **kwargs)

    monkeypatch.setattr(phone, "shell", interrupt)
    result = apply(cli, preview)
    assert (
        result["items"][0]["removal"] == "uncertain"
        and result["items"][1]["outcome"] == "pending"
    )
    assert screenshot(1) in phone.files
    (record,) = trash.records(phone.serial)
    assert Path(record["path"]).read_bytes() == bytes([0])
    from mobopt import activity

    history = activity.report(phone.serial).data
    assert history["summary"]["partial"] == 1
    copied = next(row for row in history["entries"] if row["outcome"] == "copied")
    assert copied["removal"] == "uncertain" and copied["recovery"] is True
    assert copied["measured_change_bytes"] == result["measured_change_bytes"] == 0


def test_permanent_has_no_fallback_and_needs_mode_device_and_both_confirmations(
    cli, phone
):
    selection_data = selected(phone)
    safe = cli("plan", request=selection_data)
    apply(cli, safe, "--permanent", code=2)
    preview = cli("plan", "--permanent", request=selection_data)
    assert preview["mode"] == "permanent" and preview["destination"] is None
    apply(cli, preview, code=2)
    assert (
        cli("run", "--plan", preview["plan"], "--permanent", "--allow-media")["status"]
        == "dry_run"
    )
    apply_args = ("run", "--plan", preview["plan"], "--permanent", "--confirm")
    cli(*apply_args, code=2)
    phone.serial = "FAKE456"
    apply(cli, preview, "--permanent", code=2)
    phone.serial = "FAKE123"
    assert len(phone.files) == 2 and not runlog.read_journal()
    phone.undeletable.add(screenshot(0))
    result = apply(cli, preview, "--permanent")
    assert result["removed"] == 1 and result["outstanding"] == 1
    assert [i["outcome"] for i in result["items"]] == ["refused", "removed"]
    assert phone.files == {screenshot(0): bytes([0])}
    assert not list(trash.records(phone.serial))
    entries = runlog.read_journal()
    assert [entry["action"] for entry in entries] == ["delete", "delete"]
    assert [json.loads(e["detail"])["removal"] for e in entries] == [
        "refused",
        "removed",
    ]
    assert all(not json.loads(e["detail"])["recovery"] for e in entries)
    apply(cli, preview, "--permanent", code=2)


def test_permanent_guards_exclusions_missing_changes_and_tamper(cli, phone):
    phone.files.update({screenshot(2): b"third", screenshot(3): b"fourth"})
    snapshot = selection.edit(
        dict(
            serial=phone.serial,
            action="unmark",
            id=file_id(phone.serial, screenshot(0)),
            selection=selected(phone),
        )
    )
    preview = cli("plan", "--permanent", request=snapshot)
    path = transfer_plan.directory(phone.serial) / preview["plan"] / "plan.json"
    original = path.read_bytes()
    path.write_bytes(original.replace(b"Screenshot_1", b"Screenshot_0"))
    apply(cli, preview, "--permanent", code=2)
    path.write_bytes(original)
    phone.files[screenshot(4)] = b"new"
    phone.files[screenshot(1)] = b"?"
    del phone.files[screenshot(2)]
    result = apply(cli, preview, "--permanent")
    assert [item["outcome"] for item in result["items"]] == [
        "changed",
        "missing",
        "removed",
    ]
    assert set(phone.files) == {screenshot(0), screenshot(1), screenshot(4)}
    assert not list(trash.records(phone.serial))


def test_permanent_rejects_private_and_unproven_originals(cli, phone, monkeypatch):
    snapshot = selected(phone)
    private = "/sdcard/Android/data/secret"
    snapshot["files"][0].update(path=private, id=file_id(phone.serial, private))
    cli("plan", "--permanent", request=snapshot, code=2)
    shell = phone.shell
    monkeypatch.setattr(
        phone,
        "shell",
        lambda command, **kwargs: (
            "" if command.startswith("sha256sum") else shell(command, **kwargs)
        ),
    )
    preview = cli("plan", "--permanent", request=selected(phone))
    assert apply(cli, preview, "--permanent")["removed"] == 0
    assert len(phone.files) == 2


def test_temporary_progress_and_one_probe_per_path(phone, monkeypatch, capsys):
    first = "/sdcard/Download/one's copy.tmp"
    second = "/sdcard/Download/second.temp"
    phone.files = {first: b"first", second: b"second"}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(selected(phone))))

    def invoke(*args):
        assert (
            main(
                [
                    "--serial",
                    phone.serial,
                    "--json",
                    "delete",
                    *args,
                    "--permanent",
                    "--phases",
                ]
            )
            == 0
        )
        output = capsys.readouterr()
        report = json.loads(output.out)["data"]
        events = [json.loads(line) for line in output.err.splitlines()]
        assert [event["done"] for event in events] == [0, 1, 2]
        for event in events:
            assert event == dict(
                serial=phone.serial,
                plan=None if args[0] == "plan" else report["plan"],
                done=event["done"],
                count=2,
                phase="source" if args[0] == "plan" else "remove",
            )
        return report

    preview = invoke("plan")
    assert [row["outcome"] for row in preview["items"]] == ["ready", "ready"]
    assert len(phone.commands) == 2
    assert all(c.startswith("check_temp()") for c in phone.commands)
    assert len(phone.files) == 2
    phone.files[first] = b"other"  # same size and mtime, different content
    result = invoke("run", "--plan", preview["plan"], "--confirm", "--allow-media")
    assert result["removed"] == 1
    assert phone.files == {first: b"other"}
    assert [row["outcome"] for row in result["items"]] == ["changed", "removed"]


@pytest.mark.parametrize(
    "reply", ["missing", "bad", "1:2:3:4:5\n" + "a" * 64 + "\n1:2:3:4:6"]
)
def test_temporary_missing_or_unproven_never_becomes_ready(
    cli, phone, monkeypatch, reply
):
    phone.files = {"/sdcard/Download/test.tmp": b"x"}
    monkeypatch.setattr(phone, "shell", lambda *args, **kwargs: reply)
    preview = cli("plan", "--permanent", request=selected(phone))
    assert preview["items"][0]["outcome"] in {"missing", "changed", "unverified"}
