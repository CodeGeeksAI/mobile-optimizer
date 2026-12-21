"""A single request must never turn into a single authority to remove files."""

import io
import json
import sys
from pathlib import Path

import pytest

from fakes import MODIFIED, FakePhone
from mobopt import runlog, trash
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
    assert resolved["trash"] == copy["trash"]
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
    move = cli(
        "transfer", "plan", "--mode", "move", "--dest", nas, request=summary["transfer"]
    )
    delete = cli("delete", "plan", request=summary["trash"])
    assert move["plan"] != delete["plan"]
    return (
        nas,
        ["transfer", "run", "--mode", "move", "--plan", move["plan"]],
        ["delete", "run", "--plan", delete["plan"]],
    )


def test_nas_disconnect_and_cancellation_never_apply_the_other_plan(cli, plans, phone):
    nas, move, delete = plans
    nas.rename(nas.with_name("Offline"))
    cli(*move, "--confirm", code=2)
    assert cli(*delete)["status"] == "dry_run"
    cli(*delete, "--confirm", code=2)
    assert len(phone.files) == 5 and not runlog.read_journal()


def test_recheck_refuses_same_size_replacement_between_steps(cli, plans, phone):
    _, move, delete = plans
    cli(*move, "--confirm")
    phone.files[SCREEN] = b"other"
    assert cli(*delete)["items"][0]["outcome"] == "changed"
    assert cli(*delete, "--confirm", "--allow-media")["removed"] == 0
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
    assert cli(*delete)["items"][0]["outcome"] == "ready" and SCREEN in phone.files
    final = cli(*delete, "--confirm", "--allow-media")
    assert final["items"][0]["outcome"] == "trashed"
    assert final["phone_free_after"] - result["phone_free_before"] == 8192
    record = trash.load_record(phone.serial, final["items"][0]["record"])
    assert Path(record["path"]).read_bytes() == b"three"
    assert set(phone.files) == {OLD, SECOND, OTHER}
