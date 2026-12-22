"""Cleanup items use the same file identities, approvals and recovery as Files."""

import io
import json
import sys
from pathlib import Path

import pytest

from fakes import FakePhone
from mobopt import transfer_plan, trash
from mobopt.android.adb import AdbError
from mobopt.android.browser import file_id
from mobopt.cli import main

SENT = "/sdcard/Android/media/com.whatsapp/WhatsApp/Media/Images/Sent/"
PHOTO = SENT + "only.jpg"
KEEP = SENT + "keep.jpg"
INSTALLER = "/sdcard/Download/keep.apk"
OTHER = "/sdcard/Download/test.apk"


@pytest.fixture
def phone(monkeypatch):
    device = FakePhone(
        {PHOTO: b"one photo", KEEP: b"second", INSTALLER: b"kept", OTHER: b"file"},
        outputs={"getprop": "samsung", "find /sdcard/ -mindepth": "\nfolders exit 0"},
    )
    for module in ("cli", "deletion", "transfer"):
        monkeypatch.setattr(f"mobopt.{module}.select_device", lambda serial: device)
    return device


@pytest.fixture
def cli(capsys, monkeypatch, phone):
    def invoke(*args, request=None, code=0):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
        status = main(["--serial", phone.serial, "--json", *map(str, args)])
        output = capsys.readouterr()
        assert status == code, output.err
        return output.err if code else json.loads(output.out)["data"]

    return invoke


def inspect(cli, group):
    plan = cli("cleanup", "plan")
    return cli("cleanup", "show", "--plan-id", plan["plan_id"], "--group", group)[
        "items"
    ]


def marked(cli, phone, *paths):
    rows = {item["path"]: item for item in inspect(cli, "whatsapp-sent")}
    selection = None
    for path in paths:
        item = rows[path]
        selection = cli(
            "files",
            "select",
            request=dict(
                serial=phone.serial,
                action="mark",
                files=[item],
                id=item["id"],
                selection=selection,
            ),
        )
    return selection


def test_public_candidates_and_inspection_only_paths(cli, phone):
    phone.files.update(
        {
            "/sdcard/DCIM/.thumbnails/original.jpg": b"personal",
            "/sdcard/Pictures/.trashed-123-image.jpg": b"bin",
            "/sdcard/Download/edit.tmp": b"temporary",
            "/sdcard/cache/edit.tmp": b"skip",
        }
    )
    for group in ("whatsapp-sent", "app-installers", "temp-files", "gallery-bin"):
        item = inspect(cli, group)[0]
        assert item["id"] == file_id(phone.serial, item["path"])
        assert item["category"]
    assert "id" not in inspect(cli, "thumbnail-cache")[0]
    assert "id" not in inspect(cli, "temp-files")[1]


@pytest.mark.parametrize("failure", ["unverified", "unavailable"])
def test_interrupted_batch_recovers_the_only_verified_photo(
    cli, phone, tmp_path, monkeypatch, failure
):
    later = SENT + "later.jpg"
    phone.files[later] = b"pending"
    request = marked(cli, phone, PHOTO, KEEP, later)
    preview = cli("delete", "plan", request=request)
    assert preview["mode"] == "trash"
    args = ("delete", "run", "--plan", preview["plan"], "--confirm")
    assert "--allow-media" in cli(*args, code=2)
    cli(*args, "--allow-media", "--permanent", code=2)
    if failure == "unverified":
        phone.corrupt_on_pull.add(KEEP)
    else:
        pull = phone.pull

        def disconnect(phone_path, local_path, timeout):
            if phone_path == KEEP:
                raise AdbError("lost USB")
            pull(phone_path, local_path, timeout)

        monkeypatch.setattr(phone, "pull", disconnect)
    result = cli(*args, "--allow-media")
    assert result["removed"] == 1 and result["status"] == "partial"
    assert PHOTO not in phone.files and phone.files[KEEP] == b"second"
    assert result["items"][1]["outcome"] == failure
    assert later in phone.files and result["items"][2]["outcome"] == "pending"
    record = result["items"][0]["record"]
    history = cli("journal")["entries"]
    assert any(row["recovery"] and row["outcome"] == "trashed" for row in history)
    action = ("trash", "recover", "--record", record, "--dest", tmp_path)
    review = cli(*action)["review"]
    recovered = cli(*action, "--review", review, "--confirm")
    assert Path(recovered["destination"]).read_bytes() == b"one photo"


@pytest.mark.parametrize("reason", ["full", "unavailable"])
def test_failed_trash_keeps_the_exclusion(cli, phone, tmp_path, monkeypatch, reason):
    request = marked(cli, phone, PHOTO, KEEP)
    request = cli(
        "files",
        "select",
        request=dict(
            serial=phone.serial,
            action="unmark",
            selection=request,
            id=file_id(phone.serial, KEEP),
        ),
    )
    disk = tmp_path / "Disk"
    disk.mkdir()
    preview = cli("delete", "plan", "--dest", disk, request=request)
    assert [row["path"] for row in preview["items"]] == [PHOTO]
    if reason == "full":
        monkeypatch.setattr(transfer_plan, "available", lambda _: 0)
    else:
        disk.rename(tmp_path / "lost")
    result = cli(
        "delete", "run", "--plan", preview["plan"], "--allow-media", "--confirm"
    )
    assert result["removed"] == 0 and result["items"][0]["outcome"] == reason
    assert KEEP in phone.files and PHOTO in phone.files
    assert not list(trash.records(phone.serial))


def test_archive_excludes_installer_and_rechecks_bytes(cli, phone, tmp_path):
    request = dict(
        serial=phone.serial,
        action="select-matching",
        scan_status="complete",
        files=inspect(cli, "app-installers"),
    )
    selected = cli("files", "select", request=request)
    selected = cli(
        "files",
        "select",
        request=dict(
            serial=phone.serial,
            action="unmark",
            selection=selected,
            id=file_id(phone.serial, INSTALLER),
        ),
    )
    args = ("transfer", "plan", "--mode", "move", "--dest", tmp_path)
    preview = cli(*args, request=selected)
    assert [row["path"] for row in preview["items"]] == [OTHER]
    phone.files[OTHER] = b"edit"
    run = ("transfer", "run", "--mode", "move", "--confirm", "--plan")
    stale = cli(*run, preview["plan"])
    assert stale["items"][0]["outcome"] == "changed"
    assert phone.files[OTHER] == b"edit"
    fresh = cli(*args, request=selected)
    result = cli(*run, fresh["plan"])
    assert result["status"] == "complete"
    assert (tmp_path / "test.apk").read_bytes() == b"edit"
    assert INSTALLER in phone.files and OTHER not in phone.files
