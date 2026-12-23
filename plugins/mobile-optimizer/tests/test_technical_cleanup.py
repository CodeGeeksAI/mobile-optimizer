"""One reviewed group can clear only verified technical items."""

import json
from pathlib import Path

import pytest

from fakes import FakePhone
from mobopt import runlog
from mobopt.android import cleanup
from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError

THUMB = "/sdcard/DCIM/.thumbnails/12.jpg"
GROUP = "thumbnail-cache"
FOLDERS = "empty-folders"
EMPTY = "/sdcard/Empty folder's name"


def phone(files=None):
    return FakePhone(
        files={THUMB: b"old"} if files is None else files,
        outputs={
            "getprop": "samsung",
            "find /sdcard/ -mindepth": f"{EMPTY}\0/sdcard/Old\0\nfolders exit 0\n",
        },
    )


def test_dry_run_and_recheck_same_size_replacement_new_and_refused_files():
    kept = THUMB.replace("12", "13")
    removed = THUMB.replace("12", "14")
    new = THUMB.replace("12", "15")
    device = phone({THUMB: b"old", kept: b"old", removed: b"old"})
    plan = cleanup.plan(device).data["plan_id"]
    preview = cleanup.technical(device, plan, GROUP)
    assert preview.data["paths"] == [THUMB, kept, removed]
    assert preview.data["status"] == "preview"
    assert not runlog.read_journal()
    assert not any("rm -f" in cmd or "rmdir" in cmd for cmd in device.commands)
    device.files[THUMB] = b"new"
    device.files[new] = b"new"
    device.undeletable.add(kept)
    review = preview.data["review"]
    result = cleanup.technical(device, plan, GROUP, True, review).data
    assert (result["removed"], result["remaining"], result["uncertain"]) == (1, 2, 0)
    assert device.files == {THUMB: b"new", kept: b"old", new: b"new"}
    assert result["removed_bytes"] == 3 and result["measured_change_bytes"] == 0
    with pytest.raises(OptimizerError, match="review"):
        cleanup.technical(device, plan, GROUP, True, review)
    (entry,) = runlog.read_journal()
    assert entry["outcome"] == "partial" and entry["measured_change_bytes"] == 0
    assert entry["recovery"] is False and entry["undo"] is None
    assert "removed 1 of 3" in entry["detail"]


def test_newly_populated_folder_stays_empty_folder_frees_no_file_bytes():
    device = phone()
    plan = cleanup.plan(device).data["plan_id"]
    review = cleanup.technical(device, plan, FOLDERS).data["review"]
    device.files[EMPTY + "/new"] = b"mine"
    device.outputs["df -k /data"] = "denied"
    result = cleanup.technical(device, plan, FOLDERS, True, review).data
    assert result["bytes"] == result["removed_bytes"] == 0
    assert result["removed"] == result["remaining"] == 1
    assert result["measured_change_bytes"] is None
    assert device.removed_folders == {"/sdcard/Old"}
    assert device.files == {THUMB: b"old", EMPTY + "/new": b"mine"}
    assert not any("rm -f" in cmd for cmd in device.commands)


def test_wrong_phone_other_group_and_edited_scope_have_no_approval():
    device = phone()
    plan = cleanup.plan(device).data["plan_id"]
    review = cleanup.technical(device, plan, GROUP).data["review"]
    device.serial = "FAKE456"
    with pytest.raises(OptimizerError):
        cleanup.technical(device, plan, GROUP, True, review)
    device.serial = "FAKE123"
    with pytest.raises(OptimizerError):
        cleanup.technical(device, plan, FOLDERS, True, review)
    review = cleanup.technical(device, plan, GROUP).data["review"]
    path = Path(cleanup.managed_plan_path(device.serial, plan))
    path.write_text(path.read_text().replace("12.jpg", "13.jpg"))
    device.files[THUMB.replace("12", "13")] = b"old"
    with pytest.raises(OptimizerError):
        cleanup.technical(device, plan, GROUP, True, review)
    assert len(device.files) == 2 and not runlog.read_journal()


@pytest.mark.parametrize(
    "protected",
    [
        "/sdcard/Android",
        "/sdcard/Android/data/Empty",
        "/sdcard/x/../y",
        "/sdcard/Android/media/Empty",
        "/data/Empty",
        "/sdcard/x\n/sdcard/Empty",
    ],
)
def test_refuse_protected_folder_even_in_a_modified_plan(protected):
    device = phone()
    plan = cleanup.plan(device).data["plan_id"]
    path = Path(cleanup.managed_plan_path(device.serial, plan))
    content = json.loads(path.read_text())
    cleanup.find_group(content, FOLDERS)["items"][0]["path"] = protected
    path.write_text(json.dumps(content))
    with pytest.raises(OptimizerError, match="review"):
        cleanup.technical(device, plan, FOLDERS)
    assert not device.removed_folders


def test_uncertain_classification_and_missing_evidence_block_direct_cleanup():
    device = phone({THUMB: b"old", THUMB.replace("12", "original"): b"photo"})
    plan = cleanup.plan(device).data["plan_id"]
    with pytest.raises(OptimizerError, match="review"):
        cleanup.technical(device, plan, GROUP)
    device = phone()
    device._technical = lambda command: "unavailable"
    plan = cleanup.plan(device).data["plan_id"]
    with pytest.raises(OptimizerError, match="review"):
        cleanup.technical(device, plan, GROUP)
    assert not runlog.read_journal()


def test_interrupted_operation_never_counts_unconfirmed_removals():
    device = phone()
    plan = cleanup.plan(device).data["plan_id"]
    review = cleanup.technical(device, plan, GROUP).data["review"]

    def interrupt(command):
        raise AdbError("phone unavailable")

    device._technical = interrupt
    result = cleanup.technical(device, plan, GROUP, True, review).data
    assert result["uncertain"] == 1 and result["removed"] == 0
    assert runlog.read_journal()[0]["outcome"] == "partial"


def test_legacy_apply_preserves_changed_thumbnail():
    device = phone()
    plan = cleanup.plan(device).data["plan_id"]
    path = cleanup.managed_plan_path(device.serial, plan)
    device.files[THUMB] = b"new"
    result = cleanup.apply(device, path, [GROUP], False, True)
    assert result.tables[0].rows == [[GROUP, 0, 0, 1]]
    assert device.files[THUMB] == b"new"
