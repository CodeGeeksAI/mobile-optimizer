"""Owner-facing transfer commands with only an invented phone and archive."""

import io
import json
import sys
from pathlib import Path

import pytest

from fakes import MODIFIED, FakePhone
from mobopt import runlog, selection, transfer_plan
from mobopt.android.browser import file_id
from mobopt.cli import main

PHOTO = "/sdcard/DCIM/IMG_20220704.jpg"
DOCUMENT = "/sdcard/Download/Notes.txt"
OTHER = "/sdcard/Download/Other.pdf"


@pytest.fixture
def phone(monkeypatch):
    device = FakePhone({PHOTO: b"picture", DOCUMENT: b"notes"})
    monkeypatch.setattr("mobopt.transfer.select_device", lambda serial: device)
    return device


@pytest.fixture
def archive(tmp_path):
    folder = tmp_path / "Archive"
    folder.mkdir()
    return folder


def snapshot(phone):
    files = [
        dict(
            id=file_id(phone.serial, path),
            path=path,
            size=len(content),
            modified=MODIFIED,
        )
        for path, content in phone.files.items()
    ]
    selected = selection.edit(
        dict(
            serial=phone.serial,
            action="select-matching",
            scan_status="complete",
            files=files,
        )
    )
    # These transfer tests exercise an owner's exact, individually reviewed
    # photos, including arbitrary filenames outside the Camera collection.
    for file in files:
        if file["path"].endswith(".jpg"):
            selected = selection.edit(
                dict(
                    serial=phone.serial,
                    action="mark",
                    id=file["id"],
                    files=[file],
                    selection=selected,
                )
            )
    return selected


@pytest.fixture
def cli(capsys, monkeypatch, phone):
    def invoke(*args, request=None, code=0, serial="FAKE123"):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
        result = main(["--serial", serial, "--json", "transfer", *map(str, args)])
        output = capsys.readouterr()
        assert result == code, output.err
        if code:
            return output.err
        data = json.loads(output.out)["data"]
        data["progress"] = [json.loads(line) for line in output.err.splitlines()]
        return data

    return invoke


def plan(cli, phone, archive, mode="copy"):
    return cli("plan", "--mode", mode, "--dest", archive, request=snapshot(phone))


def run(cli, preview, *, code=0):
    return cli(
        "run",
        "--mode",
        preview["mode"],
        "--plan",
        preview["plan"],
        "--confirm",
        code=code,
    )


def outcomes(data):
    return [row["outcome"] for row in data["items"]]


def test_two_previews_copy_only_selected_and_reuse_renamed(cli, phone, archive):
    cli("duplicate-search", "--set", "on", "--confirm")
    first = plan(cli, phone, archive)
    second = plan(cli, phone, archive)
    cli("duplicate-search", "--set", "off", "--confirm")
    assert first["plan"] != second["plan"]
    assert first["count"] == 2 and first["bytes"] == 12 and first["estimate"] == 0
    dry = cli("run", "--mode", "copy", "--plan", first["plan"])
    assert dry["status"] == "dry_run"
    assert first["duplicate_search"] and dry["duplicate_search"]
    assert not list(archive.iterdir()) and not runlog.read_journal()
    (archive / "renamed").write_bytes(b"notes")
    (archive / "equal size").write_bytes(b"differ!")
    phone.files[OTHER] = b"late"
    copied = run(cli, first)
    assert outcomes(copied) == ["copied", "archived"]
    assert Path(copied["items"][1]["target"]) == (archive / "renamed").resolve()
    assert [row["done"] for row in copied["progress"]] == [1, 2]
    assert (archive / "2022/07/IMG_20220704.jpg").read_bytes() == b"picture"
    assert not (archive / "Notes.txt").exists()
    assert not (archive / "Other.pdf").exists()
    assert outcomes(run(cli, second)) == ["archived", "archived"]
    assert [entry["action"] for entry in runlog.read_journal()] == ["copy"] * 4
    assert len(phone.files) == 3 and not phone.sent("rm ")


def test_missing_changed_and_refused_files(cli, phone, archive):
    preview = plan(cli, phone, archive)
    phone.files[PHOTO] = b"changed"
    del phone.files[DOCUMENT]
    assert outcomes(run(cli, preview)) == ["changed", "missing"]
    assert not list(archive.iterdir())
    phone.files["/sdcard/Android/data/secret"] = b"private"
    files = [
        dict(
            id=file_id(phone.serial, path),
            path=path,
            size=len(content),
            modified=MODIFIED,
        )
        for path, content in phone.files.items()
    ]
    cli(
        "plan",
        "--mode",
        "copy",
        "--dest",
        archive,
        request=dict(serial=phone.serial, files=files, excluded=[], scope=None),
        code=2,
    )


def test_no_overwrite_no_escape_and_hash_mismatch(cli, phone, archive, tmp_path):
    preview = plan(cli, phone, archive)
    (archive / "2022").symlink_to(tmp_path, target_is_directory=True)
    (archive / "Notes.txt").write_bytes(b"other")
    assert outcomes(run(cli, preview)) == ["collision", "collision"]
    assert (archive / "Notes.txt").read_bytes() == b"other"
    assert not (tmp_path / "07").exists()
    (archive / "2022").unlink()
    phone.corrupt_on_pull.add(PHOTO)
    assert outcomes(run(cli, plan(cli, phone, archive))) == ["unverified", "collision"]
    assert not list((archive / "2022/07").iterdir())


def test_wrong_phone_tamper_replacement_disk_missing_and_full(
    cli, phone, archive, monkeypatch
):
    preview = plan(cli, phone, archive)
    phone.serial = "FAKE456"
    run(cli, preview, code=2)
    phone.serial = "FAKE123"
    path = transfer_plan.directory(phone.serial) / preview["plan"] / "plan.json"
    original = path.read_bytes()
    path.write_bytes(original.replace(b'"copy"', b'"move"'))
    run(cli, preview, code=2)
    path.write_bytes(original)
    disconnected = archive.rename(archive.with_name("unmounted"))
    run(cli, preview, code=2)
    archive.mkdir()
    run(cli, preview, code=2)
    assert not list(archive.iterdir())
    archive.rmdir()
    disconnected.rename(archive)
    monkeypatch.setattr(transfer_plan, "available", lambda _: 0)
    assert outcomes(run(cli, preview)) == ["full", "pending"]
    assert not list(archive.iterdir()) and len(phone.files) == 2


def test_preference_explicit_scoped_and_rechecked(cli, phone, archive):
    change = ["destination", "--remember", archive]
    assert cli(*change)["dry_run"]
    assert cli("destination")["destination"] is None
    cli(*change, "--confirm")
    assert cli("destination", serial="FAKE456")["destination"] is None
    assert (
        Path(cli("plan", "--mode", "copy", request=snapshot(phone))["destination"])
        == archive.resolve()
    )
    archive.rename(archive.with_name("old"))
    archive.mkdir()
    assert cli("destination")["free_bytes"] is None
    cli("plan", "--mode", "copy", request=snapshot(phone), code=2)
    cli("destination", "--forget", "--confirm")
    assert cli("destination")["destination"] is None


@pytest.mark.skipif(
    sys.platform not in {"darwin", "linux"}, reason="native exclusive rename"
)
def test_nas_without_hardlinks_publishes_exclusively(archive, monkeypatch):
    import errno
    import os
    from mobopt.android.transfer import publish

    def no_link(*_):
        raise OSError(errno.ENOTSUP, "no hard links")

    monkeypatch.setattr(os, "link", no_link)
    partial = archive / ".mobopt-sample"
    target = archive / "Photo.jpg"
    partial.write_bytes(b"first")
    publish(partial, target)
    assert not partial.exists()
    partial.write_bytes(b"second")
    with pytest.raises(FileExistsError):
        publish(partial, target)
    assert target.read_bytes() == b"first"


def test_move_requires_fresh_approval_and_proof(cli, phone, archive):
    cli("duplicate-search", "--set", "on", "--confirm")
    copy = plan(cli, phone, archive)
    cli("run", "--mode", "move", "--plan", copy["plan"], "--confirm", code=2)
    assert not list(archive.iterdir()) and len(phone.files) == 2
    move = plan(cli, phone, archive, "move")
    assert move["estimate"] == move["bytes"] == 12
    cli("run", "--mode", "move", "--plan", move["plan"])
    assert not list(archive.iterdir()) and len(phone.files) == 2
    (archive / "existing").write_bytes(b"notes")
    phone.files[OTHER] = b"leave this alone"
    result = run(cli, move)
    assert outcomes(result) == ["copied", "archived"]
    assert [item["removal"] for item in result["items"]] == ["removed", "removed"]
    assert phone.files == {OTHER: b"leave this alone"}
    assert result["measured_change_bytes"] == 0
    assert result["phone_free_after"] == 129391136 * 1024
    records = [json.loads(entry["detail"]) for entry in runlog.read_journal()]
    assert [r["removal"] for r in records] == ["removed", "removed"]
    assert records[-1]["measured_change_bytes"] == 0


def test_move_refused_mismatch_and_unavailable_reading(cli, phone, archive):
    phone.undeletable.add(DOCUMENT)
    phone.corrupt_on_pull.add(PHOTO)
    phone.outputs["df -k /data"] = ""
    result = run(cli, plan(cli, phone, archive, "move"))
    assert outcomes(result) == ["unverified", "copied"]
    assert result["status"] == "partial"
    assert [item["removal"] for item in result["items"]] == ["retained", "refused"]
    assert (
        result["measured_change_bytes"] is None and result["phone_free_after"] is None
    )
    assert len(phone.files) == 2


def test_move_rechecks_replacement_during_pull_and_at_rm(
    cli, phone, archive, monkeypatch
):
    move = plan(cli, phone, archive, "move")
    pull, shell = phone.pull, phone.shell

    def replace_after_pull(path, target, timeout):
        pull(path, target, timeout)
        if path == PHOTO:
            phone.files[path] = b"changed"

    def replace_at_rm(command, **kwargs):
        if "then echo removed" in command:
            phone.files[DOCUMENT] = b"other"
        return shell(command, **kwargs)

    monkeypatch.setattr(phone, "pull", replace_after_pull)
    monkeypatch.setattr(phone, "shell", replace_at_rm)
    result = run(cli, move)
    assert [item["removal"] for item in result["items"]] == ["retained", "refused"]
    assert phone.files == {PHOTO: b"changed", DOCUMENT: b"other"}


def test_move_refuses_collisions_missing_digest_and_private_substitution(
    cli, phone, archive, monkeypatch
):
    from mobopt.android.files import REMOVE_FILE, remove_paths
    from mobopt.errors import OptimizerError

    move = plan(cli, phone, archive, "move")
    (archive / "Notes.txt").write_bytes(b"other")
    shell = phone.shell

    def missing_digest(command, **kwargs):
        return (
            ""
            if command.startswith("sha256sum") and PHOTO in command
            else shell(command, **kwargs)
        )

    monkeypatch.setattr(phone, "shell", missing_digest)
    result = run(cli, move)
    assert outcomes(result) == ["unverified", "collision"]
    assert len(phone.files) == 2
    for private in [
        "/sdcard/Android/data/secret",
        "/data/other",
        "/sdcard/../data/other",
    ]:
        with pytest.raises(OptimizerError):
            remove_paths(
                phone,
                [private],
                REMOVE_FILE,
                expected={**move["items"][0], "path": private},
            )
    assert not any("then echo removed" in c for c in phone.commands)


def resume(cli, preview, confirm=True, **kwargs):
    return cli(
        "resume",
        "--mode",
        preview["mode"],
        "--plan",
        preview["plan"],
        *(["--confirm"] if confirm else []),
        **kwargs,
    )


@pytest.mark.parametrize("point", ["pull", "publish", "verify", "remove", "reply"])
def test_resume_usb_and_nas_rechecks_endpoints_without_double_removal(
    cli, phone, archive, monkeypatch, point
):
    from mobopt.android import transfer as android
    from mobopt.android.adb import AdbError

    preview = plan(cli, phone, archive, "move")
    assert cli("pending")["jobs"] == []
    pulls = []
    removals = []
    pull, shell, publish, verified = (
        phone.pull,
        phone.shell,
        android.publish,
        android.verified,
    )
    interrupted = False

    def stop_here(name):
        nonlocal interrupted
        if not interrupted and point == name:
            interrupted = True
            raise AdbError("simulated disconnect")

    def unplug_pull(path, target, timeout):
        pulls.append(path)
        if path == DOCUMENT:
            Path(target).write_bytes(b"partial")
            stop_here("pull")
        pull(path, target, timeout)

    def unplug_publish(partial, target):
        publish(partial, target)
        if target.name == "Notes.txt":
            stop_here("publish")

    def unplug_verify(destination, path, item):
        if path.name == "Notes.txt":
            stop_here("verify")
        return verified(destination, path, item)

    def unplug_remove(command, **kwargs):
        if "then echo removed" in command:
            if DOCUMENT in command:
                stop_here("remove")
            removals.append(command)
            result = shell(command, **kwargs)
            if DOCUMENT in command:
                stop_here("reply")
            return result
        return shell(command, **kwargs)

    monkeypatch.setattr(phone, "pull", unplug_pull)
    monkeypatch.setattr(phone, "shell", unplug_remove)
    monkeypatch.setattr(android, "publish", unplug_publish)
    monkeypatch.setattr(android, "verified", unplug_verify)
    paused = run(cli, preview)
    assert paused["status"] == "paused"
    assert PHOTO not in phone.files and (
        (DOCUMENT in phone.files) == (point != "reply")
    )
    assert not list(archive.glob(".mobopt-*"))
    published = point in {"remove", "reply"}
    assert len(runlog.read_journal()) == (2 if published else 1)
    if published:
        detail = json.loads(runlog.read_journal()[-1]["detail"])
        assert detail["removal"] == "uncertain" and detail["outcome"] == "copied"
        assert Path(detail["target"]).read_bytes() == b"notes"
    assert paused["copied_bytes"] == (12 if published else 7)
    assert cli("pending", serial="FAKE456")["jobs"] == []
    assert cli("pending")["jobs"][0]["done"] == 1
    run(cli, preview, code=2)
    cli("resume", "--mode", "copy", "--plan", preview["plan"], "--confirm", code=2)
    unplugged = archive.rename(archive.with_name("disconnected"))
    archive.mkdir()
    assert not cli("pending")["jobs"][0]["available"]
    resume(cli, preview, code=2)
    archive.rmdir()
    unplugged.rename(archive)
    verified_photo = archive / "2022/07/IMG_20220704.jpg"
    verified_photo.write_bytes(b"changed")
    resume(cli, preview, code=2)
    verified_photo.write_bytes(b"picture")
    assert resume(cli, preview, False)["status"] == "dry_run"
    final = resume(cli, preview)
    assert final["status"] == ("partial" if point == "reply" else "complete")
    assert not phone.files
    assert outcomes(final) == ["copied", "copied"]
    assert final["items"][-1]["removal"] == (
        "missing" if point == "reply" else "removed"
    )
    assert (archive / "Notes.txt").read_bytes() == b"notes"
    assert len(removals) == 2 and pulls.count(PHOTO) == 1
    assert len(runlog.read_journal()) == 2
    assert cli("pending")["jobs"] == []
    resume(cli, preview, code=2)


def test_restart_after_journal_flush_before_cursor_advance(
    cli, phone, archive, monkeypatch
):
    preview = plan(cli, phone, archive, "move")
    with monkeypatch.context() as patch:

        def exit_before_checkpoint(job, row):
            raise SystemExit

        patch.setattr("mobopt.transfer_job.Job.finish_item", exit_before_checkpoint)
        with pytest.raises(SystemExit):
            run(cli, preview)
    runlog.run_directory.cache_clear()
    assert PHOTO not in phone.files and DOCUMENT in phone.files
    assert cli("pending")["jobs"][0]["done"] == 1
    review = resume(cli, preview, False)
    assert review["items"][0]["removal"] == "removed"
    assert review["copied_bytes"] == 7 and len(runlog.read_journal()) == 1
    assert resume(cli, preview)["status"] == "complete"
    assert len(runlog.read_journal()) == 2
    assert sum("then echo removed" in c and PHOTO in c for c in phone.commands) == 1


def test_resume_refuses_changed_plan_and_preserves_replacement(
    cli, phone, archive, monkeypatch
):
    from mobopt.android.adb import AdbError

    move = plan(cli, phone, archive, "move")
    pull = phone.pull

    def fail(*args, **kwargs):
        raise AdbError("disconnect")

    monkeypatch.setattr(phone, "pull", fail)
    assert run(cli, move)["status"] == "paused"
    monkeypatch.setattr(phone, "pull", pull)
    path = transfer_plan.directory(phone.serial) / move["plan"] / "plan.json"
    original = path.read_bytes()
    path.write_bytes(original.replace(b"Notes.txt", b"Other.txt"))
    resume(cli, move, code=2)
    path.write_bytes(original)
    phone.files[PHOTO] = b"changed"
    assert outcomes(resume(cli, move)) == ["changed", "copied"]
    assert phone.files == {PHOTO: b"changed"}


def test_copy_never_removes_even_with_a_modified_resume_checkpoint(
    cli, phone, archive, monkeypatch
):
    from mobopt import transfer_job

    preview = plan(cli, phone, archive)
    with monkeypatch.context() as patch:
        patch.setattr(transfer_plan, "available", lambda _: 0)
        assert run(cli, preview)["status"] == "paused"
    saved = transfer_plan.load(phone.serial, "copy", preview["plan"])
    job = transfer_job.Job(saved)
    target = archive / "existing.jpg"
    target.write_bytes(phone.files[PHOTO])
    job.intent(
        {**saved["items"][0], "target": str(target), "outcome": "archived"}, "removing"
    )
    result = resume(cli, preview)
    assert result["status"] == "paused" and PHOTO in phone.files
    assert not any("then echo removed" in command for command in phone.commands)
    job.header.write_text(job.header.read_text().replace("removing", "publishing"))
    resume(cli, preview, code=2)


def test_space_goal_manual_edit_only_moves_reviewed_items(
    cli, phone, archive, monkeypatch, capsys
):
    """The goal never substitutes for the guarded plan or the post-move reading."""
    current = snapshot(phone)
    request = {"question": "Free 20 GB", "selection_count": current["count"]}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
    assert main(["--json", "assistant", "propose"]) == 0
    proposal = json.loads(capsys.readouterr().out)["data"]["proposal"]
    assert proposal == {
        "action": "prepare",
        "operation": "move",
        "target_bytes": 20 * 1024**3,
    }
    edited = selection.edit(
        {
            "serial": phone.serial,
            "selection": current,
            "action": "unmark",
            "id": file_id(phone.serial, DOCUMENT),
        }
    )
    cli("destination", "--remember", archive, "--confirm")
    preview = cli("plan", "--mode", proposal["operation"], request=edited)
    assert [item["id"] for item in preview["items"]] == [file_id(phone.serial, PHOTO)]
    assert preview["estimate"] == len(b"picture")
    assert not list(archive.iterdir()) and PHOTO in phone.files
    # Invent a block change independently of the size of the file itself.
    shell = phone.shell

    def measure(command, **kwargs):
        output = shell(command, **kwargs)
        if command == "df -k /data" and PHOTO not in phone.files:
            return output.replace("129391136", "129391140")
        return output

    monkeypatch.setattr(phone, "shell", measure)
    result = run(cli, preview)
    assert result["measured_change_bytes"] == 4096
    assert phone.files == {DOCUMENT: b"notes"}
    assert (archive / "2022/07/IMG_20220704.jpg").read_bytes() == b"picture"


def named_plan(cli, phone, name="nas", code=0):
    return cli(
        "plan", "--mode", "move", "--alias", name, request=snapshot(phone), code=code
    )


def register(cli, archive):
    data = cli("aliases", "--register", "NAS", "--dest", archive, "--confirm")
    return data["aliases"][0]


def test_named_move_checks_the_whole_set_before_writing(cli, phone, archive):
    register(cli, archive)
    for number in range(90):
        path = f"/sdcard/DCIM/Camera/L'estate à Roma {number}.jpg"
        phone.files[path] = b"example"
    preview = named_plan(cli, phone)
    phone.commands.clear()
    phone.files[path] = b"replaced"
    assert "review again" in run(cli, preview, code=2)
    checks = phone.sent("if [ ! -L ")
    assert 1 < len(checks) < preview["count"]
    assert all(len(check.encode()) <= 4096 for check in checks)
    assert not phone.sent("sha256sum") and not list(archive.iterdir())
    assert len(phone.files) == preview["count"]
    assert not runlog.read_journal() and not cli("pending")["jobs"]


def test_named_move_requires_confirmation_and_preserves_a_collision(
    cli, phone, archive
):
    cli("duplicate-search", "--set", "on", "--confirm")
    register(cli, archive)
    (archive / "different name").write_bytes(b"picture")
    (archive / "notes elsewhere").write_bytes(b"notes")
    (archive / "Notes.txt").write_bytes(b"other")
    preview = named_plan(cli, phone)
    assert outcomes(preview) == ["ready", "collision"]
    assert (
        cli("run", "--mode", "move", "--plan", preview["plan"])["status"] == "dry_run"
    )
    assert len(phone.files) == 2 and not runlog.read_journal()
    result = run(cli, preview)
    assert outcomes(result) == ["archived", "collision"]
    assert [row["removal"] for row in result["items"]] == ["removed", "retained"]
    assert phone.files == {DOCUMENT: b"notes"}
    assert (archive / "Notes.txt").read_bytes() == b"other"
    assert result["phone_free_after"] is not None
    run(cli, preview, code=2)


@pytest.mark.parametrize("kind,word", [("network", "NAS"), ("computer", "PC")])
def test_generic_destination_uses_only_one_registration(
    cli, phone, archive, tmp_path, kind, word
):
    other = tmp_path / "Other"
    other.mkdir()
    cli("destination", "--remember", other, "--confirm")

    def draft(*args, code=0):
        return cli(
            "plan",
            "--mode",
            "copy",
            "--kind",
            kind,
            *args,
            request=snapshot(phone),
            code=code,
        )

    draft(code=2)
    first = cli(
        "aliases",
        "--register",
        "Workspace",
        "--dest",
        archive,
        "--kind",
        kind,
        "--confirm",
    )["aliases"][0]
    assert first["kind"] == kind
    preview = draft("--alias", word)
    assert (
        preview["destination_name"] == "Workspace"
        and preview["destination_kind"] == kind
    )
    assert draft()["destination"] == preview["destination"] == str(archive.resolve())
    draft("--alias", "Unrelated", code=2)
    draft("--dest", other, code=2)
    cli("aliases", "--rename", first["id"], "--name", "New name", "--confirm")
    run(cli, preview, code=2)
    changed = draft("--alias", word)
    assert changed["destination_name"] == "New name"
    assert changed["plan"] != preview["plan"]
    cli("aliases", "--register", word, "--dest", other, "--kind", kind, "--confirm")
    draft("--alias", word, code=2)
    run(cli, changed, code=2)
    # An explicit name remains usable even with two registrations of a kind.
    assert named_plan(cli, phone, word)["destination"] == str(other.resolve())
    other.rename(tmp_path / "Disconnected")
    draft(code=2)
    assert not list(archive.iterdir()) and len(phone.files) == 2


def test_new_conflict_stops_a_named_move_before_the_first_write(cli, phone, archive):
    register(cli, archive)
    preview = named_plan(cli, phone)
    (archive / "Notes.txt").write_bytes(b"different")
    assert "conflicts" in run(cli, preview, code=2)
    assert len(phone.files) == 2 and not runlog.read_journal()
    assert not (archive / "2022").exists()
    assert (archive / "Notes.txt").read_bytes() == b"different"


def test_removing_a_kind_invalidates_preview_even_with_same_exact_name(
    cli, phone, archive
):
    registration = cli(
        "aliases",
        "--register",
        "NAS",
        "--kind",
        "network",
        "--dest",
        archive,
        "--confirm",
    )["aliases"][0]
    preview = cli(
        "plan",
        "--mode",
        "move",
        "--kind",
        "network",
        "--alias",
        "NAS",
        request=snapshot(phone),
    )
    cli(
        "aliases",
        "--rename",
        registration["id"],
        "--name",
        "NAS",
        "--kind",
        "alias",
        "--confirm",
    )
    run(cli, preview, code=2)
    cli("plan", "--mode", "move", "--kind", "network", request=snapshot(phone), code=2)
    assert len(phone.files) == 2 and not list(archive.iterdir())


def test_named_folders_are_explicit_unique_and_per_phone(cli, phone, archive):
    change = ["aliases", "--register", "NAS", "--dest", archive]
    assert cli(*change)["dry_run"]
    assert cli("aliases")["aliases"] == []
    ref = register(cli, archive)["id"]
    assert cli("aliases", serial="OTHER")["aliases"] == []
    assert cli("destination")["destination"] is None
    cli("aliases", "--register", " nas ", "--dest", archive, "--confirm", code=2)
    cli("aliases", "--register", "smb://user@server", "--dest", archive, code=2)
    review = named_plan(cli, phone)
    assert review["alias"] == "nas"
    assert review["capacity_bytes"] >= review["free_bytes"] >= review["bytes"]
    assert review["destination"] == str(archive.resolve())
    assert not list(archive.iterdir())
    cli("aliases", "--rename", ref, "--name", "My drive", "--confirm")
    run(cli, review, code=2)
    named_plan(cli, phone, code=2)
    assert not phone.sent("rm ")
    changed = named_plan(cli, phone, "my DRIVE")
    assert run(cli, changed)["status"] == "complete"
    assert not phone.files
    cli("aliases", "--forget", ref, "--confirm")
    assert cli("aliases")["aliases"] == []
    assert (archive / "Notes.txt").read_bytes() == b"notes"


def test_named_folder_never_falls_back_to_saved_folder(cli, phone, archive, tmp_path):
    from mobopt import destinations

    cli("destination", "--remember", tmp_path, "--confirm")
    named_plan(cli, phone, code=2)
    named_plan(cli, phone, "", code=2)
    ref = register(cli, archive)["id"]
    preview = named_plan(cli, phone)
    old = archive.rename(archive.with_name("disconnected"))
    assert cli("aliases")["aliases"][0]["status"] == "unavailable"
    named_plan(cli, phone, code=2)
    run(cli, preview, code=2)
    archive.mkdir()
    named_plan(cli, phone, code=2)
    run(cli, preview, code=2)
    assert not list(archive.iterdir())
    archive.rmdir()
    old.rename(archive)
    # A legacy/imported duplicate remains manageable by ID, never by position.
    registry = destinations.registry(phone.serial)
    entries = json.loads(registry.read_bytes())
    entries["other"] = {**entries[ref], "name": "nas"}
    registry.write_text(json.dumps(entries))
    assert {e["status"] for e in cli("aliases")["aliases"]} == {"ambiguous"}
    named_plan(cli, phone, code=2)
    run(cli, preview, code=2)
    cli("aliases", "--forget", "other", "--confirm")
    assert cli("aliases")["aliases"][0]["status"] == "ready"
    assert len(phone.files) == 2 and not list(archive.iterdir())


@pytest.mark.parametrize("failure", ["volume", "capacity", "access", "full"])
def test_named_storage_rechecked_before_review_and_execution(
    cli, phone, archive, monkeypatch, failure
):
    register(cli, archive)
    preview = named_plan(cli, phone)
    if failure == "volume":
        monkeypatch.setattr(transfer_plan, "volume_identity", lambda _: "replaced")
    elif failure == "access":
        monkeypatch.setattr(transfer_plan.os, "access", lambda *_: False)
    elif failure == "capacity":

        def offline(_):
            raise OSError("unavailable")

        monkeypatch.setattr(transfer_plan.shutil, "disk_usage", offline)
    else:
        usage = transfer_plan.shutil.disk_usage(archive)
        monkeypatch.setattr(
            transfer_plan.shutil, "disk_usage", lambda _: usage._replace(free=1)
        )
    named_plan(cli, phone, code=2)
    run(cli, preview, code=2)
    assert not list(archive.iterdir()) and len(phone.files) == 2
    assert not phone.sent("rm ")
    if failure != "full":
        row = cli("aliases")["aliases"][0]
        assert row["status"] == "unavailable" and row["free_bytes"] is None


def test_full_named_volume_only_reuses_verified_identical_files(
    cli, phone, archive, monkeypatch
):
    cli("duplicate-search", "--set", "on", "--confirm")
    register(cli, archive)
    (archive / "different name").write_bytes(b"notes")
    (archive / "photo").write_bytes(b"changed")
    usage = transfer_plan.shutil.disk_usage(archive)
    monkeypatch.setattr(
        transfer_plan.shutil, "disk_usage", lambda _: usage._replace(free=0)
    )
    named_plan(cli, phone, code=2)
    assert len(phone.files) == 2
    (archive / "photo").write_bytes(b"picture")
    preview = named_plan(cli, phone)
    assert preview["free_bytes"] == 0
    assert outcomes(run(cli, preview)) == ["archived", "archived"]
    assert not phone.files


def test_duplicate_preference_needs_no_phone_and_only_changes_on_confirm(
    cli, capsys, optimizer_home
):
    assert main(["--json", "transfer", "duplicate-search"]) == 0
    data = json.loads(capsys.readouterr().out)["data"]
    assert data == {"duplicate_search": False, "dry_run": False}
    assert cli("duplicate-search", "--set", "on")["dry_run"]
    assert not cli("duplicate-search")["duplicate_search"]
    cli("duplicate-search", "--set", "on", "--confirm")
    assert cli("duplicate-search", serial="OTHER")["duplicate_search"]
    (optimizer_home / "duplicate-search.json").write_text('{"duplicate_search":"off"}')
    assert "reset" in cli("duplicate-search", code=2)
    cli("duplicate-search", "--set", "off", "--confirm")
    assert not cli("duplicate-search")["duplicate_search"]


@pytest.mark.parametrize("mode", ["copy", "move"])
@pytest.mark.parametrize("deep", [False, True])
def test_default_does_not_walk_even_on_resume_and_keeps_equal_files_separate(
    cli, phone, archive, monkeypatch, mode, deep
):
    import os

    phone.files = {DOCUMENT: b"notes", OTHER: b"notes"}
    if deep:
        nested = archive.joinpath(*["folder"] * 30)
        nested.mkdir(parents=True)
        (nested / "renamed").write_bytes(b"notes")
    walks = []
    walk = os.walk

    def count(root, *args, **kwargs):
        walks.append(root)
        return walk(root, *args, **kwargs)

    monkeypatch.setattr(os, "walk", count)
    preview = plan(cli, phone, archive, mode)
    assert not preview["duplicate_search"]
    cli("duplicate-search", "--set", "on", "--confirm")
    dry = cli("run", "--mode", mode, "--plan", preview["plan"])
    assert not dry["duplicate_search"]
    with monkeypatch.context() as full:
        full.setattr(transfer_plan, "available", lambda _: 0)
        assert run(cli, preview)["status"] == "paused"
    assert len(phone.files) == 2
    assert not resume(cli, preview, confirm=False)["duplicate_search"]
    result = resume(cli, preview)
    assert outcomes(result) == ["copied", "copied"]
    assert (archive / "Notes.txt").read_bytes() == b"notes"
    assert (archive / "Other.pdf").read_bytes() == b"notes"
    assert len(phone.files) == (2 if mode == "copy" else 0)
    assert walks == []


def test_full_disk_only_credits_exact_verified_targets_by_default(
    cli, phone, archive, monkeypatch
):
    import os

    monkeypatch.setattr(os, "walk", lambda *_: pytest.fail("walked destination"))
    register(cli, archive)
    (archive / "renamed").write_bytes(b"picture")
    (archive / "Notes.txt").write_bytes(b"notes")
    usage = transfer_plan.shutil.disk_usage(archive)
    monkeypatch.setattr(
        transfer_plan.shutil, "disk_usage", lambda _: usage._replace(free=0)
    )
    assert "7 more bytes" in named_plan(cli, phone, code=2)
    exact = archive / "2022/07/IMG_20220704.jpg"
    exact.parent.mkdir(parents=True)
    (archive / "renamed").rename(exact)
    preview = named_plan(cli, phone)
    assert cli("run", "--mode", "move", "--plan", preview["plan"])["free_bytes"] == 0
    assert len(phone.files) == 2
    assert outcomes(run(cli, preview)) == ["archived", "archived"]
    assert not phone.files


@pytest.mark.parametrize("search", ["on", "off"])
def test_batch_name_conflicts_never_overwrite(cli, phone, archive, search):
    cli("duplicate-search", "--set", search, "--confirm")
    phone.files = {DOCUMENT: b"notes", "/sdcard/Documents/Notes.txt": b"other"}
    preview = plan(cli, phone, archive, "move")
    assert outcomes(preview) == ["collision", "collision"]
    assert outcomes(run(cli, preview)) == ["collision", "collision"]
    assert len(phone.files) == 2 and not list(archive.iterdir())


def test_racing_writer_wins_over_a_renamed_match(cli, phone, archive, monkeypatch):
    from mobopt.android import transfer

    cli("duplicate-search", "--set", "on", "--confirm")
    phone.files = {DOCUMENT: b"notes"}
    renamed = (archive / "renamed").resolve()
    renamed.write_bytes(b"notes")
    preview = plan(cli, phone, archive, "move")
    digest = transfer.local_sha256

    def competing_writer(path):
        if path == renamed:
            (archive / "Notes.txt").write_bytes(b"other")
        return digest(path)

    monkeypatch.setattr(transfer, "local_sha256", competing_writer)
    result = run(cli, preview)
    assert outcomes(result) == ["collision"]
    assert phone.files[DOCUMENT] == renamed.read_bytes() == b"notes"
    assert (archive / "Notes.txt").read_bytes() == b"other"


def test_renamed_match_does_not_authorize_removal_after_a_new_conflict(
    cli, phone, archive, monkeypatch
):
    cli("duplicate-search", "--set", "on", "--confirm")
    phone.files = {DOCUMENT: b"notes"}
    (archive / "renamed").write_bytes(b"notes")
    preview = plan(cli, phone, archive, "move")
    with monkeypatch.context() as interrupted:

        def disconnected(*args, **kwargs):
            raise OSError("disconnected")

        interrupted.setattr("mobopt.android.transfer.remove_verified", disconnected)
        assert run(cli, preview)["status"] == "paused"
    (archive / "Notes.txt").write_bytes(b"other")
    result = resume(cli, preview)
    assert result["items"][0]["removal"] == "retained"
    assert phone.files[DOCUMENT] == b"notes"


def test_legacy_interrupted_move_retains_renamed_search_and_checks_actual_path(
    cli, phone, archive, monkeypatch
):
    phone.files = {DOCUMENT: b"notes"}
    preview = plan(cli, phone, archive, "move")
    folder = transfer_plan.directory(phone.serial)
    saved = json.loads((folder / preview["plan"] / "plan.json").read_bytes())
    del saved["duplicate_search"]
    preview["plan"] = transfer_plan.fingerprint(saved)
    transfer_plan.write_json(folder / preview["plan"] / "plan.json", saved)
    with monkeypatch.context() as full:
        full.setattr(transfer_plan, "available", lambda _: 0)
        assert run(cli, preview)["status"] == "paused"
    renamed = (archive / "renamed").resolve()
    renamed.write_bytes(b"notes")
    assert resume(cli, preview, confirm=False)["duplicate_search"]
    result = resume(cli, preview)
    assert outcomes(result) == ["archived"]
    assert result["items"][0]["target"] == str(renamed)
    assert not phone.files


def test_smb_without_links_or_exclusive_rename(archive, monkeypatch):
    import ctypes
    import errno
    import os
    from types import SimpleNamespace
    from mobopt.android import transfer

    def no_link(*_):
        raise OSError(errno.ENOTSUP, "no hard links")

    def no_rename(*_):
        ctypes.set_errno(errno.ENOTSUP)
        return -1

    monkeypatch.setattr(transfer.sys, "platform", "darwin")
    monkeypatch.setattr(os, "link", no_link)
    monkeypatch.setattr(
        ctypes, "CDLL", lambda *a, **k: SimpleNamespace(renamex_np=no_rename)
    )
    target = archive / "Photo.jpg"
    partial = archive / ".mobopt-sample"
    partial.write_bytes(b"first")
    transfer.publish(partial, target)
    if os.name == "posix":
        assert target.stat().st_mode & 0o077 == 0
    assert target.read_bytes() == b"first"
    partial.write_bytes(b"second")
    with pytest.raises(FileExistsError):
        transfer.publish(partial, target)
    assert target.read_bytes() == b"first"


@pytest.mark.parametrize("settles", [True, False])
def test_smb_rechecks_bytes_after_a_metadata_refresh(archive, monkeypatch, settles):
    import os
    from mobopt.android import transfer

    path = (archive / "Image.jpg").resolve()
    path.write_bytes(b"sample")
    digest = transfer.local_sha256
    item = dict(digest=digest(path), size=6)
    count = 0

    def refresh(file):
        nonlocal count
        count += 1
        value = digest(file)
        if count == 1 or not settles:
            os.utime(file, (1000 + count, 1000 + count))
        return value

    monkeypatch.setattr(transfer, "local_sha256", refresh)
    assert (
        transfer.verified(transfer_plan.identify(str(archive)), path, item) is settles
    )
    assert count == 2


def test_layout_alias_scope_override_and_stale_review(cli, phone, archive, tmp_path):
    register(cli, archive)
    layout = "layout", "--dest", archive
    default = plan(cli, phone, archive)
    assert default["layout"] == "year-month"
    assert [row["target"] for row in default["items"]] == [
        "2022/07/IMG_20220704.jpg",
        "Notes.txt",
    ]
    assert cli(*layout, "--set", "original")["dry_run"]
    assert cli(*layout)["layout"] == "year-month"
    saved = cli(*layout, "--set", "original", "--confirm")
    assert cli(*layout, serial="OTHER")["layout"] == "year-month"
    assert cli("layout", "--dest", tmp_path)["layout"] == "year-month"
    assert "review again" in run(cli, default, code=2)
    assert not list(archive.iterdir())
    inherited = named_plan(cli, phone)
    assert [row["target"] for row in inherited["items"]] == [
        "DCIM/IMG_20220704.jpg",
        "Download/Notes.txt",
    ]
    flat = cli(
        "plan",
        "--mode",
        "copy",
        "--alias",
        "NAS",
        "--layout",
        "flat",
        request=snapshot(phone),
    )
    assert flat["items"][0]["target"] == "IMG_20220704.jpg"
    assert cli(*layout)["layout"] == "original"
    archive.rename(archive.with_name("unmounted"))
    archive.mkdir()
    assert cli(*layout)["layout"] == "year-month"
    cli(*layout, "--set", "flat", "--confirm", "--binding", saved["binding"], code=2)
    run(cli, flat, code=2)
    assert not list(archive.iterdir())


def test_layout_replans_conflicts_and_resumes_original_tree(cli, phone, archive):
    phone.files = {
        "/sdcard/DCIM/Camera/a.jpg": b"one",
        "/sdcard/Pictures/a.jpg": b"two",
        "/storage/0A1B-2C3D/DCIM/Other/a.jpg": b"one",
    }
    cli("layout", "--dest", archive, "--set", "original", "--confirm")
    preview = plan(cli, phone, archive)
    flat = cli(
        "plan",
        "--mode",
        "copy",
        "--dest",
        archive,
        "--layout",
        "flat",
        request=snapshot(phone),
    )
    assert preview["plan"] != flat["plan"]
    assert outcomes(flat) == ["collision"] * 3
    assert outcomes(run(cli, flat)) == ["collision"] * 3
    assert not list(archive.iterdir())
    cli("stop", "--mode", "copy", "--plan", preview["plan"], "--confirm")
    assert run(cli, preview)["status"] == "paused"
    cli("layout", "--dest", archive, "--set", "flat", "--confirm")
    assert resume(cli, preview, confirm=False)["layout"] == "original"
    assert outcomes(resume(cli, preview)) == ["copied"] * 3
    assert (archive / "DCIM/Camera/a.jpg").read_bytes() == b"one"
    assert (archive / "DCIM/Other/a.jpg").read_bytes() == b"one"
    assert (archive / "Pictures/a.jpg").read_bytes() == b"two"


def test_original_layout_blocks_symlink_and_file_parent(cli, phone, archive, tmp_path):
    phone.files = {
        "/sdcard/DCIM/Camera/a.jpg": b"one",
        "/storage/0A1B-2C3D/DCIM/Camera": b"two",
        "/sdcard/Pictures/nested/b.jpg": b"one",
    }
    (archive / "Pictures").symlink_to(tmp_path, target_is_directory=True)
    cli("layout", "--dest", archive, "--set", "original", "--confirm")
    preview = plan(cli, phone, archive)
    assert outcomes(preview) == ["collision"] * 3
    assert outcomes(run(cli, preview)) == ["collision"] * 3
    assert not (tmp_path / "nested").exists()


def test_personal_layout_priority_and_return_to_default(cli, phone, archive):
    default = "default-layout", "--set"
    assert cli(*default, "flat")["dry_run"]
    assert cli("default-layout")["layout"] == "year-month"
    before = plan(cli, phone, archive)
    cli(*default, "flat", "--confirm")
    assert "review again" in run(cli, before, code=2)
    assert cli("default-layout", serial="OTHER")["layout"] == "flat"
    inspected = cli("layout", "--dest", archive)
    assert inspected["layout"] == "flat" and inspected["inherited"]
    change = (
        "aliases",
        "--register",
        "NAS",
        "--dest",
        archive,
        "--binding",
        inspected["binding"],
        "--layout",
        "original",
    )
    assert cli(*change)["aliases"][0]["layout"] == "original"
    assert cli("aliases")["aliases"] == []
    assert plan(cli, phone, archive)["layout"] == "flat"
    row = cli(*change, "--confirm")["aliases"][0]
    assert not row["inherited"] and row["layout"] == "original"
    cli(*default, "year-month", "--confirm")
    assert plan(cli, phone, archive)["layout"] == "original"
    assert cli("layout", "--dest", archive, serial="OTHER")["layout"] == "year-month"
    saved = named_plan(cli, phone)
    assert saved["layout"] == "original"
    once = cli(
        "plan",
        "--mode",
        "copy",
        "--alias",
        "NAS",
        "--layout",
        "flat",
        request=snapshot(phone),
    )
    assert once["layout"] == "flat"
    assert named_plan(cli, phone)["layout"] == "original"
    reset = (
        "aliases",
        "--rename",
        row["id"],
        "--name",
        "NAS",
        "--binding",
        row["binding"],
        "--layout",
        "default",
    )
    assert cli(*reset)["dry_run"]
    assert named_plan(cli, phone)["layout"] == "original"
    restored = cli(*reset, "--confirm")["aliases"][0]
    assert restored["inherited"] and restored["layout"] == "year-month"
    assert "review again" in run(cli, saved, code=2)
    assert run(cli, once)["status"] == "complete"
    cli(*default, "flat", "--confirm")
    assert named_plan(cli, phone)["layout"] == "flat"


def test_replaced_volume_cannot_receive_name_or_layout(cli, archive):
    inspected = cli("layout", "--dest", archive)
    archive.rename(archive.with_name("previous"))
    archive.mkdir()
    cli(
        "aliases",
        "--register",
        "NAS",
        "--dest",
        archive,
        "--binding",
        inspected["binding"],
        "--layout",
        "flat",
        "--confirm",
        code=2,
    )
    assert cli("aliases")["aliases"] == []
    assert cli("layout", "--dest", archive)["inherited"]


def test_failed_folder_setting_restores_registration(cli, archive, monkeypatch):
    row = register(cli, archive)
    write = transfer_plan.write_json

    def fail_layout(path, data):
        if path.parent.name == "layouts":
            raise OSError("no space")
        write(path, data)

    monkeypatch.setattr(transfer_plan, "write_json", fail_layout)
    cli(
        "aliases",
        "--rename",
        row["id"],
        "--name",
        "Updated",
        "--binding",
        row["binding"],
        "--layout",
        "flat",
        "--confirm",
        code=2,
    )
    (restored,) = cli("aliases")["aliases"]
    assert restored["name"] == "NAS" and restored["id"] == row["id"]
    assert restored["inherited"] and restored["layout"] == "year-month"
