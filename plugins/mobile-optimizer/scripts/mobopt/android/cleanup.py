"""Cleanup: plan what can be deleted, show a group, apply the chosen groups."""

from __future__ import annotations

from fnmatch import fnmatchcase

from mobopt import plans, rules, runlog
from mobopt.android.disk import read_diskstats, trim_app_caches
from mobopt.android.files import (
    MEDIA_CATEGORIES,
    REMOVE_EMPTY_FOLDER,
    REMOVE_FILE,
    SHARED_STORAGE,
    PhoneFile,
    category_of,
    list_files,
    remove_paths,
)
from mobopt.android.system import read_properties
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, NUMBER, Column, Report, Table

PLAN_KIND = "cleanup"
DELETE_FILES = "delete-files"
REMOVE_FOLDERS = "remove-folders"
TRIM_CACHES = "trim-caches"
# Private app folders: deleting inside them breaks apps and frees nothing safely.
APP_PRIVATE_FOLDERS = ("/sdcard/Android/data/", "/sdcard/Android/obb/")
EMPTY_FOLDERS_COMMAND = (
    f"find {SHARED_STORAGE} -mindepth 1 -type d -empty -not -path '/sdcard/Android/*'"
)
GROUP_COLUMNS = [
    Column("Group"),
    Column("What"),
    Column("Items", NUMBER),
    Column("Size", BYTES),
    Column("Holds media"),
    Column("Note"),
]


def matches(rule: dict, path: str) -> bool:
    return any(fnmatchcase(path, pattern) for pattern in rule["patterns"])


def holds_user_media(rule: dict, files: list[PhoneFile]) -> bool:
    """True when deleting the group could lose the user's own media.

    A rule sets "regenerated" for files the phone rebuilds by itself, such as
    thumbnails, which look like images but are not the user's photos.
    """
    if rule.get("regenerated"):
        return False
    return any(category_of(file.path) in MEDIA_CATEGORIES for file in files)


def file_groups(file_rules: list[dict], files: list[PhoneFile]) -> list[dict]:
    """Assign every file to the first rule that matches it."""
    members = {rule["id"]: [] for rule in file_rules}
    for file in files:
        if file.path.startswith(APP_PRIVATE_FOLDERS):
            continue
        rule = next((rule for rule in file_rules if matches(rule, file.path)), None)
        if rule:
            members[rule["id"]].append(file)
    return [
        {
            "id": rule["id"],
            "title": rule["title"],
            "note": rule["note"],
            "action": DELETE_FILES,
            "contains_media": holds_user_media(rule, members[rule["id"]]),
            "bytes": sum(file.size for file in members[rule["id"]]),
            "items": [
                {"path": file.path, "size": file.size} for file in members[rule["id"]]
            ],
        }
        for rule in file_rules
    ]


def empty_folders_group(device) -> dict:
    output = device.shell(EMPTY_FOLDERS_COMMAND, tolerate_failure=True)
    return {
        "id": "empty-folders",
        "title": "Empty folders",
        "note": "Folders with nothing inside. Frees no space; tidies the file manager.",
        "action": REMOVE_FOLDERS,
        "contains_media": False,
        "bytes": 0,
        "items": [{"path": path, "size": 0} for path in output.splitlines() if path],
    }


def app_caches_group(device) -> dict:
    cache_bytes = read_diskstats(device).categories.get("App Cache", 0)
    return {
        "id": "app-caches",
        "title": "App caches",
        "note": "Apps rebuild their cache when needed; the first start after is slower.",
        "action": TRIM_CACHES,
        "contains_media": False,
        "bytes": cache_bytes,
        "items": [],
    }


def is_empty(group: dict) -> bool:
    return not group["items"] and group["bytes"] == 0


def group_row(group: dict) -> list:
    return [
        group["id"],
        group["title"],
        len(group["items"]) or None,
        group["bytes"],
        "yes" if group["contains_media"] else "no",
        group["note"],
    ]


def plan(device) -> Report:
    manufacturer = read_properties(device, ["ro.product.manufacturer"])
    file_rules = rules.cleanup_rules(manufacturer["ro.product.manufacturer"])
    groups = [
        *file_groups(file_rules, list_files(device)),
        empty_folders_group(device),
        app_caches_group(device),
    ]
    groups = [group for group in groups if not is_empty(group)]
    path = plans.save_plan(device.serial, PLAN_KIND, {"groups": groups})
    report = Report("Cleanup plan")
    report.tables.append(
        Table("What can be deleted", GROUP_COLUMNS, [group_row(g) for g in groups])
    )
    report.notes += [
        f"Plan file: {path}",
        "Nothing was changed. Deleted files cannot be recovered.",
        "Groups that hold media need the user's explicit request (--allow-media).",
    ]
    return report


def find_group(cleanup_plan: dict, group_id: str) -> dict:
    for group in cleanup_plan["groups"]:
        if group["id"] == group_id:
            return group
    known = ", ".join(group["id"] for group in cleanup_plan["groups"])
    raise OptimizerError(f"no group '{group_id}' in the plan; groups: {known}")


def show(device, plan_path: str, group_id: str, limit: int) -> Report:
    group = find_group(plans.load_plan(plan_path, device.serial, PLAN_KIND), group_id)
    items = sorted(group["items"], key=lambda item: item["size"], reverse=True)
    report = Report(f"Cleanup group: {group['title']}")
    report.tables.append(
        Table(
            f"{min(limit, len(items))} of {len(items)} items, largest first",
            [Column("Path"), Column("Size", BYTES)],
            [[item["path"], item["size"]] for item in items[:limit]],
        )
    )
    report.notes.append(group["note"])
    return report


def apply_group(device, group: dict) -> list:
    """Carry out one group; return its result row."""
    if group["action"] == TRIM_CACHES:
        freed = trim_app_caches(device)
        runlog.record(
            device.serial,
            group["id"],
            "dropped every app cache",
            None,
            outcome="complete",
        )
        return [group["id"], None, freed, 0]
    remove_command = (
        REMOVE_FILE if group["action"] == DELETE_FILES else REMOVE_EMPTY_FOLDER
    )
    paths = [item["path"] for item in group["items"]]
    survivors = set(remove_paths(device, paths, remove_command))
    freed = sum(
        item["size"] for item in group["items"] if item["path"] not in survivors
    )
    removed = len(paths) - len(survivors)
    runlog.record(
        device.serial,
        group["id"],
        f"removed {removed} of {len(paths)} items, {freed} bytes",
        None,
        outcome="complete" if not survivors else "partial" if removed else "failed",
        selected_bytes=sum(item["size"] for item in group["items"]),
        recovery=False,
    )
    return [group["id"], removed, freed, len(survivors)]


def apply(
    device, plan_path: str, group_ids: list[str], allow_media: bool, confirm: bool
) -> Report:
    cleanup_plan = plans.load_plan(plan_path, device.serial, PLAN_KIND)
    groups = [find_group(cleanup_plan, group_id) for group_id in group_ids]
    blocked = [g["id"] for g in groups if g["contains_media"] and not allow_media]
    if blocked:
        raise OptimizerError(
            f"groups {blocked} hold photos, videos or audio; "
            "pass --allow-media only after the user asked to delete them"
        )
    if not confirm:
        report = Report("Cleanup dry run")
        report.tables.append(
            Table("Would be deleted", GROUP_COLUMNS, [group_row(g) for g in groups])
        )
        report.notes.append(
            "Nothing was changed. Run the same command with --confirm to apply."
        )
        return report
    report = Report("Cleanup applied")
    report.tables.append(
        Table(
            "Result",
            [
                Column("Group"),
                Column("Removed", NUMBER),
                Column("Freed", BYTES),
                Column("Still there", NUMBER),
            ],
            [apply_group(device, group) for group in groups],
        )
    )
    report.notes.append("Deleted files cannot be recovered.")
    return report
