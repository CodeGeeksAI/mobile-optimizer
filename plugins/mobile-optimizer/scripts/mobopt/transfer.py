"""Plan, confirm and report exact selected-file transfers."""

from __future__ import annotations

import errno
import json
import sys
from pathlib import Path

from mobopt import (
    destinations,
    operator_archive,
    runlog,
    selection,
    sessions,
    transfer_job,
    transfer_plan,
    trash,
)
from mobopt.android import transfer as android
from mobopt.android.adb import AdbError, select_device
from mobopt.android.disk import data_partition
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table, human_size

MODES = ("copy", "move")


def arguments(commands):
    group = commands.add_parser("transfer", help="transfer selected files")
    actions = group.add_subparsers(dest="step", required=True)
    destinations.arguments(actions)
    settings = actions.add_parser("destination", help="one preference per phone")
    choice = settings.add_mutually_exclusive_group()
    choice.add_argument("--remember", metavar="FOLDER")
    choice.add_argument("--forget", action="store_true")
    settings.add_argument("--confirm", action="store_true")
    plan = actions.add_parser(
        "plan", help="preview a files select data object on stdin"
    )
    plan.add_argument("--mode", required=True, choices=MODES)
    target = plan.add_mutually_exclusive_group()
    target.add_argument("--dest", help="existing folder, defaults to saved preference")
    target.add_argument(
        "--alias", help="registered name, never falls back to a preference"
    )
    plan.add_argument("--label", help="device label for this professional archive only")
    actions.add_parser("pending", help="list interrupted transfers for this phone")
    for step in ("run", "resume", "stop"):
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
                Column("Cause"),
            ],
            [
                [
                    j["plan"],
                    j["mode"],
                    j["destination"],
                    j["available"],
                    f"{j['done']}/{j['count']}",
                    j["cause"] or "interrupted",
                ]
                for j in jobs
            ],
        )
    )
    return report


def stop_report(args):
    # Do not wait on the execution lock or require a working USB connection.
    plan = transfer_plan.load(args.serial, args.mode, args.plan)
    job = transfer_job.Job(plan)
    selection.require(job.state.get("status") != "complete", "transfer already ended")
    report = Report(
        "Stop transfer",
        data=dict(
            serial=args.serial, plan=args.plan, mode=args.mode, requested=args.confirm
        ),
    )
    if args.confirm:
        job.stop_file.touch()
        report.notes.append(
            "Stop requested. Wait for the current file operation to finish."
        )
    else:
        report.notes.append("Dry run. Add --confirm to request a safe stop.")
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


def preview(
    device,
    request: dict,
    mode: str,
    folder: str | None = None,
    *,
    alias=None,
    label=None,
):
    selection.require(
        isinstance(request, dict) and request.get("serial") == device.serial
    )
    files = selection.snapshot(device.serial, request)["files"]
    selection.require(files, "select at least one file")
    if alias is not None:
        selection.require(folder is None, destinations.CHOOSE)
        destination = destinations.resolve(device.serial, alias)
    else:
        destination = transfer_plan.choose(device.serial, folder)
    selection.require(
        all(
            part.casefold() != trash.FOLDER.casefold()
            for part in Path(destination["path"]).parts
        ),
        "choose an archive outside managed trash",
    )
    archive = None
    if "template" in destination:
        archive = operator_archive.propose(device, destination, label)
    else:
        selection.require(label is None, "use --label with a professional --alias")
    items = [
        android.preview(device, file, preserve_paths=archive is not None)
        for file in files
    ]
    return transfer_plan.save(
        device.serial,
        mode,
        destination,
        items,
        sequence=request.get("sequence"),
        archive=archive,
    )


def phone_space(device):
    try:
        return data_partition(device)[1]
    except (OSError, AdbError):
        return None


def result(
    plan, status, items, space, before=None, after=None, *, capacity=None, cause=None
):
    serial, folder = plan["serial"], plan.get("archive", plan["destination"])["path"]
    totals = selection.totals(items)
    move = plan["mode"] == "move"
    remaining = sum(i["size"] for i in items if i["outcome"] == "ready")
    estimate = remaining if move else 0
    data = dict(
        serial=serial,
        destination=folder,
        alias=plan["destination"].get("alias"),
        archive_label=plan.get("archive", {}).get("label"),
        capacity_bytes=capacity,
        mode=plan["mode"],
        status=status,
        cause=cause,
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
            f"Plan: {plan['plan']} ({status})",
        ]
    )
    if data["alias"]:
        report.notes.append(f"Named destination: {data['alias']}")
    if status == "paused":
        report.notes.append(
            f"Paused ({cause}). Reconnect the phone and storage, review transfer resume "
            f"--mode {plan['mode']} --plan {plan['plan']} and approve again."
        )
    if capacity is not None:
        report.notes.append(
            f"Available: {human_size(space)} of {human_size(capacity)}."
        )
    if status in {"preview", "dry_run"}:
        report.notes.append(
            f"Move may free {human_size(estimate)}. Verified originals may leave the phone even when an identical copy already exists."
            if move
            else "Copy keeps all originals and frees no phone space."
        )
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
    if space is not None and space < remaining:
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
                android.verified(job.destination, path, item), transfer_job.RECHECK
            )
            removal = android.remove_verified(
                device, item, job.destination, path, stopping=job.stopping
            )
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
        device,
        item,
        job.destination,
        index,
        on_publish=publishing,
        publishing=current["target"]
        if current and current["phase"] == "publishing"
        else None,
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
                device, item, job.destination, path, stopping=job.stopping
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


def pause_reason(job, row):
    if row["removal"] == "uncertain":
        return "uncertain"
    if row["outcome"] in {"full", "unavailable"}:
        return row["outcome"]
    if sessions.stopping():
        # A closed customer session cannot resume. Journal the retained original
        # and its verified delivery before quarantining the rest of the job.
        return None
    if (
        job.stop_file.exists()
        and row["removal"] == "retained"
        and job.plan["mode"] == "move"
    ):
        return "stopped"
    if job.plan.get("sequence"):
        if row["outcome"] not in {"copied", "archived"}:
            return row["outcome"]
        if job.plan["mode"] == "move" and row["removal"] != "removed":
            return row["removal"]
    return None


def execute(device, job, progress, resume):
    plan = job.plan
    serial = device.serial
    if not resume:
        job.start(phone_space(device))
    destination = job.destination
    before = job.state["before"]
    items = job.completed()
    recorded = job.journaled() if resume else {}
    cause = None
    after = None
    index = None
    for item in plan["items"][len(items) :]:
        if job.stopping():
            cause = "stopped"
            break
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
        cause = pause_reason(job, row)
        if cause or len(items) == len(plan["items"]):
            after = phone_space(device)
        # A verified archive with an absent original needs no further removal.
        # Record the absence once. It still blocks the dependent deletion.
        if not cause or (
            cause == "missing" and row["outcome"] in {"copied", "archived"}
        ):
            if not previous:
                journal(
                    plan,
                    row,
                    after - before
                    if before is not None and after is not None
                    else None,
                )
            job.finish_item(row)
            if job.state["done"] == len(plan["items"]):
                cause = None
        progress(
            dict(
                plan=plan["plan"],
                serial=serial,
                done=job.state["done"],
                count=len(plan["items"]),
                item=row,
            )
        )
        if cause:
            break
    if not cause and job.stopping():
        cause = "stopped"
    if cause:
        items.extend({**i, "outcome": "pending"} for i in plan["items"][len(items) :])
    if after is None:
        after = phone_space(device)
    status = "paused" if cause else "complete"
    job.save(status=status, cause=cause)
    job.stop_file.unlink(missing_ok=True)
    return result(plan, status, items, None, before, after, cause=cause)


def plan_space(plan, done=0):
    if "alias" in plan["destination"]:
        usage = destinations.check(plan, plan["items"][done:])
        return usage.free, usage.total
    return transfer_plan.available(plan["destination"]), None


def recheck_resume(device, job):
    plan = job.plan
    remaining = android.recheck(device, plan["items"][job.state["done"] :])
    current = job.state["current"]
    if current and current["phase"] == "removing":
        selection.require(
            remaining and current["id"] == remaining[0]["id"], transfer_plan.REVIEW
        )
        first = remaining[0]
        if plan["mode"] == "move":
            selection.require(
                android.verified(job.destination, Path(current["target"]), first),
                transfer_job.RECHECK,
            )
            first.update(
                target=current["target"],
                removal="retained"
                if job.state.get("cause") == "stopped"
                else "uncertain",
            )
            # A lost removal reply can leave no source to check. It is never
            # evidence of a successful removal for the next destructive step.
            if first["outcome"] == "missing":
                first.update(outcome=current["outcome"], removal="missing")
    if "alias" in plan["destination"] or plan.get("sequence"):
        selection.require(
            all(
                i["outcome"] == "ready" or i.get("removal") == "missing"
                for i in remaining
            ),
            transfer_plan.REVIEW,
        )
    return remaining


def report(args):
    selection.require(
        args.serial and args.serial not in {".", ".."}, "specify a phone with --serial"
    )
    try:
        if args.step == "aliases":
            return destinations.report(args)
        if args.step == "destination":
            return destination_report(args)
        if args.step == "pending":
            return pending_report(args.serial)
        if args.step == "stop":
            return stop_report(args)
        device = select_device(args.serial)
        if args.step == "plan":
            plan = preview(
                device,
                json.load(sys.stdin),
                args.mode,
                args.dest,
                alias=args.alias,
                label=args.label,
            )
            space, capacity = plan_space(plan)
            return result(plan, "preview", plan["items"], space, capacity=capacity)
        plan = transfer_plan.load(device.serial, args.mode, args.plan)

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
            if (
                args.confirm
                and not resume
                and ("alias" in plan["destination"] or plan.get("sequence"))
            ):
                android.check_identities(device, plan["items"])
            space, capacity = plan_space(plan, job.state.get("done", 0))
            if resume:
                remaining = recheck_resume(device, job)
                if not args.confirm:
                    return result(
                        plan,
                        "dry_run",
                        job.completed() + remaining,
                        space,
                        capacity=capacity,
                        cause=job.state.get("cause"),
                    )
            if args.confirm:
                return execute(device, job, progress, resume)
            items = android.recheck(device, plan["items"])
            return result(plan, "dry_run", items, space, capacity=capacity)
    except (TypeError, KeyError, ValueError, OverflowError) as exc:
        raise OptimizerError(
            "review the selection and transfer settings and try again"
        ) from exc
    except OSError as exc:
        raise OptimizerError(
            "check the destination and optimizer home folders and retry"
        ) from exc
