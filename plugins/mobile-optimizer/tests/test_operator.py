"""Simulated customers sharing one desktop and, sometimes, the same phone."""

import io
import json
import os
import sys
import threading
from datetime import date
from pathlib import Path

import pytest

from fakes import FakePhone
from mobopt import cli, profiles, runlog, sessions, transfer_plan, trash
from mobopt.android import adb, offload
from mobopt.assistant import codex
from mobopt.errors import OptimizerError
from test_transfer import DOCUMENT, PHOTO, snapshot

pytestmark = pytest.mark.skipif(os.name != "posix", reason="macOS desktop sessions")
SERIAL = "FAKE123"


@pytest.fixture
def call(capsys, monkeypatch):
    def invoke(*args, serial=SERIAL, data=None, fail=False):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data)))
        result = cli.main(["--serial", serial, "--json", *map(str, args)])
        output = capsys.readouterr()
        if fail:
            assert result == 2 and not output.out
            return output.err
        assert result == 0, output.err
        return json.loads(output.out)["data"]

    return invoke


def begin(call, monkeypatch):
    state = call("operator", "begin", "--confirm")
    monkeypatch.setenv(sessions.VARIABLE, state["session"])
    return sessions.recovery_home()


def test_same_phone_starts_fresh_and_personal_history_survives(
    call, monkeypatch, tmp_path
):
    personal = {"question": "first personal chat", "answer": "personal answer"}
    person = call("conversations", "append", "--confirm", data=personal)["id"]
    profiles.saved_profiles(seen=SERIAL, rename=("My phone", SERIAL))
    runlog.record(SERIAL, "copy", "personal entry", None)
    destination = tmp_path / "Shop"
    destination.mkdir()
    tools = adb.platform_tools_directory()
    assert call("operator", "begin")["dry_run"]
    assert not sessions.root().exists()
    first = begin(call, monkeypatch)
    assert adb.platform_tools_directory() == tools
    assert call("conversations", "list")["conversations"] == []
    assert call("journal")["entries"] == []
    assert profiles.saved_profiles() == []
    profiles.saved_profiles(seen=SERIAL, rename=("Temporary name", SERIAL))
    other = {"question": "find test.pdf", "answer": "local answer"}
    previous = call("conversations", "append", "--confirm", data=other)["id"]
    call("conversations", "list", serial="OTHER", fail=True)
    for name in ("rules", "storage-reports", "chatgpt"):
        (runlog.home() / name).mkdir()
        (runlog.home() / name / "example").write_text("private")
    call("transfer", "aliases", "--register", "NAS", "--dest", destination, "--confirm")
    call("transfer", "destination", "--remember", destination, "--confirm")
    for path in (runlog.home(), runlog.home() / "rules", first):
        with pytest.raises(OptimizerError):
            offload.require_destination(str(path))
        call(
            "transfer",
            "aliases",
            "--register",
            "Unsafe",
            "--dest",
            path,
            "--confirm",
            fail=True,
        )
        call("transfer", "destination", "--remember", path, "--confirm", fail=True)
    old = sessions.current()
    assert call("operator", "end", "--confirm") == {"mode": "idle"}
    assert not (first / "work").exists()
    assert call("operator", "startup", "--confirm") == {"mode": "idle"}
    call("conversations", "list", fail=True)
    second = begin(call, monkeypatch)
    assert first != second and old != sessions.current()
    call("conversations", "open", "--id", previous, fail=True)
    assert not call("conversations", "list")["conversations"]
    assert profiles.saved_profiles() == []
    assert not call("journal")["entries"]
    assert call("transfer", "destination")["destination"] is None
    assert [r["name"] for r in call("transfer", "aliases")["aliases"]] == ["NAS"]
    with monkeypatch.context() as stale:
        stale.setenv(sessions.VARIABLE, old)
        call("operator", "end", "--confirm", fail=True)
        call("conversations", "append", "--confirm", data=other, fail=True)
    call("operator", "end", "--confirm")
    call("operator", "personal", "--confirm")
    monkeypatch.delenv(sessions.VARIABLE)
    assert (
        call("conversations", "open", "--id", person)["turns"][0]["question"]
        == personal["question"]
    )
    assert profiles.saved_profiles()[0]["name"] == "My phone"
    assert len(call("journal")["entries"]) == 1
    assert call("transfer", "aliases")["aliases"] == []


def test_disclosure_and_selection_are_not_replayable(call, monkeypatch, tmp_path):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("stale consent"))
    phone = FakePhone({DOCUMENT: b"one"})
    monkeypatch.setattr("mobopt.transfer.select_device", lambda _: phone)
    begin(call, monkeypatch)
    payload = {
        "question": "How much space for example@test.invalid?",
        "report": {"serial": SERIAL, "free_bytes": 4, "total_bytes": 9},
    }
    args = (
        "assistant",
        "explain",
        "--provider",
        "codex",
        "--billing",
        "plan",
        "--confirm",
    )
    first = call(*args, data=payload)
    selection = snapshot(phone)
    call("operator", "end", "--confirm")
    begin(call, monkeypatch)
    second = call(*args, data={**payload, "consent": first["disclosure_id"]})
    assert second["status"] == "preview"
    assert first["disclosure_id"] != second["disclosure_id"]
    assert selection != snapshot(phone)
    call(
        "transfer",
        "plan",
        "--mode",
        "copy",
        "--dest",
        tmp_path,
        data=selection,
        fail=True,
    )


@pytest.mark.parametrize("search", ["on", "off"])
def test_customer_copy_ignores_personal_search_and_other_archives(
    call, monkeypatch, tmp_path, search
):
    call("transfer", "default-layout", "--set", "original", "--confirm")
    call("transfer", "duplicate-search", "--set", search, "--confirm")
    begin(call, monkeypatch)
    phone = FakePhone({DOCUMENT: b"one"})
    monkeypatch.setattr("mobopt.transfer.select_device", lambda _: phone)
    monkeypatch.setattr(os, "walk", lambda *_: pytest.fail("walked customer archive"))
    assert not call("transfer", "duplicate-search")["duplicate_search"]
    call("transfer", "duplicate-search", "--set", "on", "--confirm", fail=True)
    archive = tmp_path / "Delivery"
    archive.mkdir()
    (archive / "earlier").write_bytes(b"one")
    preview = call(
        "transfer", "plan", "--mode", "copy", "--dest", archive, data=snapshot(phone)
    )
    assert preview["layout"] is None
    assert preview["items"][0]["target"] == "Notes.txt"
    call("transfer", "default-layout", "--set", "flat", "--confirm", fail=True)
    assert not preview["duplicate_search"]
    result = call(
        "transfer", "run", "--mode", "copy", "--plan", preview["plan"], "--confirm"
    )
    assert result["items"][0]["outcome"] == "copied"
    assert (archive / "Notes.txt").read_bytes() == phone.files[DOCUMENT]


def test_crash_cleanup_retains_trash_journal_and_delivered_files(
    call, monkeypatch, tmp_path
):
    phone = FakePhone({DOCUMENT: b"private customer copy"})
    monkeypatch.setattr("mobopt.deletion.select_device", lambda _: phone)
    monkeypatch.setattr("mobopt.transfer.select_device", lambda _: phone)
    customer = begin(call, monkeypatch)
    archive = tmp_path / "Delivery"
    archive.mkdir()
    selection = snapshot(phone)
    unused = call("delete", "plan", data=selection)["plan"]
    copy = call("transfer", "plan", "--mode", "copy", "--dest", archive, data=selection)
    call("transfer", "run", "--mode", "copy", "--plan", copy["plan"], "--confirm")
    plan = call("delete", "plan", data=selection)["plan"]
    call("delete", "run", "--plan", plan, "--allow-media", "--confirm")
    (record,) = trash.records(SERIAL)
    volume = call("trash", "list")["volumes"][0]
    review = call("trash", "empty", "--volume", volume["id"])["review"]
    transfers = transfer_plan.directory(SERIAL)
    assert (transfers / "trash-reviews" / review).exists()
    assert len(call("journal")["entries"]) == 2

    # Crash in the middle of cleanup. No customer switch or late writer can
    # reuse this session. A second startup finishes the interrupted purge.
    def interrupted(*args):
        raise OSError("interrupted during cleanup")

    with monkeypatch.context() as crash:
        crash.setattr(sessions.shutil, "rmtree", interrupted)
        call("operator", "end", "--confirm", fail=True)
        call("operator", "begin", "--confirm", fail=True)
        call("trash", "list", fail=True)
    assert call("operator", "startup", "--confirm") == {"mode": "idle"}
    assert not (customer / "work").exists()
    assert not (transfers / "trash-reviews").exists()
    assert not (transfers / unused).exists()
    assert not (transfers / copy["plan"]).exists()
    assert (transfers / plan / "plan.json").exists()
    assert (transfers / "trash-records" / (record["id"] + ".json")).exists()
    assert list(customer.glob("records/*/*/journal.jsonl"))
    begin(call, monkeypatch)
    assert not call("journal")["entries"]
    assert not call("trash", "list")["volumes"]
    call(
        "trash",
        "empty",
        "--volume",
        volume["id"],
        "--review",
        review,
        "--confirm",
        fail=True,
    )
    phone.files[DOCUMENT] = b"private customer copy"
    preview = call(
        "transfer", "plan", "--mode", "move", "--dest", archive, data=snapshot(phone)
    )
    outcome = call(
        "transfer", "run", "--mode", "move", "--plan", preview["plan"], "--confirm"
    )
    assert outcome["items"][0]["outcome"] == "collision"
    assert phone.files[DOCUMENT] == Path(record["path"]).read_bytes()
    assert (archive / "Notes.txt").read_bytes() == phone.files[DOCUMENT]


def test_end_stops_before_next_item_and_quarantines_pending_job(
    call, monkeypatch, tmp_path
):
    phone = FakePhone({DOCUMENT: b"first", PHOTO: b"second"})
    monkeypatch.setattr("mobopt.transfer.select_device", lambda _: phone)
    customer = begin(call, monkeypatch)
    archive = tmp_path / "Delivery"
    archive.mkdir()
    preview = call(
        "transfer", "plan", "--mode", "move", "--dest", archive, data=snapshot(phone)
    )
    plan = preview["plan"]
    job = transfer_plan.directory(SERIAL) / plan / "job.json"
    real_pull = phone.pull
    closer = threading.Thread(target=sessions.change, args=("end",))

    def stop_after_first(*args, **kwargs):
        real_pull(*args, **kwargs)
        closer.start()
        for _ in range(100):
            if (customer / "closing").exists():
                break
            closer.join(0.01)
        assert closer.is_alive() and (customer / "closing").exists()

    monkeypatch.setattr(phone, "pull", stop_after_first)
    result = call("transfer", "run", "--mode", "move", "--plan", plan, "--confirm")
    closer.join(2)
    assert not closer.is_alive()
    assert result["status"] == "paused"
    assert phone.files == {DOCUMENT: b"first", PHOTO: b"second"}
    assert (archive / "Notes.txt").read_bytes() == b"first"
    assert json.loads(job.read_bytes())["done"] == 1
    assert (job.parent / "plan.json").exists()
    begin(call, monkeypatch)
    assert call("transfer", "pending")["jobs"] == []
    call("transfer", "resume", "--mode", "move", "--plan", plan, "--confirm", fail=True)
    assert phone.files == {DOCUMENT: b"first", PHOTO: b"second"}


def test_malformed_marker_never_selects_personal_storage(call, monkeypatch):
    root = begin(call, monkeypatch)
    (sessions.root() / "session.json").write_text('{"mode":"customer","session":".."}')
    call("operator", "startup", "--confirm", fail=True)
    call("operator", "begin", "--confirm", fail=True)
    assert (root / "work").exists()
    with pytest.raises(OptimizerError):
        with sessions.lease(SERIAL):
            pytest.fail("entered a customer session")


@pytest.fixture
def shop(call, monkeypatch, tmp_path):
    phone = FakePhone(
        {PHOTO: b"same", "/storage/0A1B-2C3D/DCIM/IMG_20220704.jpg": b"same"},
        {"getprop ro.product.model": "Test Phone"},
    )
    monkeypatch.setattr("mobopt.transfer.select_device", lambda _: phone)
    begin(call, monkeypatch)
    root = tmp_path / "Shop"
    root.mkdir()
    entry = call(
        "transfer", "aliases", "--register", "NAS", "--dest", root, "--confirm"
    )
    return phone, root.resolve(), entry["aliases"][0]["id"]


def archive_plan(call, phone, *args, fail=False):
    return call(
        "transfer",
        "plan",
        "--mode",
        "move",
        "--alias",
        "nas",
        *args,
        data=snapshot(phone),
        fail=fail,
    )


def test_professional_template_and_one_time_label(call, shop):
    phone, root, ref = shop
    edit = "transfer", "aliases", "--rename", ref, "--name", "NAS", "--template"
    for template in (
        "{device}",
        "../{date}_{device}_{session}",
        "{date}_{device.__class__}_{session}",
    ):
        call(*edit, template, "--confirm", fail=True)
    archive_plan(call, phone, "--label", "../other", fail=True)
    archive_plan(call, phone, "--layout", "flat", fail=True)
    call(
        "transfer",
        "layout",
        "--dest",
        root,
        "--set",
        "original",
        "--confirm",
        fail=True,
    )
    stale = archive_plan(call, phone)
    call(*edit, "Lab-{device}-{date}-{session}", "--confirm")
    call(
        "transfer",
        "run",
        "--mode",
        "move",
        "--plan",
        stale["plan"],
        "--confirm",
        fail=True,
    )
    preview = archive_plan(call, phone, "--label", "Desk 2")
    folder = Path(preview["destination"])
    assert folder.parent == root and folder.name.startswith(
        f"Lab-Desk 2-{date.today()}-"
    )
    assert SERIAL not in folder.name and sessions.current() not in folder.name
    assert "Desk 2" not in (sessions.professional() / "aliases.json").read_text()
    assert archive_plan(call, phone)["archive_label"] == "Test Phone"
    run = "transfer", "run", "--mode", "move", "--plan", preview["plan"]
    assert call(*run)["destination"] == str(folder)
    assert not list(root.iterdir()) and len(phone.files) == 2
    sources = dict(phone.files)
    result = call(*run, "--confirm")
    assert result["destination"] == str(folder)
    assert not phone.files
    for path, data in sources.items():
        assert (folder / path.lstrip("/")).read_bytes() == data


def test_existing_and_concurrent_folders_are_never_reused(call, shop, monkeypatch):
    phone, root, _ = shop
    taken = Path(archive_plan(call, phone)["destination"])
    taken.symlink_to(root / "absent")
    preview = archive_plan(call, phone)
    target = Path(preview["destination"])
    assert target != taken and target.parent == root
    mkdir = os.mkdir

    def race(path, mode=0o777, *, dir_fd=None):
        if path == target.name and dir_fd is not None:
            mkdir(target)
            (target / "existing").write_bytes(b"untouched")
        return mkdir(path, mode, dir_fd=dir_fd)

    monkeypatch.setattr(os, "mkdir", race)
    error = call(
        "transfer",
        "run",
        "--mode",
        "move",
        "--plan",
        preview["plan"],
        "--confirm",
        fail=True,
    )
    assert "folder is taken" in error
    assert set(root.iterdir()) == {taken, target}
    assert list(target.iterdir()) == [target / "existing"]
    assert (target / "existing").read_bytes() == b"untouched"
    assert len(phone.files) == 2 and not call("transfer", "pending")["jobs"]


@pytest.mark.parametrize("resume", [False, True])
def test_archive_space_disconnect_and_recovery(call, shop, monkeypatch, resume):
    phone, root, _ = shop
    originals = dict(phone.files)
    preview = archive_plan(call, phone)
    folder = Path(preview["destination"])
    plan = "--mode", "move", "--plan", preview["plan"]
    usage = transfer_plan.shutil.disk_usage(root)
    with monkeypatch.context() as full:
        full.setattr(
            transfer_plan.shutil, "disk_usage", lambda _: usage._replace(free=0)
        )
        archive_plan(call, phone, fail=True)
        call("transfer", "run", *plan, "--confirm", fail=True)
    assert not list(root.iterdir()) and phone.files == originals

    def unplugged(*args, **kwargs):
        raise adb.AdbError("simulated disconnect")

    with monkeypatch.context() as disconnected:
        disconnected.setattr(phone, "pull", unplugged)
        paused = call("transfer", "run", *plan, "--confirm")
    assert paused["status"] == "paused" and paused["cause"] == "unavailable"
    assert phone.files == originals
    assert call("transfer", "pending")["jobs"][0]["destination"] == str(folder)
    if not resume:
        call("operator", "end", "--confirm")
        begin(call, monkeypatch)
        assert call("transfer", "pending")["jobs"] == []
        call("transfer", "resume", *plan, "--confirm", fail=True)
        assert phone.files == originals
        return
    old = folder.rename(root / "offline")
    folder.mkdir()
    call("transfer", "resume", *plan, "--confirm", fail=True)
    folder.rmdir()
    old.rename(folder)
    assert call("transfer", "resume", *plan)["destination"] == str(folder)
    assert phone.files == originals
    assert call("transfer", "resume", *plan, "--confirm")["status"] == "complete"
    assert not phone.files
    for path, data in originals.items():
        assert (folder / path.lstrip("/")).read_bytes() == data


def test_implicit_phone_must_match_operator_even_without_serial(
    call, capsys, monkeypatch
):
    begin(call, monkeypatch)
    call("conversations", "list")
    monkeypatch.setattr(
        adb, "attached_devices", lambda: [adb.AttachedDevice("B", "device")]
    )

    def wrong_phone(*args, **kwargs):
        pytest.fail("A different customer's phone was accessed")

    monkeypatch.setattr(cli.file_scan.browser, "scan", wrong_phone)
    assert cli.main(["--json", "files", "scan"]) == 2
    assert sessions.WRONG_PHONE in capsys.readouterr().err


def test_json_cannot_replace_operator_phone(call, capsys, monkeypatch):
    begin(call, monkeypatch)
    call("conversations", "list")
    monkeypatch.setattr(adb, "select_device", lambda *_: pytest.fail("wrong phone"))
    question = {"question": "Il telefono è lento?", "report": {"serial": "B"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(question)))
    cli.main(["--json", "assistant", "propose"])
    assert json.loads(capsys.readouterr().out)["data"]["status"] == "invalid"
