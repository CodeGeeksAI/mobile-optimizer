"""Plan, confirm and report exact selected-file transfers."""

from __future__ import annotations

import errno
import json
import sys
from pathlib import Path

from mobopt import runlog, selection, transfer_job, transfer_plan, trash
from mobopt.android import transfer as android
from mobopt.android.adb import AdbError, select_device
from mobopt.android.disk import data_partition
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table, human_size

MODES = ("copy", "move")


def arguments(commands):
    group = commands.add_parser("transfer", help="transfer selected files")
    actions = group.add_subparsers(dest="step", required=True)
    settings = actions.add_parser("destination", help="one preference per phone")
    choice = settings.add_mutually_exclusive_group()
    choice.add_argument("--remember", metavar="FOLDER")
    choice.add_argument("--forget", action="store_true")
    settings.add_argument("--confirm", action="store_true")
    plan = actions.add_parser(
        "plan", help="preview a files select data object on stdin"
    )
    plan.add_argument("--mode", required=True, choices=MODES)
    plan.add_argument("--dest", help="existing folder, defaults to saved preference")
    actions.add_parser("pending", help="list interrupted transfers for this phone")
    for step in ("run", "resume"):
        run = actions.add_parser(step, help=f"{step} an exact preview")
        run.add_argument("--mode", required=True, choices=MODES)
        run.add_argument("--plan", required=True)
        run.add_argument("--confirm", action="store_true")


def pending_report(serial):
    jobs = list(transfer_job.pending(serial))
    report = Report("Interrupted transfers", data=dict(serial=serial, jobs=jobs))
    report.tables.append(
        Table(
            "Paused transfers",
            [
                Column("Plan"),
                Column("Operation"),
                Column("Destination"),
                Column("Available"),
                Column("Finished"),
            ],
            [
                [
                    j["plan"],
                    j["mode"],
                    j["destination"],
                    j["available"],
                    f"{j['done']}/{j['count']}",
                ]
                for j in jobs
            ],
        )
    )
    return report


def destination_report(args):
    data = transfer_plan.settings(args.serial, args.remember, args.forget, args.confirm)
    report = Report("Transfer destination", data=data)
    report.notes.append(data["destination"] or "No saved destination.")
    if data["destination"] and data["free_bytes"] is None:
        report.notes.append(transfer_plan.RECONNECT)
    if data["dry_run"]:
        report.notes.append("Dry run. Add --confirm to save this preference.")
    return report


def preview(device, request: dict, mode: str, folder: str | None):
    selection.require(
        isinstance(request, dict) and request.get("serial") == device.serial
    )
    files = selection.snapshot(device.serial, request)["files"]
    selection.require(files, "select at least one file")
    destination = transfer_plan.choose(device.serial, folder)
    selection.require(
        all(
            part.casefold() != trash.FOLDER.casefold()
            for part in Path(destination["path"]).parts
        ),
        "choose an archive outside managed trash",
    )
    items = [android.preview(device, file) for file in files]
    return transfer_plan.save(device.serial, mode, destination, items)


def phone_space(device):
    try:
        return data_partition(device)[1]
    except (OSError, AdbError):
        return None


def result(plan, status, items, space, before=None, after=None):
    serial, folder = plan["serial"], plan["destination"]["path"]
    totals = selection.totals(items)
    move = plan["mode"] == "move"
    estimate = (
        sum(i["size"] for i in plan["items"] if i["outcome"] == "ready") if move else 0
    )
    data = dict(
        serial=serial,
        destination=folder,
        mode=plan["mode"],
        status=status,
        plan=plan["plan"],
        items=items,
        **totals,
        free_bytes=space,
        estimate=estimate,
        phone_free_before=before,
        phone_free_after=after,
        measured_change_bytes=after - before
        if before is not None and after is not None
        else None,
    )
    report = Report("Selected files", data=data)
    report.notes.extend(
        [
            f"{serial} → {folder} · {totals['count']} files · {human_size(totals['bytes'])}",
            (
                f"Move may free {human_size(estimate)}. Verified originals may leave the phone even when an identical copy already exists."
                if move
                else "Copy keeps all originals and frees no phone space."
            ),
            f"Plan: {plan['plan']} ({status})",
        ]
    )
    if status in {"preview", "dry_run"}:
        report.notes.append(
            "Nothing transferred. Use --confirm only after reviewing this exact plan."
        )
    else:
        report.notes.append(
            "Phone free space after transfer: "
            + (human_size(after) if after is not None else "unavailable")
        )
        change = data["measured_change_bytes"]
        report.notes.append(
            f"Measured change: {change:+d} bytes"
            if change is not None
            else "Measured change unavailable."
        )
    if space is not None and space < totals["bytes"]:
        report.notes.append(
            "Space may be insufficient. Existing identical copies are verified during the run."
        )
    report.tables.append(
        Table(
            "Files",
            [
                Column("Source"),
                Column("Size", BYTES),
                Column("Target"),
                Column("Outcome"),
                Column("Original"),
            ],
            [
                [i["path"], i["size"], i["target"], i["outcome"], i.get("removal", "-")]
                for i in items
            ],
        )
    )
    return report


def process(device, job, item, index):
    plan = job.plan
    current = job.state["current"]
    if current:
        selection.require(current["id"] == item["id"], transfer_plan.REVIEW)
        path = Path(current["target"])
        if current["phase"] == "removing":
            selection.require(
                plan["mode"] == "move"
                and item["outcome"] == "ready"
                and current["outcome"] in {"archived", "copied"},
                transfer_plan.REVIEW,
            )
            # Never repeat a removal against a replacement. If the reply was
            # lost and the source is gone, report its absence without guessing.
            selection.require(
                android.verified(plan["destination"], path, item), transfer_job.RECHECK
            )
            removal = android.remove_verified(device, item, plan["destination"], path)
            return {
                **item,
                "target": str(path),
                "outcome": current["outcome"],
                "removal": removal,
            }

    row = {**item, "removal": "retained"}
    if item["outcome"] == "ready":
        row["outcome"] = android.evidence(device, item)["outcome"]
    if row["outcome"] == "missing":
        row["removal"] = "missing"
    if row["outcome"] != "ready":
        return row

    def publishing(target):
        job.intent({**item, "target": str(target), "outcome": "copied"}, "publishing")

    outcome, path = android.archive(
        device, item, plan["destination"], index, on_publish=publishing
    )
    if (
        current
        and current["phase"] == "publishing"
        and str(path) == current["target"]
        and outcome == "archived"
    ):
        outcome = "copied"
    row.update(target=str(path), outcome=outcome)
    if plan["mode"] == "move" and outcome in {"archived", "copied"}:
        job.intent(row, "removing")
        try:
            row["removal"] = android.remove_verified(
                device, item, plan["destination"], path
            )
        except AdbError:
            row["removal"] = "uncertain"
    return row


def journal(plan, row, change=None):
    detail = dict(
        plan=plan["plan"],
        path=row["path"],
        selected_bytes=row["size"],
        target=row["target"],
        outcome=row["outcome"],
        removal=row["removal"],
    )
    if change is not None:
        detail["measured_change_bytes"] = change
    runlog.record(plan["serial"], plan["mode"], json.dumps(detail), None)


def execute(device, job, progress, resume):
    plan = job.plan
    destination = plan["destination"]
    serial = device.serial
    if not resume:
        job.start(phone_space(device))
    before = job.state["before"]
    items = job.completed()
    recorded = job.journaled() if resume else {}
    status = "complete"
    after = None
    index = None
    for item in plan["items"][len(items) :]:
        previous = recorded.get(item["path"])
        if previous:
            row = {**item, **previous}
            if row["outcome"] in {"copied", "archived"}:
                selection.require(
                    android.verified(destination, Path(row["target"]), item),
                    transfer_job.RECHECK,
                )
        else:
            try:
                if index is None:
                    index = android.index_files(
                        destination, {i["size"] for i in plan["items"]}
                    )
                row = process(device, job, item, index)
            except (OSError, OptimizerError) as exc:
                outcome = (
                    "full"
                    if getattr(exc, "errno", None) == errno.ENOSPC
                    else "unavailable"
                )
                current = job.state["current"]
                uncertain = current and current["phase"] == "removing"
                row = {
                    **item,
                    "outcome": outcome,
                    "removal": "uncertain" if uncertain else "retained",
                }
        items.append(row)
        if row["outcome"] in {"full", "unavailable"} or row["removal"] == "uncertain":
            status = "paused"
        if status == "paused" or len(items) == len(plan["items"]):
            after = phone_space(device)
        if status == "complete":
            if not previous:
                journal(
                    plan,
                    row,
                    after - before
                    if before is not None and after is not None
                    else None,
                )
            job.finish_item(row)
        progress(
            dict(
                plan=plan["plan"],
                serial=serial,
                done=job.state["done"],
                count=len(plan["items"]),
                item=row,
            )
        )
        if status == "paused":
            items.extend(
                {**i, "outcome": "pending"} for i in plan["items"][len(items) :]
            )
            break
    if status == "complete":
        job.save(status="complete")
    return result(plan, status, items, None, before, after)


def report(args):
    selection.require(
        args.serial and args.serial not in {".", ".."}, "specify a phone with --serial"
    )
    try:
        if args.step == "destination":
            return destination_report(args)
        if args.step == "pending":
            return pending_report(args.serial)
        device = select_device(args.serial)
        if args.step == "plan":
            plan = preview(device, json.load(sys.stdin), args.mode, args.dest)
            return result(
                plan,
                "preview",
                plan["items"],
                transfer_plan.available(plan["destination"]),
            )
        plan = transfer_plan.load(device.serial, args.mode, args.plan)
        space = transfer_plan.available(plan["destination"])

        def progress(data):
            message = (
                json.dumps(data)
                if args.json
                else f"[{data['done']}/{data['count']}] {data['item']['outcome']}"
            )
            print(message, file=sys.stderr, flush=True)

        resume = args.step == "resume"
        with transfer_job.locked(plan) as job:
            job.check(resume)
            if args.confirm:
                return execute(device, job, progress, resume)
            completed = job.completed() if resume else []
            items = completed + android.recheck(device, plan["items"][len(completed) :])
            return result(plan, "dry_run", items, space)
    except (TypeError, KeyError, ValueError, OverflowError) as exc:
        raise OptimizerError(
            "review the selection and transfer settings and try again"
        ) from exc
    except OSError as exc:
        raise OptimizerError(
            "check the destination and optimizer home folders and retry"
        ) from exc
