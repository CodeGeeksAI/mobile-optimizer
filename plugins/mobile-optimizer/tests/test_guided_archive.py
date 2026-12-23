"""One fictional library in both Offload and the desktop Files workflow."""

import io
import json
import sys
from pathlib import Path

import pytest

from fakes import MODIFIED, FakePhone
from mobopt import cli, selection, transfer_plan
from mobopt.android import offload
from mobopt.android.browser import file_id
from mobopt.errors import OptimizerError

PHOTO = "/sdcard/DCIM/Camera/IMG_20200630.jpg"
MOVIE = "/sdcard/Movies/clip.mp4"
NEW = "/sdcard/DCIM/Camera/20240101.mp4"
CHAT = "/sdcard/Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Images/a.jpg"
DRAWING = "/sdcard/Pictures/sketch.png"


def inventory(phone, **criteria):
    return dict(
        serial=phone.serial,
        status="partial",
        files=[
            dict(
                id=file_id(phone.serial, path),
                path=path,
                size=len(content),
                modified=MODIFIED,
            )
            for path, content in phone.files.items()
        ],
        **criteria,
    )


@pytest.mark.parametrize("mode", ["copy", "move"])
@pytest.mark.parametrize("search", [False, True])
def test_guided_archive_matches_offload(monkeypatch, tmp_path, capsys, mode, search):
    class Phone(FakePhone):
        def shell(self, command, **kwargs):
            if command.startswith("find /sdcard/Pictures/"):
                return "find: permission denied\nfind exit 1\n"
            return super().shell(command, **kwargs)

    phone = Phone({PHOTO: b"pic", MOVIE: b"movie", NEW: b"new", CHAT: b"chat"})
    roots = [*offload.DEFAULT_ROOTS, "/sdcard/DCIM", "/sdcard/DCIM/Camera/"]
    transfer_plan.duplicate_search(search, confirm=True)
    (tmp_path / "renamed.jpg").write_bytes(phone.files[PHOTO])
    host = offload.plan(phone, str(tmp_path), "all", 2024, 0, roots).data
    assert host["gaps"] == ["/sdcard/Pictures/"]
    planned = json.loads(Path(host["plan"]).read_text())["items"]
    assert [item["date_source"] for item in planned] == ["name", "modified"]
    monkeypatch.setattr("mobopt.transfer.select_device", lambda _: phone)

    def invoke(*args, request=None):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
        assert cli.main(["--json", "--serial", phone.serial, *map(str, args)]) == 0
        return json.loads(capsys.readouterr().out)["data"]

    snapshot = inventory(phone, roots=roots, before_year=2024)
    guided = invoke("files", "archive", request=snapshot)
    assert (
        guided["years"]
        == host["years"]
        == [
            dict(year="2020", count=1, bytes=3),
            dict(year="2023", count=1, bytes=5),
        ]
    )
    reviewed = guided["selection"]
    assert reviewed["scope"] == dict(count=2, status="partial")
    assert [row["path"] for row in reviewed["files"]] == [PHOTO, MOVIE]
    plan = invoke(
        "transfer", "plan", "--dest", tmp_path, "--mode", mode, request=reviewed
    )
    assert plan["duplicate_search"] == host["duplicate_search"] == search
    assert [row["target"] for row in plan["items"]] == [
        item["target"] for item in planned
    ]
    assert len(phone.files) == 4
    phone.files["/sdcard/DCIM/late.mp4"] = b"late"
    result = invoke(
        "transfer", "run", "--mode", mode, "--plan", plan["plan"], "--confirm"
    )
    photo, movie = result["items"]
    assert movie["outcome"] == "copied"
    assert photo["outcome"] == ("archived" if search else "copied")
    if search:
        assert Path(photo["target"]).name == "renamed.jpg"
    assert (PHOTO in phone.files) == (mode == "copy")
    assert (MOVIE in phone.files) == (mode == "copy")
    assert {NEW, CHAT, "/sdcard/DCIM/late.mp4"} <= phone.files.keys()


def test_guided_archive_keeps_individual_review_for_uncertain_images():
    phone = FakePhone({DRAWING: b"x" * 2**20, CHAT: b"y", MOVIE: b"v"})
    query = inventory(phone, kind="image", min_size_mb=1)
    selected = offload.archive_snapshot(query, phone.serial).data["selection"]
    assert selected["count"] == 1
    assert selected["needs_review"] == [file_id(phone.serial, DRAWING)]
    with pytest.raises(OptimizerError, match="uncertain"):
        selection.snapshot(phone.serial, selected, removal=True)
    query.update(roots=["/sdcard/Android/media"], min_size_mb=0)
    chat = offload.archive_snapshot(query, phone.serial).data["selection"]
    assert [file["path"] for file in chat["files"]] == [CHAT]


@pytest.mark.parametrize(
    "change",
    [
        dict(status="cancelled"),
        dict(roots=[]),
        dict(roots=["/sdcard/Android/data"]),
        dict(roots=["/sdcard/DCIM/../"]),
        dict(before_year=False),
        dict(min_size_mb=-1),
        dict(kind="pdf"),
        dict(serial="OTHER"),
    ],
)
def test_guided_archive_rejects_invalid_scope(change):
    phone = FakePhone({MOVIE: b"movie"})
    with pytest.raises(OptimizerError):
        offload.archive_snapshot({**inventory(phone), **change}, phone.serial)
