"""A combined goal has no authority to change the device."""

import io
import json

import pytest

from fakes import inventory_phone
from mobopt import cli, space_plan
from mobopt.android import apps, cleanup
from mobopt.android.files import PhoneFile
from mobopt.errors import OptimizerError
from mobopt.render import human_size

GB = 1024**3


def phone():
    device = inventory_phone()
    device.outputs["find /sdcard/ -mindepth"] = "\nfolders exit 0\n"
    return device


def choose(row, action):
    return {"id": row["id"], "action": action}


def test_space_plan_reuses_measurements_and_never_fills_a_shortfall():
    device = phone()
    installer = PhoneFile(round(8.2 * GB), 400, "/sdcard/Download/test.apk")
    photo = PhoneFile(2 * GB, 100, "/sdcard/WhatsApp/Media/Images/Sent/one.jpg")
    video = PhoneFile(GB, 100, "/sdcard/Movies/clip.mp4")
    scan = ([installer, photo, installer, video], "partial")
    groups = cleanup.plan(device, scan=scan, categories={}).data
    inventory = apps.inventory(device)
    commands = device.commands.copy()
    plan_id = space_plan.measure(
        device, scan=scan, cleanup_data=groups, inventory=inventory
    )
    request = dict(plan_id=plan_id, target_bytes=10 * GB)

    def edit(**changes):
        return space_plan.edit(device.serial, {**request, **changes})

    plan = edit()
    assert not plan["selected"] and plan["shortfall_bytes"] == 10 * GB
    assert plan["coverage"]["files"] == plan["coverage"]["cleanup"] == "partial"
    files = [row for row in plan["candidates"] if "file" in row]
    assert len(files) == 3
    apk, picture, clip = files
    assert apk["kind"] == picture["kind"] == "cleanup"
    moves = [choose(apk, "trash"), choose(picture, "move"), choose(clip, "copy")]
    updated = edit(selected=moves, excluded=[picture["id"]])
    assert len(updated["selected"]) == 2
    assert human_size(updated["estimated_bytes"]) == "8.2 GB"
    assert human_size(updated["shortfall_bytes"]) == "1.8 GB"
    assert edit(selected=moves[1:], exclude_photos=True)["estimated_bytes"] == 0
    assert edit(selected=moves, exclude_photos=True)["selected"] == updated["selected"]
    with pytest.raises(OptimizerError, match="only one"):
        edit(selected=[choose(apk, "move"), choose(apk, "trash")])
    with pytest.raises(OptimizerError):
        edit(selected=[dict(id="invented", action="move")])
    with pytest.raises(OptimizerError):
        space_plan.edit("OTHER", request)
    assert device.commands == commands


def test_space_plan_cache_and_app_estimates_never_overlap(monkeypatch, capsys):
    device = phone()
    device.files["/sdcard/DCIM/.thumbnails/14.jpg"] = b"thumbnail"
    monkeypatch.setattr(cli, "select_device", lambda serial: device)

    def run(step, **changes):
        monkeypatch.setattr(
            "sys.stdin", io.StringIO(json.dumps(dict(target_bytes=10 * GB, **changes)))
        )
        assert cli.main(["--serial", device.serial, "--json", "space", step]) == 0
        return json.loads(capsys.readouterr().out)["data"]

    report = run("scan")
    assert len(device.sent("find /sdcard/ -type f")) == 1
    assert len(device.sent("dumpsys diskstats")) == 1
    items = {row["id"]: row for row in report["candidates"]}
    assert "app:com.android.systemui" not in items
    app = items["app:com.example.chat"]
    unknown = items["app:com.example.old"]
    cache = items["trim-caches"]
    assert items["thumbnail-cache"]["bytes"] == len(b"thumbnail")
    commands = device.commands.copy()
    monkeypatch.setattr(
        cli, "select_device", lambda serial: pytest.fail("unexpected scan")
    )
    actions = [choose(cache, "trim-caches")] * 2 + [
        choose(app, "uninstall"),
        choose(unknown, "uninstall"),
    ]
    updated = run("edit", plan_id=report["plan_id"], selected=actions)
    assert len(updated["selected"]) == 3
    assert (
        updated["estimated_bytes"] == cache["bytes"] + app["bytes"] - app["cache_bytes"]
    )
    assert updated["selected"][-1]["estimated_bytes"] is None
    only_app = run("edit", plan_id=report["plan_id"], selected=actions[2:])
    assert only_app["estimated_bytes"] == app["bytes"]
    protected = run(
        "edit", plan_id=report["plan_id"], selected=actions, exclude_photos=True
    )
    assert [row["id"] for row in protected["selected"]] == ["trim-caches"]
    assert device.commands == commands
    assert not device.sent("pm uninstall") and not device.sent("pm trim-caches")


def test_space_plan_unavailable_sources_and_cache_do_not_claim_bytes():
    device = phone()
    plan_id = space_plan.measure(
        device,
        scan=([], "unavailable"),
        cleanup_data=cleanup.plan(device, scan=([], "unavailable"), categories={}).data,
        inventory=[],
    )
    request = dict(
        plan_id=plan_id,
        target_bytes=1,
        selected=[dict(id="trim-caches", action="trim-caches")],
    )
    result = space_plan.edit(device.serial, request)
    assert result["coverage"]["apps"] == "unavailable"
    assert result["selected"][0]["estimated_bytes"] is None
    assert result["shortfall_bytes"] == 1
    with pytest.raises(OptimizerError):
        space_plan.edit(device.serial, {**request, "plan_id": "../elsewhere"})
