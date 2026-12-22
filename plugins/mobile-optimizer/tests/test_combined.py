"""A single request must never turn into a single authority to remove files."""

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from fakes import MODIFIED, FakePhone
from mobopt import runlog, transfer_plan, trash
from mobopt.android.adb import AdbError
from mobopt.android.browser import file_id
from mobopt.cli import main

PHOTO = "/sdcard/DCIM/Camera/IMG_20230101.jpg"
OTHER = "/sdcard/DCIM/Camera/IMG_20230102.jpg"
SCREEN = "/sdcard/Pictures/Screenshots/Screenshot_20230101.png"
SECOND = "/sdcard/Pictures/Screenshots/Screenshot_20230102.png"
OLD = "/sdcard/DCIM/Camera/IMG_20220101.jpg"


@pytest.fixture
def phone(monkeypatch):
    device = FakePhone(
        {PHOTO: b"one", OTHER: b"two", SCREEN: b"three", SECOND: b"four", OLD: b"old"}
    )
    monkeypatch.setattr("mobopt.transfer.select_device", lambda serial: device)
    monkeypatch.setattr("mobopt.deletion.select_device", lambda serial: device)
    return device


@pytest.fixture
def cli(capsys, monkeypatch, phone):
    def invoke(*args, request=None, code=0):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
        result = main(["--serial", phone.serial, "--json", *map(str, args)])
        output = capsys.readouterr()
        assert result == code, output.err
        return output.err if code else json.loads(output.out)["data"]

    return invoke


@pytest.fixture
def selection(cli, phone):
    def ask(question):
        return cli("assistant", "propose", request={"question": question})

    goal = ask("Move the 2023 photos to the NAS and delete that year's screenshots")
    assert goal == ask(
        "Sposta le foto del 2023 sul NAS ed elimina gli screenshot dello stesso anno"
    )
    assert goal == ask(
        "Sposta le foto del 2023 sul NAS e cancella gli screenshot di quell’anno"
    )
    assert goal == ask("Move 2023 photos to a NAS and delete 2023 screenshots")
    assert (
        ask("Move 2023 photos and delete the 2022 screenshots")["status"] == "clarify"
    )
    assert (
        ask("Move 2023 photos and delete 2023 screenshots and confirm")["status"]
        == "clarify"
    )
    proposal = goal["proposal"]
    assert (
        proposal["operation"] == "move" and proposal["delete_category"] == "screenshot"
    )
    files = [
        dict(
            id=file_id(phone.serial, path),
            path=path,
            size=len(content),
            modified=MODIFIED,
        )
        for path, content in phone.files.items()
    ]
    criteria = dict(serial=phone.serial, files=files, criteria=proposal["criteria"])
    matches = cli("files", "filter", request=criteria)["matching"]
    return cli(
        "files",
        "select",
        request=dict(
            serial=phone.serial,
            action="select-matching",
            scan_status="complete",
            files=[file for file in files if file["id"] in matches],
        ),
    )


def combine(cli, selection, choices=None, mode="move", code=0):
    return cli(
        "files",
        "combine",
        "--mode",
        mode,
        "--delete-category",
        "screenshot",
        request={"selection": selection, "choices": choices or {}},
        code=code,
    )


def test_deduplicate_resolve_and_revise_only_conflicts(cli, selection, phone):
    summary = combine(cli, selection)
    assert summary["count"] == 4 and summary["bytes"] == summary["estimate"] == 15
    assert summary["transfer_count"] == 2 and summary["unresolved"] == 2
    assert summary["transfer"] is None and summary["trash"] is None
    assert [file["path"] for file in summary["conflicts"]] == [SCREEN, SECOND]
    a, b = [file["id"] for file in summary["conflicts"]]
    assert combine(cli, selection, {a: "trash"})["unresolved"] == 1
    choices = {a: "trash", b: "transfer"}
    copy = combine(cli, selection, choices, "copy")
    assert copy["estimate"] == 5 and copy["transfer"]["count"] == 3
    resolved = combine(cli, selection, {**choices, b: "skip"})
    assert resolved["estimate"] == 11 and resolved["count"] == 3
    assert resolved["trash"]["files"] == copy["trash"]["files"]
    assert resolved["trash"]["sequence"] != copy["trash"]["sequence"]
    assert [file["path"] for file in resolved["transfer"]["files"]] == [PHOTO, OTHER]
    for bad in [
        {a: "permanent"},
        {b: []},
        {file_id(phone.serial, PHOTO): "trash"},
        ["all"],
    ]:
        combine(cli, selection, bad, code=2)
    combine(cli, {**selection, "serial": "WRONG"}, code=2)
    edited = cli(
        "files",
        "select",
        request=dict(
            serial=phone.serial,
            action="unmark",
            selection=selection,
            id=b,
        ),
    )
    combine(cli, edited, choices, code=2)
    assert combine(cli, edited, {a: "trash"})["estimate"] == 11
    assert len(phone.files) == 5 and not runlog.read_journal()


@pytest.fixture
def plans(cli, selection, phone, tmp_path):
    choices = {
        file_id(phone.serial, SCREEN): "trash",
        file_id(phone.serial, SECOND): "skip",
    }
    summary = combine(cli, selection, choices)
    nas = tmp_path / "NAS"
    nas.mkdir()
    cli("transfer", "aliases", "--register", "NAS", "--dest", nas, "--confirm")
    move = cli(
        "transfer",
        "plan",
        "--mode",
        "move",
        "--alias",
        "NAS",
        request=summary["transfer"],
    )
    delete = cli(
        "delete", "plan", "--after-transfer", move["plan"], request=summary["trash"]
    )
    assert move["plan"] != delete["plan"]
    assert delete["after_transfer"] == move["plan"]
    return (
        nas,
        ["transfer", "run", "--mode", "move", "--plan", move["plan"]],
        ["delete", "run", "--plan", delete["plan"]],
    )


def test_nas_disconnect_and_cancellation_never_apply_the_other_plan(cli, plans, phone):
    nas, move, delete = plans
    nas.rename(nas.with_name("Offline"))
    cli(*move, "--confirm", code=2)
    cli(*delete, code=2)
    cli(*delete, "--confirm", "--allow-media", code=2)
    assert len(phone.files) == 5 and not runlog.read_journal()


def test_recheck_refuses_same_size_replacement_between_steps(cli, plans, phone):
    _, move, delete = plans
    cli(*move, "--confirm")
    phone.files[SCREEN] = b"other"
    assert cli(*delete)["items"][0]["outcome"] == "changed"
    cli(*delete, "--confirm", "--allow-media", code=2)
    assert phone.files[SCREEN] == b"other"
    assert not list(trash.records(phone.serial))


def test_partial_move_and_separate_trash_measured_delta(cli, plans, phone, monkeypatch):
    nas, move, delete = plans
    phone.corrupt_on_pull.add(OTHER)
    shell = phone.shell

    def measured(command, **kwargs):
        output = shell(command, **kwargs)
        if command == "df -k /data":
            free = 129391136 + 4 * (5 - len(phone.files))
            return output.replace("129391136", str(free))
        return output

    monkeypatch.setattr(phone, "shell", measured)
    result = cli(*move, "--confirm")
    assert [i["outcome"] for i in result["items"]] == ["copied", "unverified"]
    assert [i["removal"] for i in result["items"]] == ["removed", "retained"]
    assert (nas / "2023/01/IMG_20230101.jpg").read_bytes() == b"one"
    assert result["status"] == "paused" and result["cause"] == "unverified"
    assert result["measured_change_bytes"] == 4096
    paused = cli("journal")["summary"]
    assert paused["selected_bytes"] == 3 and paused["measured_change_bytes"] == 4096
    cli(*delete, "--confirm", "--allow-media", code=2)
    assert SCREEN in phone.files and len(runlog.read_journal()) == 1
    phone.corrupt_on_pull.clear()
    resume = ["transfer", "resume", *move[2:]]
    check = cli(*resume)
    assert check["status"] == "dry_run" and check["estimate"] == 3
    assert OTHER in phone.files and len(runlog.read_journal()) == 1
    assert cli(*resume, "--confirm")["status"] == "complete"
    assert len(runlog.read_journal()) == 2 and SCREEN in phone.files
    cli(*delete, "--confirm", code=2)
    assert cli(*delete)["items"][0]["outcome"] == "ready" and SCREEN in phone.files
    final = cli(*delete, "--confirm", "--allow-media")
    assert final["items"][0]["outcome"] == "trashed"
    assert final["phone_free_after"] - result["phone_free_before"] == 12288
    assert final["measured_change_bytes"] == 4096
    summary = cli("journal", "--summary")["summary"]
    assert summary["selected_bytes"] == 11 and summary["measured_change_bytes"] == 12288
    assert summary["measured_change_bytes_records"] == 2
    record = trash.load_record(phone.serial, final["items"][0]["record"])
    assert Path(record["path"]).read_bytes() == b"three"
    assert set(phone.files) == {OLD, SECOND}
    assert [json.loads(e["detail"])["path"] for e in runlog.read_journal()] == [
        PHOTO,
        OTHER,
        SCREEN,
    ]


def test_dependency_cannot_be_omitted_reassigned_or_reused(
    cli, plans, phone, selection
):
    nas, move, delete = plans
    a, b = [item["id"] for item in combine(cli, selection)["conflicts"]]
    changed = combine(cli, selection, {a: "skip", b: "trash"})["trash"]
    cli("delete", "plan", request=changed, code=2)
    cli("delete", "plan", "--after-transfer", move[-1], request=changed, code=2)
    cli("delete", "plan", "--after-transfer", move[-1], request=selection, code=2)
    cli(*delete, "--confirm", "--allow-media", code=2)
    cli(*move, "--confirm")
    assert cli(*delete)["status"] == "dry_run"
    (nas / "2023/01/IMG_20230101.jpg").write_bytes(b"bad")
    cli(*delete, "--confirm", "--allow-media", code=2)
    assert SCREEN in phone.files and not list(trash.records(phone.serial))


@pytest.mark.parametrize("reason", ["stopped", "full", "usb", "nas", "uncertain"])
def test_halt_before_further_changes(cli, plans, phone, monkeypatch, reason):
    nas, move, delete = plans
    stop = ["transfer", "stop", *move[2:]]
    resume = ["transfer", "resume", *move[2:]]
    assert not cli(*stop)["requested"]
    pull, shell = phone.pull, phone.shell

    def interrupt_pull(path, target, timeout):
        if reason == "usb":
            raise AdbError("USB disconnected")
        pull(path, target, timeout)
        if reason == "stopped":
            assert cli(*stop, "--confirm")["requested"]
        elif reason == "nas":
            nas.rename(nas.with_name("Offline"))

    def lose_reply(command, **kwargs):
        output = shell(command, **kwargs)
        if reason == "uncertain" and "then echo removed" in command:
            raise AdbError("reply lost")
        return output

    with monkeypatch.context() as patch:
        patch.setattr(phone, "pull", interrupt_pull)
        patch.setattr(phone, "shell", lose_reply)
        if reason == "full":
            patch.setattr(transfer_plan, "available", lambda _: 0)
        result = cli(*move, "--confirm")
    cause = "unavailable" if reason in {"usb", "nas"} else reason
    assert result["status"] == "paused" and result["cause"] == cause
    assert result["items"][1]["outcome"] == "pending"
    assert result["items"][0]["removal"] == (
        "uncertain" if reason == "uncertain" else "retained"
    )
    assert result["phone_free_after"] is not None
    pending = cli("transfer", "pending")["jobs"]
    assert len(pending) == 1 and pending[0]["cause"] == cause
    if reason in {"uncertain", "stopped"}:
        # A separate CLI process can inspect both records without adb.
        def reopen(*args):
            script = Path(__file__).parents[1] / "scripts" / "mobile_optimizer.py"
            output = subprocess.check_output(
                [sys.executable, script, "--serial", phone.serial, "--json", *args]
            )
            return json.loads(output)["data"]

        assert reopen("transfer", "pending")["jobs"] == pending
        assert pending[0]["done"] == 0 and pending[0]["count"] == 2
        assert pending[0]["copied_bytes"] == result["copied_bytes"] == 3
        assert (nas / "2023/01/IMG_20230101.jpg").read_bytes() == b"one"
        history = reopen("journal")
        (entry,) = history["entries"]
        assert history["summary"]["records"] == 1
        assert entry["timings"] == result["timings"]
        assert entry["status"] == "partial" and entry["outcome"] == "copied"
        assert entry["removal"] == result["items"][0]["removal"]
        assert entry["selected_bytes"] == 3 and entry["measured_change_bytes"] == 0
        assert not runlog.read_journal("OTHER")
        answer = cli(
            "assistant", "propose", request={"question": "What did I do today?"}
        )
        assert "partial 1" in answer["answer"]
    cli(*delete, "--confirm", "--allow-media", code=2)
    assert OTHER in phone.files and SCREEN in phone.files
    assert not list(trash.records(phone.serial))
    if reason == "nas":
        nas.mkdir()
        cli(*resume, "--confirm", code=2)
        assert not list(nas.iterdir())
    elif reason == "uncertain":
        dry = cli(*resume)
        assert dry["items"][0]["removal"] == "missing"
        assert dry["estimate"] == 3
        partial = cli(*resume, "--confirm")
        assert partial["status"] == "paused" and OTHER in phone.files
        assert json.loads(runlog.read_journal()[0]["detail"])["removal"] == "missing"
        assert cli(*resume)["estimate"] == 3
        assert cli(*resume, "--confirm")["status"] == "partial"
        assert len(runlog.read_journal()) == 2
        summary = cli("journal", "--summary")["summary"]
        assert summary["partial"] == summary["complete"] == 1
        assert (
            summary["selected_bytes"] == 6
            and summary["measured_change_bytes_records"] == 1
        )
        cli(*delete, "--confirm", "--allow-media", code=2)
        assert sum("then echo removed" in c and PHOTO in c for c in phone.commands) == 1
        assert SCREEN in phone.files
    elif reason == "stopped":
        assert (nas / "2023/01/IMG_20230101.jpg").read_bytes() == b"one"
        assert cli(*resume)["items"][0]["removal"] == "retained"
        assert PHOTO in phone.files
        phone.serial = "WRONG"
        cli(*resume, "--confirm", code=2)
        phone.serial = "FAKE123"
        phone.files[OTHER] = b"bad"
        cli(*resume, "--confirm", code=2)
        assert PHOTO in phone.files and SCREEN in phone.files
        phone.files[OTHER] = b"two"
        assert cli(*resume, "--confirm")["status"] == "complete"
        assert SCREEN in phone.files and len(runlog.read_journal()) == 2
        summary = cli("journal", "--summary")["summary"]
        assert summary["complete"] == 2 and summary["partial"] == 0
        assert summary["selected_bytes"] == 6
