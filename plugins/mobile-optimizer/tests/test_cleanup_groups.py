"""Cleanup discovery and inspection are read-only and scoped to one phone."""

import pytest

from fakes import FakePhone
from mobopt.android import cleanup
from mobopt.android.files import PhoneFile
from mobopt.errors import OptimizerError


def phone(files=None):
    return FakePhone(
        files=files,
        outputs={
            "getprop": "samsung",
            "find /sdcard/ -mindepth": "/sdcard/Empty\0\nfolders exit 0\n",
        },
    )


def by_id(report):
    return {group["id"]: group for group in report.data["groups"]}


def test_read_only_plan_classifies_once_and_keeps_private_paths_out():
    files = {
        "/sdcard/Download/.trashed-1.apk": b"one",  # also matches installer rule
        "/sdcard/Download/b.apk": b"two",
        "/sdcard/DCIM/.thumbnails/12.jpg": b"jpeg",
        "/sdcard/Android/.Trash/item.jpg": b"photo",
        "/sdcard/WhatsApp/Media/Audio/Sent/song.mp3": b"audio",
        "/sdcard/Android/DATA/app/a.tmp": b"secret",
        "/sdcard/Android/obb/app/b.tmp": b"secret",
        "/sdcard/Android/sandbox/c.tmp": b"secret",
        "/sdcard/Movies/../private.tmp": b"secret",
    }
    device = phone(files)
    report = cleanup.plan(device)
    groups = by_id(report)
    assert groups["gallery-bin"]["handling"] == "review"
    assert groups["app-installers"]["count"] == 1
    assert groups["thumbnail-cache"]["handling"] == "regenerable"
    assert groups["samsung-gallery-bin"]["handling"] == "personal"
    assert groups["whatsapp-sent"]["contains_media"]
    assert groups["empty-folders"]["bytes"] == 0
    assert groups["empty-folders"]["count"] == 1
    assert groups["app-caches"]["coverage"] == "estimated"
    assert groups["app-caches"]["count"] is None
    assert "temp-files" not in groups
    assert all("items" not in group for group in groups.values())
    assert device.files == files


def test_ambiguous_thumbnail_is_personal_and_requires_review():
    device = phone({"/sdcard/DCIM/.thumbnails/original.jpg": b"photo"})
    group = by_id(cleanup.plan(device))["thumbnail-cache"]
    assert group["handling"] == "personal"
    assert group["contains_media"]
    assert "Inspect every file" in group["note"]


def test_partial_reused_scan_unknown_cache_and_denied_folder_access():
    device = phone()
    device.outputs["find /sdcard/ -mindepth"] = "denied\nfolders exit 1\n"
    scan = ([PhoneFile(42, 123, "/sdcard/Download/one.tmp")], "partial")
    report = cleanup.plan(device, scan=scan, categories={})
    assert report.data["coverage"] == "partial"
    groups = by_id(report)
    assert groups["temp-files"]["coverage"] == "partial"
    assert groups["empty-folders"]["count"] is None
    assert groups["app-caches"]["bytes"] is None
    assert groups["app-caches"]["coverage"] == "unavailable"
    path = cleanup.managed_plan_path(device.serial, report.data["plan_id"])
    details = cleanup.show(device, path, "app-caches", 50)
    assert not details.data["items"]
    assert "did not provide" in details.notes[-1]

    zero = cleanup.plan(device, scan=scan, categories={"App Cache": 0})
    assert by_id(zero)["app-caches"]["bytes"] == 0
    assert not device.sent("dumpsys diskstats")
    assert not device.sent("find /sdcard/ -type f")
    device.outputs["dumpsys diskstats"] = ""
    review = cleanup.apply(device, path, ["app-caches"], False, confirm=False)
    assert review.data["estimate_bytes"] is None
    assert not device.sent("pm trim-caches")


def test_show_largest_and_more_from_the_same_plan_without_a_second_scan():
    device = phone({f"/sdcard/{i}.tmp": b"x" * i for i in range(1, 53)})
    first = cleanup.plan(device)
    path = cleanup.managed_plan_path(device.serial, first.data["plan_id"])
    second = cleanup.plan(device)
    assert second.data["plan_id"] != first.data["plan_id"]
    commands = device.commands.copy()
    report = cleanup.show(device, path, "temp-files", 50)
    assert report.tables[0].title == "50 of 52 items, largest first"
    assert [item["size"] for item in report.data["items"]] == list(range(52, 2, -1))
    more = cleanup.show(device, path, "temp-files", 100)
    assert len(more.data["items"]) == 52
    assert device.commands == commands
    device.serial = "FAKE456"
    with pytest.raises(OptimizerError, match="another|made for device"):
        cleanup.show(device, path, "temp-files", 50)
    with pytest.raises(OptimizerError, match="current cleanup plan"):
        cleanup.managed_plan_path(device.serial, "../elsewhere")
