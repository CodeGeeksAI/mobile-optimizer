"""Cleanup: plan what can be deleted, show a group, apply the chosen groups."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from fnmatch import fnmatchcase

from mobopt import plans, rules, runlog, selection
from mobopt.android.adb import AdbError
from mobopt.android.browser import file_id, public_path
from mobopt.android.disk import read_android_categories
from mobopt.android.files import (
    MEDIA_CATEGORIES,
    REMOVE_EMPTY_FOLDER,
    REMOVE_FILE,
    SHARED_STORAGE,
    PhoneFile,
    category_of,
    remove_paths,
    scan_files,
    technical_batches,
    technical_snapshot,
)
from mobopt.android.optimization import TRIM_CACHES, trim_caches
from mobopt.android.system import read_properties
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, NUMBER, Column, Report, Table
from mobopt.transfer import phone_space

PLAN_KIND = "cleanup"
DELETE_FILES = "delete-files"
REMOVE_FOLDERS = "remove-folders"
# Private app folders: deleting inside them breaks apps and frees nothing safely.
PRIVATE_FOLDER = re.compile(r"/android/(data|obb|sandbox)(/|$)", re.IGNORECASE)
THUMBNAIL = re.compile(
    r"/sdcard/(DCIM|Pictures|Movies)/\.thumbnails/([0-9]+\.jpg|\.thumbdata[0-9]+--?[0-9]+)"
)
EMPTY_FOLDERS_COMMAND = (
    f"find {SHARED_STORAGE} -mindepth 1 -ipath '/sdcard/Android' -prune -o "
    r"""-type d -empty -print0 2>/dev/null; printf '\nfolders exit %s\n' "$?" """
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


def cleanup_path(path: str) -> bool:
    return (
        path.startswith(SHARED_STORAGE)
        and not PRIVATE_FOLDER.search(path)
        and all(part not in {"", ".", ".."} for part in path.split("/")[2:])
    )


def generated_thumbnail(path: str) -> bool:
    # A user can put an original in a folder named .thumbnails.
    return THUMBNAIL.fullmatch(path) is not None


def file_group(rule: dict, files: list[PhoneFile], coverage: str) -> dict:
    generated = (
        rule["id"] == "thumbnail-cache"
        and rule.get("regenerated") is True
        and all(generated_thumbnail(file.path) for file in files)
    )
    media = not generated and any(
        category_of(file.path) in MEDIA_CATEGORIES for file in files
    )
    handling = "review"
    note = rule["note"]
    if generated:
        handling = "regenerable"
    elif media or rule["id"] == "whatsapp-sent":
        handling = "personal"
    if rule["id"] == "thumbnail-cache" and not generated:
        note = "Some entries do not match generated preview names. Inspect every file."
    return {
        "id": rule["id"],
        "title": rule["title"],
        "note": note,
        "action": DELETE_FILES,
        "handling": handling,
        "coverage": coverage,
        "contains_media": media,
        "bytes": sum(file.size for file in files),
        "items": [
            {"path": file.path, "size": file.size, "modified": file.modified}
            for file in files
        ],
    }


def file_groups(
    file_rules: list[dict], files: list[PhoneFile], coverage: str = "complete"
) -> list[dict]:
    """Assign every file to the first rule that matches it."""
    members = {rule["id"]: [] for rule in file_rules}
    for file in files:
        if not cleanup_path(file.path):
            continue
        rule = next((rule for rule in file_rules if matches(rule, file.path)), None)
        if rule:
            members[rule["id"]].append(file)
    return [
        file_group(rule, members[rule["id"]], coverage)
        for rule in file_rules
        if members[rule["id"]]
    ]


def tidy_folder(path: str) -> bool:
    return (
        cleanup_path(path)
        and path.split("/")[2].casefold() != "android"
        and path.isprintable()
        and "\ufffd" not in path
    )


def empty_folders_group(device) -> dict:
    output = device.shell(EMPTY_FOLDERS_COMMAND, tolerate_failure=True)
    listing, _, status = output.rstrip("\n").rpartition("\n")
    complete = status == "folders exit 0"
    items = []
    for path in listing.split("\0"):
        if not path:
            continue
        if not tidy_folder(path):
            complete = False
            continue
        items.append({"path": path, "size": 0})
    return {
        "id": "empty-folders",
        "title": "Empty folders",
        "note": "Folders with nothing inside. Frees no space; tidies the file manager.",
        "action": REMOVE_FOLDERS,
        "handling": "folders",
        "coverage": "complete" if complete else "partial" if items else "unavailable",
        "contains_media": False,
        "bytes": 0,
        "items": items,
    }


def app_caches_group(categories: dict[str, int]) -> dict:
    cache_bytes = categories.get("App Cache")
    return {
        "id": "app-caches",
        "title": "App caches",
        "note": "Apps rebuild their cache when needed; the first start after is slower.",
        "action": TRIM_CACHES,
        "handling": "regenerable",
        "coverage": "estimated" if cache_bytes is not None else "unavailable",
        "contains_media": False,
        "bytes": cache_bytes,
        "items": [],
    }


def summary(group: dict) -> dict:
    result = {key: value for key, value in group.items() if key != "items"}
    result["count"] = (
        None
        if group["action"] == TRIM_CACHES or group.get("coverage") == "unavailable"
        else len(group["items"])
    )
    return result


def group_row(group: dict) -> list:
    return [
        group["id"],
        group["title"],
        len(group["items"]) or None,
        group["bytes"],
        "yes" if group["contains_media"] else "no",
        group["note"],
    ]


def managed_plan_path(serial: str, plan_id: str) -> str:
    """Resolve a desktop reference only inside this phone and customer session."""
    match = re.fullmatch(r"([0-9]{8}-[0-9]{6})-([a-f0-9]{32})", plan_id)
    if not match:
        raise OptimizerError("choose a current cleanup plan")
    root = runlog.home().resolve() / runlog.device_folder(serial)
    path = root / match[1] / f"cleanup-plan-{match[2]}.json"
    if path.resolve() != path.absolute():
        raise OptimizerError("choose a managed cleanup plan")
    return str(path)


def plan(
    device,
    *,
    scan: tuple[list[PhoneFile], str] | None = None,
    categories: dict[str, int] | None = None,
) -> Report:
    manufacturer = read_properties(device, ["ro.product.manufacturer"])
    file_rules = rules.cleanup_rules(manufacturer["ro.product.manufacturer"])
    files, coverage = scan if scan is not None else scan_files(device, SHARED_STORAGE)
    if categories is None:
        categories = read_android_categories(device)
    folders = empty_folders_group(device)
    caches = app_caches_group(categories)
    groups = [*file_groups(file_rules, files, coverage), folders, caches]
    for group in groups:
        if group["handling"] == "folders" or (
            group["id"] == "thumbnail-cache" and group["handling"] == "regenerable"
        ):
            technical_snapshot(device, group["items"], folder=group is folders)
    measured_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    content = {"groups": groups, "coverage": coverage, "measured_at": measured_at}
    path = plans.save_plan(device.serial, PLAN_KIND, content, unique=True)
    plan_id = f"{path.parent.name}-{path.stem.removeprefix('cleanup-plan-')}"
    report = Report(
        "Cleanup plan",
        data={
            "serial": device.serial,
            "plan_id": plan_id,
            "coverage": coverage,
            "measured_at": measured_at,
            "groups": [summary(group) for group in groups],
        },
    )
    rows = [group_row(group) for group in groups if group["items"] or group["bytes"]]
    report.tables.append(Table("What can be deleted", GROUP_COLUMNS, rows))
    report.notes += [
        f"Plan file: {path}",
        f"Plan ID: {plan_id}",
        "Nothing was changed. Review individual files for archiving or local trash.",
        "Permanent group removal with cleanup apply creates no recovery copy.",
        "Groups that hold media need the user's explicit request (--allow-media).",
        f"Shared storage: {coverage}. Empty folders: {folders['coverage']}.",
        "App caches are a cached Android estimate without a file list."
        if caches["bytes"] is not None
        else "Android did not provide an app cache estimate.",
    ]
    return report


def find_group(cleanup_plan: dict, group_id: str) -> dict:
    for group in cleanup_plan["groups"]:
        if group["id"] == group_id:
            return group
    known = ", ".join(group["id"] for group in cleanup_plan["groups"])
    raise OptimizerError(f"no group '{group_id}' in the plan; groups: {known}")


def review_item(serial: str, item: dict) -> dict:
    """Expose the same phone/session identity used by Files, never technical proof."""
    path = item["path"]
    row = dict(path=path, size=item["size"], modified=item.get("modified"))
    if (
        public_path(path)
        and path.isprintable()
        and "\ufffd" not in path
        and selection.measured(row["size"])
        and selection.measured(row["modified"])
    ):
        row.update(id=file_id(serial, path), category=category_of(path))
    return row


def show(device, plan_path: str, group_id: str, limit: int) -> Report:
    if limit < 1:
        raise OptimizerError("choose a positive --limit")
    group = find_group(plans.load_plan(plan_path, device.serial, PLAN_KIND), group_id)
    items = sorted(group["items"], key=lambda item: item["size"], reverse=True)
    selectable = group.get("handling") in {"review", "personal"}
    visible = [
        review_item(device.serial, item)
        if selectable
        else {key: value for key, value in item.items() if key != "evidence"}
        for item in items[:limit]
    ]
    report = Report(
        f"Cleanup group: {group['title']}",
        data={"serial": device.serial, "group": summary(group), "items": visible},
    )
    report.tables.append(
        Table(
            f"{min(limit, len(items))} of {len(items)} items, largest first",
            [Column("Path"), Column("Size", BYTES)],
            [[item["path"], item["size"]] for item in items[:limit]],
        )
    )
    report.notes.append(group["note"])
    if selectable:
        report.notes.append(
            "Use the JSON items with IDs in files select, then review a transfer or "
            "delete plan. Local trash keeps a verified recovery copy."
        )
        if any("id" not in row for row in visible):
            report.notes.append(
                "Items without a file ID are for inspection only. Keep them on the phone."
            )
    if group["action"] == TRIM_CACHES:
        report.notes.append(
            "Android estimates the total across apps without listing individual files."
            if group["bytes"] is not None
            else "Android did not provide an app cache estimate or an item list."
        )
    return report


REVIEW_AGAIN = (
    "scan again and review one group of generated thumbnails or empty folders"
)


def validate_technical(group):
    folders = group["id"] == "empty-folders"
    items = group.get("items")
    selection.require(
        (folders or group["id"] == "thumbnail-cache")
        and group.get("action") == (REMOVE_FOLDERS if folders else DELETE_FILES)
        and group.get("handling") == ("folders" if folders else "regenerable")
        and group.get("contains_media") is False
        and isinstance(items, list)
        and items,
        REVIEW_AGAIN,
    )
    paths = set()
    for item in items:
        selection.require(isinstance(item, dict), REVIEW_AGAIN)
        path, evidence = item.get("path"), item.get("evidence")
        selection.require(
            isinstance(path, str)
            and path not in paths
            and (tidy_folder(path) if folders else generated_thumbnail(path))
            and isinstance(evidence, str)
            and re.fullmatch(
                r"[0-9]+(:[0-9]+){4}:" + ("" if folders else "[a-f0-9]{64}"), evidence
            )
            and selection.measured(item.get("size")),
            REVIEW_AGAIN,
        )
        paths.add(path)
        if folders:
            selection.require(item["size"] == 0, REVIEW_AGAIN)
        else:
            selection.require(
                selection.measured(item.get("modified"))
                and evidence.startswith(f"{item['size']}:{item['modified']}:"),
                REVIEW_AGAIN,
            )
    selection.require(
        sum(item["size"] for item in items) == group["bytes"], REVIEW_AGAIN
    )


def clear_technical(device, group):
    validate_technical(group)
    folders = group["id"] == "empty-folders"
    command = REMOVE_EMPTY_FOLDER if folders else REMOVE_FILE
    before = phone_space(device)
    removed = removed_bytes = uncertain = 0
    count = len(group["items"])
    for batch in technical_batches(group["items"]):
        paths = [item["path"] for item in batch]
        try:
            kept = remove_paths(device, paths, command, technical=batch)
        except AdbError:
            uncertain = len(batch)
            break
        removed += len(paths) - len(kept)
        removed_bytes += sum(item["size"] for item in batch if item["path"] not in kept)
    remaining = count - removed - uncertain
    after = phone_space(device)
    delta = after - before if before is not None and after is not None else None
    status = (
        "complete"
        if removed == count
        else "partial"
        if removed or uncertain
        else "failed"
    )
    runlog.record(
        device.serial,
        group["id"],
        f"removed {removed} of {count}, retained {remaining}, uncertain {uncertain}",
        None,
        outcome=status,
        selected_bytes=group["bytes"],
        measured_change_bytes=delta,
        recovery=False,
    )
    return dict(
        status=status,
        removed=removed,
        removed_bytes=removed_bytes,
        remaining=remaining,
        uncertain=uncertain,
        phone_free_before=before,
        phone_free_after=after,
        measured_change_bytes=delta,
    )


def technical(device, plan_id, group_id, confirm=False, review=None):
    path = managed_plan_path(device.serial, plan_id)
    group = find_group(plans.load_plan(path, device.serial, PLAN_KIND), group_id)
    validate_technical(group)
    token = plans.review_once(
        runlog.home() / runlog.device_folder(device.serial) / "cleanup-reviews",
        dict(serial=device.serial, plan_id=plan_id, group=group),
        confirm=confirm,
        review=review,
        message=REVIEW_AGAIN,
    )
    data = dict(
        serial=device.serial,
        plan_id=plan_id,
        group=group_id,
        review=token,
        count=len(group["items"]),
        bytes=group["bytes"],
        paths=[item["path"] for item in group["items"]],
    )
    report = Report("Cleanup result" if confirm else "Cleanup review", data=data)
    if not confirm:
        data["status"] = "preview"
        report.tables.append(Table("Selected group", GROUP_COLUMNS, [group_row(group)]))
        report.notes += [
            "The gallery rebuilds previews when needed."
            if group_id == "thumbnail-cache"
            else "Only folders that are still empty will be removed. No file space is reclaimed.",
            "No recovery copy. Nothing changed. After approval, repeat with "
            f"--review {token} --confirm.",
        ]
        return report
    result = clear_technical(device, group)
    data.update(result)
    report.tables.append(
        Table(
            "Result",
            [
                Column("Removed", NUMBER),
                Column("Remaining", NUMBER),
                Column("Uncertain", NUMBER),
                Column("Free before", BYTES),
                Column("Free after", BYTES),
            ],
            [
                [
                    result[k]
                    for k in (
                        "removed",
                        "remaining",
                        "uncertain",
                        "phone_free_before",
                        "phone_free_after",
                    )
                ]
            ],
        )
    )
    report.notes.append("No recovery copy. Scan again before any further cleanup.")
    return report


def apply_group(device, group: dict) -> list:
    """Carry out one group; return its result row."""
    if group["id"] == "empty-folders" or (
        group["id"] == "thumbnail-cache"
        and group.get("handling") not in {"review", "personal"}
    ):
        result = clear_technical(device, group)
        return [
            group["id"],
            result["removed"],
            result["removed_bytes"],
            result["remaining"] + result["uncertain"],
        ]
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
    device,
    plan_path: str,
    group_ids: list[str],
    allow_media: bool,
    confirm: bool,
    review=None,
) -> Report:
    cleanup_plan = plans.load_plan(plan_path, device.serial, PLAN_KIND)
    groups = [find_group(cleanup_plan, group_id) for group_id in group_ids]
    if any(g["action"] == TRIM_CACHES or g["id"] == "app-caches" for g in groups):
        if group_ids != ["app-caches"] or groups[0]["action"] != TRIM_CACHES:
            raise OptimizerError("review app caches separately from all other groups")
        return trim_caches(device, confirm, review)
    if review is not None:
        raise OptimizerError("choose the group shown in the review")
    if any(not g["items"] and not g["bytes"] for g in groups):
        raise OptimizerError("choose a measured, nonempty group from the cleanup table")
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
            "Nothing was changed. Permanent group removal creates no recovery copy. "
            "Use --confirm only after explicit approval."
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
