"""Commands that change the phone: dry run by default, exact, journaled."""

import json
import os
import time

import pytest

from fakes import MODIFIED, FakePhone, app_outputs, fixture
from mobopt import plans, runlog, transfer_plan, trash
from mobopt.android import apps, cleanup, offload, performance
from mobopt.errors import OptimizerError

SENT = "/sdcard/Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Images/Sent/a.jpg"
PHONE_FILES = {
    SENT: b"s" * 40,
    "/sdcard/Download/half.tmp": b"t" * 30,
    "/sdcard/Download/installer.apk": b"a" * 20,
    "/sdcard/DCIM/.thumbnails/1.jpg": b"h" * 10,
    "/sdcard/Android/data/com.example.game/files/level.tmp": b"g" * 99,
    "/sdcard/DCIM/Camera/keep.jpg": b"k" * 500,
}
EMPTY_FOLDERS = "/sdcard/Old\0/sdcard/Music/Empty\0\nfolders exit 0\n"


def cleanup_phone():
    return FakePhone(
        files=PHONE_FILES,
        outputs={"getprop": "samsung\n", "find /sdcard/ -mindepth": EMPTY_FOLDERS},
    )


def plan_path_of(report) -> str:
    note = next(note for note in report.notes if note.startswith("Plan file: "))
    return note.removeprefix("Plan file: ")


def groups_of(report) -> dict:
    return {row[0]: row for row in report.tables[0].rows}


def test_cleanup_plan_groups_junk_and_leaves_everything_in_place():
    phone = cleanup_phone()
    groups = groups_of(cleanup.plan(phone))
    assert set(groups) == {
        "temp-files",
        "thumbnail-cache",
        "app-installers",
        "whatsapp-sent",
        "empty-folders",
        "app-caches",
    }
    assert groups["temp-files"][2:5] == [1, 30, "no"]
    assert groups["whatsapp-sent"][2:5] == [1, 40, "yes"]
    assert groups["thumbnail-cache"][4] == "no"
    assert groups["app-caches"][3] == 1033076224
    assert phone.files == PHONE_FILES


def test_cleanup_never_lists_private_app_folders_or_user_photos():
    plan_file = plan_path_of(cleanup.plan(cleanup_phone()))
    listed = {
        item["path"]
        for group in json.loads(open(plan_file, encoding="utf-8").read())["groups"]
        for item in group["items"]
    }
    assert "/sdcard/Android/data/com.example.game/files/level.tmp" not in listed
    assert "/sdcard/DCIM/Camera/keep.jpg" not in listed


def test_cleanup_apply_without_confirm_changes_nothing():
    phone = cleanup_phone()
    plan_file = plan_path_of(cleanup.plan(phone))
    report = cleanup.apply(phone, plan_file, ["temp-files"], False, confirm=False)
    assert report.title == "Cleanup dry run"
    assert phone.files == PHONE_FILES
    assert runlog.read_journal() == []


def test_cleanup_apply_deletes_only_the_chosen_group_and_journals_it():
    phone = cleanup_phone()
    plan_file = plan_path_of(cleanup.plan(phone))
    report = cleanup.apply(
        phone, plan_file, ["temp-files", "empty-folders"], False, confirm=True
    )
    assert report.tables[0].rows == [
        ["temp-files", 1, 30, 0],
        ["empty-folders", 2, 0, 0],
    ]
    remaining = dict(PHONE_FILES)
    del remaining["/sdcard/Download/half.tmp"]
    assert phone.files == remaining
    assert [entry["action"] for entry in runlog.read_journal()] == [
        "temp-files",
        "empty-folders",
    ]
    assert all(entry["undo"] is None for entry in runlog.read_journal())


def test_cleanup_reports_files_the_phone_refused_to_delete():
    phone = cleanup_phone()
    phone.undeletable.add("/sdcard/Download/half.tmp")
    plan_file = plan_path_of(cleanup.plan(phone))
    report = cleanup.apply(phone, plan_file, ["temp-files"], False, confirm=True)
    assert report.tables[0].rows == [["temp-files", 0, 0, 1]]


def test_cleanup_media_groups_need_the_explicit_flag():
    phone = cleanup_phone()
    plan_file = plan_path_of(cleanup.plan(phone))
    with pytest.raises(OptimizerError, match="--allow-media"):
        cleanup.apply(phone, plan_file, ["whatsapp-sent"], False, confirm=True)
    assert SENT in phone.files
    cleanup.apply(phone, plan_file, ["whatsapp-sent"], True, confirm=True)
    assert SENT not in phone.files


def test_cleanup_app_caches_group_trims_and_reports_measured_space():
    phone = cleanup_phone()
    plan_file = plan_path_of(cleanup.plan(phone))
    phone.outputs["pm trim-caches"] = ""
    review = cleanup.apply(phone, plan_file, ["app-caches"], False, confirm=False)
    report = cleanup.apply(
        phone,
        plan_file,
        ["app-caches"],
        False,
        confirm=True,
        review=review.data["review"],
    )
    assert phone.sent("pm trim-caches") == ["pm trim-caches 999G"]
    assert report.data["measured_change_bytes"] == 0


def test_cleanup_show_lists_one_group_largest_first():
    phone = cleanup_phone()
    plan_file = plan_path_of(cleanup.plan(phone))
    report = cleanup.show(phone, plan_file, "whatsapp-sent", limit=10)
    assert report.tables[0].rows == [[SENT, 40]]
    with pytest.raises(OptimizerError, match="no group 'nope'"):
        cleanup.show(phone, plan_file, "nope", limit=10)


def test_a_plan_is_bound_to_its_device_and_kind(tmp_path):
    phone = cleanup_phone()
    plan_file = plan_path_of(cleanup.plan(phone))
    other = cleanup_phone()
    other.serial = "OTHER999"
    with pytest.raises(OptimizerError, match="made for device FAKE123"):
        cleanup.apply(other, plan_file, ["temp-files"], False, confirm=True)
    with pytest.raises(OptimizerError, match="not a offload plan"):
        plans.load_plan(plan_file, phone.serial, offload.PLAN_KIND)
    with pytest.raises(OptimizerError, match="cannot read plan"):
        plans.load_plan(str(tmp_path / "missing.json"), phone.serial, "cleanup")


def test_a_tampered_plan_cannot_reach_outside_shared_storage():
    phone = cleanup_phone()
    plan_file = plan_path_of(cleanup.plan(phone))
    tampered = json.loads(open(plan_file, encoding="utf-8").read())
    tampered["groups"][0]["items"] = [{"path": "/data/app/base.apk", "size": 1}]
    with open(plan_file, "w", encoding="utf-8") as stream:
        json.dump(tampered, stream)
    with pytest.raises(OptimizerError, match="outside shared storage"):
        cleanup.apply(
            phone, plan_file, [tampered["groups"][0]["id"]], False, confirm=True
        )
    assert phone.files == PHONE_FILES


def test_performance_actions_are_dry_runs_without_confirm():
    phone = FakePhone()
    for action in (
        performance.TRIM_CACHES,
        performance.KILL_BACKGROUND,
        performance.COMPILE,
    ):
        report = performance.apply(phone, action, "0.5", confirm=False)
        assert "Nothing was changed" in report.notes[-1]
    assert phone.commands == ["dumpsys diskstats"]
    with pytest.raises(OptimizerError, match="animation scale"):
        performance.apply(phone, performance.ANIMATIONS, "7", confirm=False)


def apps_phone(**outputs):
    return FakePhone(
        outputs={
            "pm list packages -3 -i": (
                "package:com.example.chat  installer=com.android.vending\n"
                "package:com.example.news  installer=com.android.vending\n"
                "package:com.example.old  installer=null\n"
            ),
            "pm list packages -s -i": (
                "package:de.axelspringer.yana.zeropage  installer=null\n"
                "package:com.sec.android.easyMover  installer=null\n"
                "package:com.samsung.android.honeyboard  installer=null\n"
                "package:com.android.systemui  installer=null\n"
                "package:com.custom.keyboard  installer=null\n"
            ),
            "dumpsys usagestats": fixture("usagestats.txt"),
            "am get-current-user": "0",
            "dumpsys package packages": "",
            "date": "2026-11-29 10:00:00\n",
            "getprop": "samsung\n",
            "settings get secure": "com.custom.keyboard/.InputService\n",
            "cmd package resolve-activity": (
                "priority=0 preferredOrder=0 match=0x108000 isDefault=true\n"
                "com.custom.home/.Launcher\n"
            ),
            "pm uninstall": "Success\n",
            "pm clear": "Success\n",
            **outputs,
        }
    )


def test_last_used_takes_the_newest_record_and_drops_never_opened_apps():
    assert apps.parse_last_used(fixture("usagestats.txt")) == {
        "com.example.chat": "2026-11-28 15:06:12",
        "com.example.old": "2026-06-01 22:20:11",
    }


def test_apps_list_filters_by_idle_days_and_suggests_known_bloatware():
    report = apps.list_apps(apps_phone(), unused_days=60)
    installed, preinstalled, heaviest = (table.rows for table in report.tables)
    assert [row[0] for row in installed] == ["com.example.old"]
    assert installed[0][4:6] == ["2026-06-01 22:20:11", 180]
    assert [row[0] for row in preinstalled if row[4] == "yes"] == [
        "de.axelspringer.yana.zeropage"
    ]
    assert [row[0] for row in preinstalled if row[4] == "protected"] == [
        "com.samsung.android.honeyboard",
        "com.android.systemui",
        "com.custom.keyboard",
    ]
    assert [row[0] for row in heaviest][:2] == [
        "de.axelspringer.yana.zeropage",
        "com.sec.android.easyMover",
    ]


def test_preinstalled_app_is_removed_from_the_profile_with_an_undo():
    phone = apps_phone()
    package = "de.axelspringer.yana.zeropage"
    phone.outputs.update(app_outputs(package))
    apps.uninstall(phone, package, confirm=False)
    assert phone.sent("pm uninstall") == []
    apps.uninstall(phone, package, confirm=True)
    assert phone.sent("pm uninstall") == [
        "pm uninstall --user 0 --versionCode 41 de.axelspringer.yana.zeropage"
    ]
    [entry] = runlog.read_journal()
    assert entry["undo"] == (
        f"adb -s {phone.serial} shell cmd package install-existing --user 0 {package}"
    )


def test_installed_app_is_fully_uninstalled_and_cannot_be_undone():
    phone = apps_phone()
    phone.outputs.update(app_outputs("com.example.old"))
    apps.uninstall(phone, "com.example.old", confirm=False)
    apps.uninstall(phone, "com.example.old", confirm=True)
    assert phone.sent("pm uninstall") == [
        "pm uninstall --user 0 --versionCode 41 com.example.old"
    ]
    assert runlog.read_journal()[0]["undo"] is None


@pytest.mark.parametrize(
    ("package", "reason"),
    [
        ("com.android.systemui", "the phone needs it"),
        ("com.custom.keyboard", "keyboard in use"),
        ("com.samsung.android.honeyboard", "the phone needs it"),
    ],
)
def test_protected_packages_are_refused(package, reason):
    phone = apps_phone()
    with pytest.raises(OptimizerError, match=reason):
        apps.uninstall(phone, package, confirm=True)
    with pytest.raises(OptimizerError, match=reason):
        apps.clear_data(phone, package, confirm=True)
    assert phone.sent("pm uninstall") == phone.sent("pm clear") == []


def test_unknown_or_malformed_packages_are_refused_before_any_command():
    phone = apps_phone()
    with pytest.raises(OptimizerError, match="not installed"):
        apps.uninstall(phone, "com.not.installed", confirm=True)
    with pytest.raises(OptimizerError, match="not a package name"):
        apps.clear_data(phone, "x; rm -rf /sdcard", confirm=True)
    assert phone.sent("pm uninstall") == phone.sent("pm clear") == []


def test_refused_reset_keeps_a_journal_entry_without_an_undo():
    phone = apps_phone(**{"pm clear": "Failed\n"})
    package = "com.sec.android.easyMover"
    phone.outputs.update(app_outputs(package))
    apps.clear_data(phone, package, confirm=False)
    report = apps.clear_data(phone, package, confirm=True)
    assert report.data["outcome"] == "refused"
    [entry] = runlog.read_journal()
    assert entry["outcome"] == "refused" and entry["undo"] is None


VIDEO = "/sdcard/DCIM/Camera/20201006_175008.mp4"
PHOTO = "/sdcard/DCIM/Camera/IMG_20190315_101010.jpg"
UNDATED = "/sdcard/Pictures/scan.png"
RECENT = "/sdcard/DCIM/Camera/20260101_000000.mp4"
MEDIA = {VIDEO: b"video-bytes", PHOTO: b"photo", UNDATED: b"scan", RECENT: b"new"}


def offload_plan(phone, destination, **options):
    settings = {"kind": "all", "before_year": None, "min_size_mb": 0}
    settings.update(options)
    report = offload.plan(
        phone, str(destination), roots=offload.DEFAULT_ROOTS, **settings
    )
    return plan_path_of(report), report


def outcomes(optimizer_home) -> dict:
    [report] = optimizer_home.glob(f"*/*/{offload.REPORT_NAME}")
    rows = (line.split("\t") for line in report.read_text().splitlines())
    return {row[2]: row[0] for row in rows}


def test_date_comes_from_the_name_then_from_the_modification_time():
    assert offload.dated("/sdcard/DCIM/20201006_175008.mp4", 0) == (
        "2020",
        "10",
        "name",
    )
    assert offload.dated("/sdcard/x/2020-10-06 17.51.18.mp4", 0)[:2] == ("2020", "10")
    assert offload.dated("/sdcard/x/IMG_20190315_101010.jpg", 0)[:2] == ("2019", "03")
    stamp = int(time.mktime((2021, 7, 4, 12, 0, 0, 0, 0, -1)))
    assert offload.dated("/sdcard/x/1601234567890.jpg", stamp) == (
        "2021",
        "07",
        "modified",
    )


def test_offload_plan_filters_by_kind_and_year_and_changes_nothing(tmp_path):
    phone = FakePhone(files=MEDIA)
    plan_file, report = offload_plan(phone, tmp_path, kind="video", before_year=2026)
    planned = json.loads(open(plan_file, encoding="utf-8").read())
    assert [item["path"] for item in planned["items"]] == [VIDEO]
    assert report.tables[0].rows == [["2020", 1, len(MEDIA[VIDEO])]]
    assert phone.files == MEDIA


def test_offload_needs_an_existing_destination(tmp_path):
    with pytest.raises(OptimizerError, match="does not exist"):
        offload_plan(FakePhone(files=MEDIA), tmp_path / "nowhere")


def test_offload_dry_run_copies_and_deletes_nothing(tmp_path):
    archive = tmp_path / "archive"
    archive.mkdir()
    phone = FakePhone(files=MEDIA)
    plan_file, _ = offload_plan(phone, archive)
    report = offload.run(phone, plan_file, keep_on_phone=False, confirm=False)
    assert "Nothing was changed" in report.notes[-1]
    assert phone.files == MEDIA
    assert list(archive.iterdir()) == []


def test_offload_copies_into_year_month_verifies_then_deletes(tmp_path, optimizer_home):
    phone = FakePhone(files=MEDIA)
    plan_file, _ = offload_plan(phone, tmp_path, before_year=2026)
    offload.run(phone, plan_file, keep_on_phone=False, confirm=True)
    copied = tmp_path / "2020" / "10" / "20201006_175008.mp4"
    assert copied.read_bytes() == MEDIA[VIDEO]
    assert int(os.stat(copied).st_mtime) == MODIFIED
    assert (tmp_path / "2019" / "03" / "IMG_20190315_101010.jpg").is_file()
    assert (tmp_path / "2023" / "11" / "scan.png").is_file()
    assert phone.files == {RECENT: MEDIA[RECENT]}
    assert set(outcomes(optimizer_home).values()) == {offload.COPIED}
    assert not list(tmp_path.rglob("*.part"))


def test_offload_accepts_an_identical_copy_under_another_name(tmp_path, optimizer_home):
    transfer_plan.duplicate_search(True, confirm=True)
    renamed = tmp_path / "old-backup" / "2020-10-06 17.50.08.mp4"
    renamed.parent.mkdir()
    renamed.write_bytes(MEDIA[VIDEO])
    phone = FakePhone(files={VIDEO: MEDIA[VIDEO]})
    plan_file, report = offload_plan(phone, tmp_path)
    assert report.tables[0].rows == [["2020", 1, len(MEDIA[VIDEO]), 1]]
    offload.run(phone, plan_file, keep_on_phone=False, confirm=True)
    assert outcomes(optimizer_home) == {VIDEO: offload.ALREADY_ARCHIVED}
    assert phone.files == {}
    assert not (tmp_path / "2020").exists()


def test_offload_keeps_the_phone_file_when_the_copy_cannot_be_trusted(
    tmp_path, optimizer_home
):
    taken = tmp_path / "2019" / "03" / "IMG_20190315_101010.jpg"
    taken.parent.mkdir(parents=True)
    taken.write_bytes(b"other")
    phone = FakePhone(files={VIDEO: MEDIA[VIDEO], PHOTO: MEDIA[PHOTO]})
    phone.corrupt_on_pull.add(VIDEO)
    plan_file, _ = offload_plan(phone, tmp_path)
    offload.run(phone, plan_file, keep_on_phone=False, confirm=True)
    assert outcomes(optimizer_home) == {
        VIDEO: offload.KEPT_COPY_DIFFERS,
        PHOTO: offload.KEPT_NAME_TAKEN,
    }
    assert set(phone.files) == {VIDEO, PHOTO}
    assert taken.read_bytes() == b"other"
    assert list((tmp_path / "2020" / "10").iterdir()) == []


def test_offload_can_copy_without_deleting_and_flags_refused_deletes(
    tmp_path, optimizer_home
):
    phone = FakePhone(files={VIDEO: MEDIA[VIDEO]})
    plan_file, _ = offload_plan(phone, tmp_path)
    offload.run(phone, plan_file, keep_on_phone=True, confirm=True)
    assert VIDEO in phone.files and phone.sent("rm") == []
    phone.undeletable.add(VIDEO)
    runlog.run_directory.cache_clear()
    time.sleep(1)
    offload.run(phone, plan_file, keep_on_phone=False, confirm=True)
    reports = sorted(optimizer_home.glob(f"*/*/{offload.REPORT_NAME}"))
    assert (
        reports[-1]
        .read_text()
        .startswith(offload.ALREADY_ARCHIVED + offload.DELETE_FAILED_SUFFIX)
    )


def test_offload_skips_files_that_left_the_phone_after_the_plan(
    tmp_path, optimizer_home
):
    phone = FakePhone(files={VIDEO: MEDIA[VIDEO]})
    plan_file, _ = offload_plan(phone, tmp_path)
    phone.files.clear()
    offload.run(phone, plan_file, keep_on_phone=False, confirm=True)
    assert outcomes(optimizer_home) == {VIDEO: offload.MISSING_ON_PHONE}


def test_offload_requires_archive_independent_of_managed_trash(tmp_path):
    phone = FakePhone(files={PHOTO: MEDIA[PHOTO]})
    transfer_plan.duplicate_search(True, confirm=True)
    managed = tmp_path / trash.FOLDER / "one"
    managed.mkdir(parents=True)
    expiring = managed / "temporary.jpg"
    expiring.write_bytes(MEDIA[PHOTO])
    with pytest.raises(OptimizerError, match="outside managed trash"):
        offload_plan(phone, managed)
    (tmp_path / "alias.jpg").symlink_to(expiring)
    plan, _ = offload_plan(phone, tmp_path)
    offload.run(phone, plan, keep_on_phone=False, confirm=True)
    assert (tmp_path / "2019/03/IMG_20190315_101010.jpg").read_bytes() == MEDIA[PHOTO]
    assert expiring.read_bytes() == MEDIA[PHOTO]
    assert PHOTO not in phone.files


def test_offload_refuses_archive_folder_redirected_to_trash(tmp_path):
    phone = FakePhone(files={PHOTO: MEDIA[PHOTO]})
    managed = tmp_path / trash.FOLDER
    managed.mkdir()
    (tmp_path / "2019").symlink_to(managed, target_is_directory=True)
    plan, _ = offload_plan(phone, tmp_path)
    offload.run(phone, plan, keep_on_phone=False, confirm=True)
    assert phone.files[PHOTO] == MEDIA[PHOTO]
    assert not list(managed.iterdir())
