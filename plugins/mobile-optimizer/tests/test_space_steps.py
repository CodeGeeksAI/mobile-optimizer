"""One exact approval per step, with real simulated copies and app checks."""

import io
import json

import pytest

from fakes import inventory_phone
from mobopt import cli, runlog, space_plan
from mobopt.android import optimization
from mobopt.android.browser import file_id

MOVIE = "/sdcard/Movies/clip.mp4"
APK = "/sdcard/Download/installer.apk"
KEEP = "/sdcard/DCIM/20240101.jpg"
PACKAGE = "com.example.chat"


@pytest.fixture
def phone(monkeypatch):
    device = inventory_phone()
    device.outputs.update(
        {"find /sdcard/ -mindepth": "\nfolders exit 0\n", "pm trim-caches": ""}
    )
    device.files.update({MOVIE: b"movie", APK: b"install", KEEP: b"photo"})
    monkeypatch.setattr(cli, "select_device", lambda serial: device)
    return device


@pytest.fixture
def goal(phone, capsys, monkeypatch):
    request = dict(plan_id=space_plan.measure(phone), target_bytes=1000, selected=[])

    def invoke(*args, fail=False, step="step"):
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(request)))
        code = cli.main(
            ["--serial", phone.serial, "--json", "space", step, *map(str, args)]
        )
        output = capsys.readouterr()
        assert code == (2 if fail else 0), output.err
        return output.err if fail else json.loads(output.out)["data"]

    def choose(identity, action):
        key = file_id(phone.serial, identity) if identity.startswith("/") else identity
        request["selected"].append(dict(id=key, action=action))

    def apply(review, *args, **kwargs):
        return invoke("--confirm", "--review", review["review"], *args, **kwargs)

    invoke.apply = apply
    invoke.choose = choose
    invoke.request = request
    return invoke


def test_space_step_transfer_then_recheck_nas_and_separate_trash(
    phone, goal, tmp_path, monkeypatch
):
    goal.choose(APK, "trash")
    goal.choose(MOVIE, "move")
    goal.choose(KEEP, "trash")
    goal.request["exclude_photos"] = True
    folder = tmp_path / "volume"
    folder.mkdir()
    transfer = goal("--dest", folder)
    assert transfer["action"] == "move" and transfer["detail"]["count"] == 1
    assert transfer["detail"]["timings"]["preview_us"]
    assert transfer["requires_media"]
    goal.apply(transfer, fail=True)
    transfer = goal("--dest", folder)
    assert MOVIE in phone.files
    monkeypatch.setattr(optimization, "free_space", lambda device: 200)
    plan = goal.apply(transfer, "--allow-media")
    assert MOVIE not in phone.files and APK in phone.files
    assert plan["observed_gap_bytes"] == 1000 and plan["estimated_bytes"] == len(
        b"install"
    )
    goal.apply(transfer, "--allow-media", fail=True)
    trash = goal()
    assert trash["action"] == "trash" and trash["detail"]["count"] == 1
    offline = folder.rename(tmp_path / "offline")
    goal.apply(trash, "--allow-media", fail=True)
    assert APK in phone.files
    offline.rename(folder)
    fresh = goal()
    goal.apply(trash, "--allow-media", fail=True)
    fresh = goal()
    assert not fresh["requires_media"]
    monkeypatch.setattr(optimization, "free_space", lambda device: 231)
    done = goal.apply(fresh)
    assert done["observed_gap_bytes"] == 969 and not done["selected"]
    assert APK not in phone.files and KEEP in phone.files
    assert [r["removal"] for r in done["outcomes"]] == ["removed", "removed"]
    assert {"move", "trash"} <= {r["action"] for r in runlog.read_journal(phone.serial)}


def test_space_step_cache_once_and_new_protection(phone, goal):
    for _ in range(2):
        goal.choose("trim-caches", "trim-caches")
    goal.choose("app:" + PACKAGE, "uninstall")
    review = goal()
    assert review["action"] == "trim-caches"
    done = goal.apply(review)
    assert done["next_action"] == "uninstall"
    goal.apply(review, fail=True)
    assert len(phone.sent("pm trim-caches")) == 1
    app = goal()
    assert app["detail"]["package"] == PACKAGE
    phone.outputs["settings get secure"] = PACKAGE + "/.Keyboard"
    goal.apply(app, fail=True)
    assert not phone.sent("pm uninstall")
    goal.apply(app, fail=True)
    assert len(phone.sent("pm trim-caches")) == 1


def test_space_step_stale_edit_and_interrupted_transfer(phone, goal, tmp_path):
    other = "/sdcard/Movies/second.mp4"
    phone.files[other] = b"2"
    goal.request["plan_id"] = space_plan.measure(phone)
    for path in (MOVIE, other):
        goal.choose(path, "copy")
    goal.choose(APK, "trash")
    first = goal("--dest", tmp_path)
    goal.request["excluded"] = [file_id(phone.serial, MOVIE)]
    goal.apply(first, fail=True)
    goal.request["excluded"] = []
    review = goal("--dest", tmp_path)
    phone.corrupt_on_pull.add(other)
    paused = goal.apply(review)
    assert paused["resuming"] and paused["next_action"] == "copy"
    assert paused["outcomes"][1]["status"] == "unverified"
    goal.apply(review, fail=True)
    assert APK in phone.files
    phone.corrupt_on_pull.clear()
    resume = goal()
    assert resume["detail"]["status"] == "dry_run"
    assert resume["detail"]["items"][0]["outcome"] == "copied"
    assert goal.apply(resume)["next_action"] == "trash"
    assert (
        len(
            [
                r
                for r in runlog.read_journal(phone.serial)
                if json.loads(r["detail"])["path"] == MOVIE
            ]
        )
        == 1
    )


def test_space_step_partial_move_blocks_dependent_deletion(
    phone, goal, tmp_path, monkeypatch
):
    goal.choose(MOVIE, "move")
    goal.choose(APK, "trash")
    monkeypatch.setattr(
        "mobopt.android.transfer.remove_verified", lambda *a, **k: "missing"
    )
    partial = goal.apply(goal("--dest", tmp_path), "--allow-media")
    assert partial["transfer_blocked"] and not partial["resuming"]
    assert partial["next_action"] is None
    goal(fail=True)
    assert APK in phone.files


def test_space_step_edit_cancels_token_and_thumbnail_exclusions(phone, goal):
    thumb = "/sdcard/DCIM/.thumbnails/14.jpg"
    phone.files[thumb] = b"thumbnail"
    goal.request["plan_id"] = space_plan.measure(phone)
    goal.choose("thumbnail-cache", "thumbnail-cache")
    first = goal()
    goal.request["excluded"] = [file_id(phone.serial, thumb)]
    filtered = goal(step="edit")
    assert not filtered["selected"]
    assert not any(
        row.get("file", {}).get("path") == thumb for row in filtered["candidates"]
    )
    goal.request["excluded"] = []
    goal.apply(first, fail=True)
    assert thumb in phone.files
    fresh = goal()
    assert fresh["detail"]["paths"] == [thumb]
    goal.apply(fresh)
    assert thumb not in phone.files


def test_space_step_app_and_cache_do_not_replay_after_lost_reply(
    phone, goal, monkeypatch
):
    goal.choose("trim-caches", "trim-caches")
    goal.choose("app:" + PACKAGE, "uninstall")
    token = goal()
    original = optimization.trim_caches

    def interrupted(*args):
        original(*args)
        raise OSError("reply lost")

    monkeypatch.setattr(optimization, "trim_caches", interrupted)
    goal.apply(token, fail=True)
    plan = goal(step="edit")
    assert (
        plan["outcomes"][0]["status"] == "uncertain"
        and plan["observed_gap_bytes"] is None
    )
    assert len(phone.sent("pm trim-caches")) == 1
    fresh = goal()
    assert fresh["action"] == "uninstall"
    assert goal.apply(fresh)["next_action"] is None
    goal.apply(fresh, fail=True)
    assert len(phone.sent("pm uninstall")) == 1
