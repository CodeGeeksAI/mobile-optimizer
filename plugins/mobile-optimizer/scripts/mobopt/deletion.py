"""Review and explicitly approve an exact selection for deletion."""

from __future__ import annotations

import errno
import json
import secrets
import sys
from pathlib import Path

from mobopt import (
    runlog,
    selection,
    sessions,
    transfer_job,
    transfer_plan,
    transfer_progress,
    trash,
    trash_management,
)
from mobopt.android import files, transfer as android
from mobopt.android.adb import AdbError, select_device
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table, human_size
from mobopt.transfer import MODES, phone_space, plan_space


def arguments(commands):
    group = commands.add_parser("delete", help="delete only reviewed selected files")
    actions = group.add_subparsers(dest="step", required=True)
    plan = actions.add_parser("plan", help="review a files select data object on stdin")
    plan.add_argument("--dest", help="existing root for managed local trash")
    plan.add_argument(
        "--after-transfer", help="require this exact transfer to succeed first"
    )
    run = actions.add_parser("run", help="apply an exact deletion plan")
    run.add_argument("--plan", required=True)
    run.add_argument(
        "--allow-media",
        action="store_true",
        help="authorize the reviewed files including media",
    )
    run.add_argument("--confirm", action="store_true")
    for action in (plan, run):
        transfer_progress.argument(action)
        action.add_argument(
            "--permanent",
            action="store_true",
            help="irreversibly remove without creating a recoverable copy",
        )


def preview(device, request, folder, permanent=False, after_transfer=None):
    selection.require(
        isinstance(request, dict) and request.get("serial") == device.serial
    )
    files = selection.snapshot(device.serial, request, removal=True)["files"]
    selection.require(files, "select at least one file")
    if request.get("sequence") is not None or after_transfer is not None:
        selection.require(
            not permanent and after_transfer,
            "preview local trash with --after-transfer and the matching transfer plan ID",
        )
        previous = transfer_plan.load(device.serial, MODES, after_transfer)
        sources = selection.exact_files(device.serial, previous["items"])
        expected = transfer_plan.fingerprint(
            dict(mode=previous["mode"], transfer=list(sources.values()), trash=files)
        )
        selection.require(
            not any(file["id"] in sources for file in files)
            and previous.get("sequence") == request.get("sequence")
            and request.get("sequence") in (None, expected),
            "resolve overlapping files and review the matching transfer first",
        )
    if permanent:
        selection.require(
            folder is None,
            "a permanent deletion has no destination; review the requested mode",
        )
    destination = {} if permanent else trash.location(device.serial, folder)
    batch = secrets.token_hex(16)
    items = []
    transfer_progress.deletion_progress(0, len(files), "source")
    for file in files:
        item = {**file, **android.deletion_evidence(device, file)}
        if not permanent:
            item["target"] = f"{trash.FOLDER}/{batch}/{file['id']}.bin"
        items.append(item)
        transfer_progress.deletion_progress(len(items), len(files), "source")
    return transfer_plan.save(
        device.serial,
        "permanent" if permanent else "trash",
        destination,
        items,
        after_transfer=after_transfer,
    )


def require_transfer(plan):
    previous = transfer_plan.load(plan["serial"], MODES, plan["after_transfer"])
    with transfer_job.locked(previous) as job:
        selection.require(
            job.state.get("status") == "complete"
            and job.state["done"] == len(previous["items"]),
            "finish and verify the preceding transfer before reviewing deletion",
        )
        plan_space(previous, job.state["done"])
        selection.require(
            all(
                item["outcome"] in {"copied", "archived"}
                and (previous["mode"] == "copy" or item["removal"] == "removed")
                for item in job.completed()
            ),
            "the preceding transfer had incomplete results; review the files separately",
        )


def result(plan, status, rows, free, before=None, after=None):
    permanent = plan["mode"] == "permanent"
    folder = (
        None if permanent else str(Path(plan["destination"]["path"]) / trash.FOLDER)
    )
    totals = selection.totals(rows)
    completed = sum(i.get("removal") == "removed" for i in rows)
    data = dict(
        serial=plan["serial"],
        mode=plan["mode"],
        status=status,
        plan=plan["plan"],
        after_transfer=plan.get("after_transfer"),
        destination=folder,
        retention_days=None
        if permanent
        else trash_management.retention(
            plan["serial"], transfer_plan.fingerprint(plan["destination"])
        ),
        free_bytes=free,
        items=rows,
        removed=completed,
        outstanding=len(rows) - completed,
        phone_free_before=before,
        phone_free_after=after,
        measured_change_bytes=after - before
        if before is not None and after is not None
        else None,
        **totals,
    )
    report = Report("Delete selected files", data=data)
    report.notes.extend(
        [
            f"{plan['serial']} · {totals['count']} files · {human_size(totals['bytes'])}",
            f"Plan: {plan['plan']} ({status})",
        ]
    )
    if data["after_transfer"]:
        report.notes.append(f"Requires successful transfer: {data['after_transfer']}")
    if permanent:
        report.notes.append(
            "Permanent deletion is irreversible. No recovery copy will be created. Review and repeat --permanent."
        )
    elif free is None:
        report.notes.append("Trash unavailable. Reconnect the original disk.")
    else:
        report.notes.append(f"Available on the computer: {human_size(free)}.")
        if free < totals["bytes"]:
            report.notes.append(
                "Insufficient trash space. Choose another location and review again."
            )
    if not permanent:
        report.notes.append(
            f"Local trash: {folder}. Retention (days): {data['retention_days']}. Each original requires a verified recoverable copy."
        )
    if status in {"preview", "dry_run"}:
        report.notes.append(
            "Nothing deleted. After explicit approval use --allow-media and --confirm."
        )
    else:
        report.notes.append(
            f"Removed {completed}. Outstanding {len(rows) - completed}."
        )
        change = data["measured_change_bytes"]
        report.notes.append(
            f"Measured change: {change:+d} bytes"
            if change is not None
            else "Measured change unavailable."
        )
        if status == "partial":
            report.notes.append(
                "Check uncertain removals on the phone and in activity. "
                "Start a new review for retained or pending files only."
            )
    report.tables.append(
        Table(
            "Reviewed files",
            [
                Column("Original"),
                Column("Size", BYTES),
                Column("Outcome"),
                Column("Removal"),
                Column("Recovery ID"),
            ],
            [
                [
                    i["path"],
                    i["size"],
                    i["outcome"],
                    i.get("removal", "-"),
                    i.get("record", "-"),
                ]
                for i in rows
            ],
        )
    )
    return report


def journal(plan, row, change=None):
    detail = dict(
        plan=plan["plan"],
        path=row["path"],
        outcome=row["outcome"],
        removal=row["removal"],
        selected_bytes=row["size"],
        record=row.get("record"),
        recovery=bool(row.get("record")),
    )
    if change is not None:
        detail["measured_change_bytes"] = change
    action = "delete" if plan["mode"] == "permanent" else "trash"
    runlog.record(plan["serial"], action, json.dumps(detail), None)


def process(device, plan, item):
    row = {**item, "removal": "retained"}
    if row["outcome"] == "ready":
        row["outcome"] = android.deletion_evidence(device, item)["outcome"]
    if row["outcome"] != "ready":
        if row["outcome"] == "missing":
            row["removal"] = "missing"
        return row
    if plan["mode"] == "permanent":
        try:
            refused = files.remove_paths(
                device, [item["path"]], files.REMOVE_FILE, expected=item
            )
            row["removal"] = "refused" if refused else "removed"
            row["outcome"] = row["removal"]
        except AdbError:
            row.update(removal="uncertain", outcome="unavailable")
        return row
    destination = plan["destination"]
    outcome, path = android.archive(device, item, destination, {item["size"]: []})
    if outcome != "copied":
        return {**row, "outcome": "collision" if outcome == "archived" else outcome}
    row.update(
        outcome="copied", record=trash.store(plan, item, path), removal="uncertain"
    )
    # Keep recovery available even if the process exits during removal.
    journal(plan, row)
    try:
        row["removal"] = android.remove_verified(device, item, destination, path)
        if row["removal"] == "removed":
            row["outcome"] = "trashed"
    except (OptimizerError, OSError):
        pass
    return row


def space(plan):
    if plan["mode"] == "permanent":
        return None
    try:
        return transfer_plan.available(plan["destination"])
    except (OptimizerError, OSError):
        return None


def execute(device, job, free):
    plan = job.plan
    phase = "remove" if plan["mode"] == "permanent" else "copy"
    transfer_progress.deletion_progress(0, len(plan["items"]), phase)
    before = phone_space(device)
    job.start(before)
    rows = []
    blocked = None
    after = None
    if plan["mode"] == "trash":
        if free is None:
            blocked = "unavailable"
        elif free < selection.totals(plan["items"])["bytes"]:
            blocked = "full"
    for item in plan["items"]:
        if sessions.stopping():
            rows.extend(
                {**i, "outcome": "pending", "removal": "retained"}
                for i in plan["items"][len(rows) :]
            )
            break
        was_pending = blocked == "pending"
        if blocked:
            row = {**item, "outcome": blocked, "removal": "retained"}
        else:
            try:
                row = process(device, plan, item)
            except (OSError, OptimizerError) as exc:
                outcome = (
                    "full"
                    if getattr(exc, "errno", None) == errno.ENOSPC
                    else "unavailable"
                )
                row = {**item, "outcome": outcome, "removal": "retained"}
        if (
            row["outcome"] in {"unverified", "full", "unavailable"}
            or row["removal"] == "uncertain"
            or ("after_transfer" in plan and row["removal"] != "removed")
            or blocked
        ):
            blocked = "pending"
        rows.append(row)
        change = None
        if not was_pending and (blocked or len(rows) == len(plan["items"])):
            after = phone_space(device)
            if before is not None and after is not None:
                change = after - before
        journal(plan, row, change)
        transfer_progress.deletion_progress(len(rows), len(plan["items"]), phase)
    status = "partial" if any(r["removal"] != "removed" for r in rows) else "complete"
    job.save(status=status)
    return result(plan, status, rows, free, before, after)


def report(args, *, device=None):
    selection.require(
        args.serial and args.serial not in {".", ".."},
        "select the original phone with --serial",
    )
    try:
        if device is None:
            device = select_device(args.serial)
        if args.step == "plan":
            plan = preview(
                device,
                json.load(sys.stdin),
                args.dest,
                args.permanent,
                args.after_transfer,
            )
            return result(plan, "preview", plan["items"], space(plan))
        mode = "permanent" if args.permanent else "trash"
        plan = transfer_plan.load(device.serial, mode, args.plan)
        free = space(plan)
        with transfer_job.locked(plan) as job:
            job.check(False)
            if "after_transfer" in plan:
                require_transfer(plan)
            if not args.confirm:
                return result(
                    plan, "dry_run", android.recheck(device, plan["items"]), free
                )
            selection.require(
                args.allow_media,
                "review these selected files and explicitly authorize media with --allow-media",
            )
            if "after_transfer" in plan:
                selection.require(
                    all(
                        i["outcome"] == "ready"
                        for i in android.recheck(device, plan["items"])
                    ),
                    transfer_plan.REVIEW,
                )
            return execute(device, job, free)
    except (KeyError, ValueError, TypeError) as exc:
        raise OptimizerError("review the selection and trash settings again") from exc
    except OSError as exc:
        raise OptimizerError(
            "check the destination and optimizer home folders and retry"
        ) from exc
