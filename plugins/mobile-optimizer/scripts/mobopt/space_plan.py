"""Read-only, phone-scoped choices. A measurement is never an approval."""

from __future__ import annotations

import json
import secrets
import sys
from datetime import datetime, timezone

from mobopt import plans, runlog, selection, space_step, transfer_plan
from mobopt.android import apps, cleanup, disk
from mobopt.android.browser import file_id
from mobopt.android.files import SHARED_STORAGE, scan_files
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table, human_size

INVALID = "open a space plan for the active phone and edit its exact choices"
PAGE = 50
ACTIONS = {
    "file": ("move", "trash", "copy"),
    "cleanup": ("trash", "move", "copy"),
    "cache": ("trim-caches",),
    "thumbnails": ("thumbnail-cache",),
    "app": ("uninstall",),
}


def arguments(commands):
    parser = commands.add_parser(
        "space", help="plan a space goal and review individual steps"
    )
    steps = parser.add_subparsers(dest="step", required=True)
    steps.add_parser("scan", help="measure candidates and open a goal from JSON stdin")
    steps.add_parser("edit", help="recalculate a local goal from JSON stdin")

    step = steps.add_parser(
        "step", help="review the next operation from the same JSON choices"
    )
    step.add_argument(
        "--dest", help="destination for this transfer or local trash review"
    )
    step.add_argument("--review", help="the single-use space step review")
    step.add_argument("--allow-media", action="store_true")
    step.add_argument("--confirm", action="store_true")


def catalog_path(serial, plan_id):
    selection.require(selection.valid_id(plan_id), INVALID)
    return runlog.home() / runlog.device_folder(serial) / "space" / plan_id


def load(serial, plan_id):
    path = catalog_path(serial, plan_id)
    try:
        data = json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        raise OptimizerError(INVALID) from exc
    selection.require(
        isinstance(data, dict)
        and data.get("serial") == serial
        and data.get("plan_id") == plan_id,
        INVALID,
    )
    return data


def file_candidates(serial, files, groups):
    # Assign cleanup handling to the same public identity as Files. Never add
    # a group total on top of individual installers, sent media or other files.
    membership = {
        item["path"]: group["id"]
        for group in groups
        if group["handling"] in {"personal", "review"}
        for item in group["items"]
    }
    # Generated thumbnails belong to one technical operation. Do not offer
    # their paths a second time as independent copies or removals.
    generated = {
        item["path"]
        for group in groups
        if group["handling"] == "regenerable"
        for item in group["items"]
    }
    seen = set()
    for file in files:
        if file.path in generated or not file.path.startswith(SHARED_STORAGE):
            continue
        row = cleanup.review_item(
            serial, dict(path=file.path, size=file.size, modified=file.modified)
        )
        if "id" not in row or row["id"] in seen or not file.size:
            continue
        seen.add(row["id"])
        group = membership.get(file.path)
        yield dict(
            id=row["id"],
            kind="cleanup" if group else "file",
            group=group,
            file=row,
            bytes=file.size,
        )


def technical_candidates(serial, groups):
    for group in groups:
        if group["id"] == "app-caches":
            yield dict(
                id="trim-caches", kind="cache", bytes=apps.estimate(group["bytes"])
            )
        if group["id"] == "thumbnail-cache" and group["handling"] == "regenerable":
            try:
                cleanup.validate_technical(group)
            except OptimizerError:
                continue
            yield dict(
                id="thumbnail-cache",
                kind="thumbnails",
                bytes=group["bytes"],
                members=[file_id(serial, item["path"]) for item in group["items"]],
            )


def app_candidates(inventory):
    for app in inventory:
        # Removing only access to a factory app cannot recover its installed size.
        package = app["package"]
        if app["status"] != "installed" or not apps.PACKAGE_NAME.fullmatch(package):
            continue
        yield dict(
            id=f"app:{package}",
            kind="app",
            package=package,
            name=app["name"],
            bytes=apps.estimate(app["total_bytes"]),
            cache_bytes=apps.estimate(app["cache_bytes"]),
        )


def measure(device, *, scan=None, cleanup_data=None, inventory=None):
    """Reuse the full internal scan and same-session results from phone analysis."""
    serial = device.serial
    if scan is None:
        scan = scan_files(device, SHARED_STORAGE)
    files, coverage = scan
    if cleanup_data is None or inventory is None:
        stats = disk.shared_disk(device)
    if cleanup_data is None:
        try:
            cleanup_data = cleanup.plan(
                device, scan=scan, categories=stats.categories
            ).data
        except OptimizerError:
            cleanup_data = {}
    groups = []
    cleanup_id = cleanup_data.get("plan_id")
    if cleanup_id:
        path = cleanup.managed_plan_path(serial, cleanup_id)
        groups = plans.load_plan(path, serial, cleanup.PLAN_KIND)["groups"]
    if inventory is None:
        try:
            inventory = apps.inventory(device, sizes=stats.packages)
        except OptimizerError:
            inventory = []
    candidates = [
        *file_candidates(serial, files, groups),
        *technical_candidates(serial, groups),
        *app_candidates(inventory),
    ]
    unique = {item["id"]: item for item in candidates}
    plan_id = secrets.token_hex(32)
    data = dict(
        serial=serial,
        plan_id=plan_id,
        cleanup_id=cleanup_id,
        measured_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        coverage=dict(
            files=coverage,
            cleanup=cleanup_data.get("coverage", "unavailable"),
            apps="complete" if inventory else "unavailable",
        ),
        candidates=sorted(
            unique.values(),
            key=lambda row: (row["bytes"] is None, -(row["bytes"] or 0), row["id"]),
        ),
    )
    try:
        transfer_plan.write_json(catalog_path(serial, plan_id), data)
    except OSError as exc:
        raise OptimizerError(
            "cannot save the local space plan. Check storage."
        ) from exc
    return plan_id


def blocked(item, excluded, exclude_photos):
    if item["id"] in excluded or excluded.intersection(item.get("members", [])):
        return True
    # Unclassified files and private app data could contain originals.
    if exclude_photos:
        return item["kind"] == "app" or item.get("file", {}).get("category") in {
            "Images",
            "Other",
        }
    return False


def estimate(item, action, trim):
    if action == "copy":
        return 0
    size = item["bytes"]
    if item["kind"] == "app" and trim:
        # Charge cache bytes to the single global operation only.
        cache = item["cache_bytes"]
        if size is None or cache is None or cache > size:
            return None
        return size - cache
    return size


def edit(serial, request):
    selection.require(isinstance(request, dict), INVALID)
    data = load(serial, request.get("plan_id"))
    target = request.get("target_bytes")
    excluded = request.get("excluded", [])
    photos = request.get("exclude_photos", False)
    choices = request.get("selected", [])
    source = request.get("source", "all")
    page = request.get("page", 0)
    selection.require(
        type(target) is int
        and 0 < target < 2**53
        and type(photos) is bool
        and isinstance(excluded, list)
        and all(selection.valid_id(key) for key in excluded)
        and isinstance(choices, list)
        and source in ("all", "file", "cleanup", "app")
        and type(page) is int
        and 0 <= page < 2**31,
        INVALID,
    )
    excluded = set(excluded)
    candidates = data.pop("candidates")
    by_id = {row["id"]: row for row in candidates}
    progress = space_step.read(catalog_path(serial, data["plan_id"]))
    finished = {
        row["id"] for row in progress["outcomes"] if row["removal"] == "removed"
    }
    used = {row["id"] for row in progress["outcomes"]}
    if progress.get("pending"):
        used.difference_update(progress["pending"]["ids"])
    selected = {}
    for choice in choices:
        selection.require(
            isinstance(choice, dict) and set(choice) == {"id", "action"}, INVALID
        )
        key, action = choice["id"], choice["action"]
        selection.require(isinstance(key, str) and key in by_id, INVALID)
        row = by_id[key]
        selection.require(action in ACTIONS[row["kind"]], INVALID)
        if key in used or blocked(row, excluded, photos):
            continue
        selection.require(
            selected.get(key, action) == action,
            "choose only one operation per item",
        )
        selected[key] = action

    trim = "trim-caches" in selected or "trim-caches" in used
    included = []
    visible = []
    available = []
    total = 0
    for row in candidates:
        key, kind = row["id"], row["kind"]
        if key in used:
            continue
        group = "cleanup" if kind in {"cache", "thumbnails"} else kind
        if key in selected:
            action = selected[key]
            amount = 0 if key in finished else estimate(row, action, trim)
            total += amount or 0
            included.append(
                dict(
                    **row, action=action, actions=ACTIONS[kind], estimated_bytes=amount
                )
            )
        elif source in {"all", group}:
            available.append(row)
    pages = (len(available) + PAGE - 1) // PAGE
    page = min(page, max(0, pages - 1))
    for row in available[page * PAGE : (page + 1) * PAGE]:
        actions = ACTIONS[row["kind"]]
        visible.append(
            dict(
                **row,
                actions=actions,
                blocked=blocked(row, excluded, photos),
                estimated_bytes=estimate(row, actions[0], trim),
            )
        )
    for row in included + visible:
        row.pop("members", None)
    selection.require(total < 2**53, INVALID)
    return dict(
        **data,
        target_bytes=target,
        **space_step.summary(progress, target, included),
        exclude_photos=photos,
        excluded=sorted(excluded),
        selected=included,
        candidates=visible,
        source=source,
        page=page,
        pages=pages,
        estimated_bytes=total,
        shortfall_bytes=max(0, target - total),
    )


def report(args, device=None):
    try:
        request = json.load(sys.stdin)
    except ValueError as exc:
        raise OptimizerError(INVALID) from exc
    selection.require(isinstance(request, dict), INVALID)
    if args.step == "step":
        return space_step.run(device, args, request)
    if device is not None:
        target = request.get("target_bytes")
        selection.require(
            type(target) is int
            and 0 < target < 2**53
            and not request.get("plan_id")
            and not request.get("selected"),
            INVALID,
        )
        request["plan_id"] = measure(device)
    serial = device.serial if device else args.serial
    selection.require(bool(serial), INVALID)
    if args.step == "edit":
        space_step.invalidate(catalog_path(serial, request.get("plan_id")))
    data = edit(serial, request)
    result = Report("Space goal", data=data)
    rows = []
    for row in data["selected"] + data["candidates"]:
        label = row.get("file", {}).get("path") or row.get("package") or row["id"]
        rows.append([label, row.get("action", "excluded"), row["estimated_bytes"]])
    result.tables.append(
        Table(
            "Included and available actions",
            [Column("Target"), Column("Choice"), Column("Estimate", BYTES)],
            rows,
        )
    )
    result.notes += [
        f"Plan ID: {data['plan_id']}",
        f"Estimated {human_size(data['estimated_bytes'])} toward {human_size(data['target_bytes'])}. "
        f"Remaining: {human_size(data['shortfall_bytes'])}.",
        "Coverage: " + ", ".join(f"{k} {v}" for k, v in data["coverage"].items()),
        "App and cache estimates are cached. Unknown sizes do not count.",
        "Nothing was changed. Each action needs its own review.",
    ]
    if data["outcomes"]:
        gap = data["observed_gap_bytes"]
        result.notes.append(
            f"Observed gap: {human_size(gap)}."
            if gap is not None
            else "Observed gap unavailable."
        )
    return result
