"""Inspect a phone's computer trash. Only a reviewed, confirmed action purges."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from mobopt import (
    recovery,
    restore,
    runlog,
    selection,
    sessions,
    transfer_job,
    transfer_plan,
    trash,
)
from mobopt.trash import REVIEW
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table, human_size

DAYS = ("7", "15", "30", "60", "90", "manual")
OFFLINE = "reconnect the original trash volume and retry"


def arguments(commands):
    group = commands.add_parser(
        "trash", help="manage local trash or restore to the original phone"
    )
    actions = group.add_subparsers(dest="step", required=True)
    actions.add_parser("list", help="inspect usage, recovery IDs and expiry")
    for action, help_text in [
        ("recover", "recover a copy to an existing computer folder"),
        ("restore", "restore one copy to its original path on the original phone"),
    ]:
        step = actions.add_parser(action, help=help_text)
        step.add_argument("--record", required=True, help="recovery ID from trash list")
        if action == "recover":
            step.add_argument("--dest", required=True, help="existing computer folder")
        step.add_argument("--review", help="exact preview ID to confirm")
        step.add_argument("--confirm", action="store_true")
    for action, help_text in [
        ("retention", "preview the new eligibility dates"),
        ("expire", "preview removal of eligible copies"),
        ("empty", "preview permanent removal of all verified copies"),
    ]:
        step = actions.add_parser(action, help=help_text)
        step.add_argument("--volume", required=True, help="volume ID from trash list")
        if action == "retention":
            step.add_argument("--days", required=True, choices=DAYS)
        step.add_argument("--review", help="exact preview ID to confirm")
        step.add_argument("--confirm", action="store_true")


def policy_file(serial, volume):
    return transfer_plan.directory(serial) / "retention" / (volume + ".json")


def retention(serial, volume):
    try:
        days = json.loads(policy_file(serial, volume).read_bytes())
        selection.require(days in DAYS, REVIEW)
        return days
    except FileNotFoundError:
        return "30"


def expiry(record, days):
    return None if days == "manual" else record["stored_at"] + int(days) * 86400


def inspect(serial, records, now):
    destination = records[0]["destination"]
    volume = transfer_plan.fingerprint(destination)
    days = retention(serial, volume)
    try:
        free = transfer_plan.available(destination)
    except (OSError, OptimizerError):
        free = None
    items = []
    for record in records:
        status = trash.state(record)
        end = expiry(record, days)
        items.append(
            dict(
                id=record["id"],
                path=record["item"]["path"],
                size=record["item"]["size"],
                stored_at=record["stored_at"],
                status=status,
                expires_at=end,
                eligible=status == "available" and end is not None and end <= now,
            )
        )
    ready = [i for i in items if i["status"] == "available"]
    measured = free is not None and all(
        i["status"] not in {"unavailable", "corrupt"} for i in items
    )
    return dict(
        id=volume,
        available=free is not None,
        path=str(Path(destination["path"]) / trash.FOLDER),
        days=days,
        free_bytes=free,
        items=items,
        used_bytes=sum(i["size"] for i in ready) if measured else None,
        recoverable=len(ready) if free is not None else None,
    )


def inventory(serial, groups, now):
    volumes = [inspect(serial, records, now) for records in groups.values()]
    result = Report("Computer trash", data=dict(serial=serial, volumes=volumes))
    for volume in volumes:
        free, used = volume["free_bytes"], volume["used_bytes"]
        result.notes.append(
            f"{volume['path']} · {volume['id']} · retention (days): {volume['days']} · "
            f"free: {human_size(free) if free is not None else 'unavailable'} · "
            f"used: {human_size(used) if used is not None else 'unknown'} · "
            f"recoverable: {volume['recoverable'] if free is not None else 'unknown'}"
        )
        result.tables.append(
            Table(
                volume["path"],
                [
                    Column("Recovery ID"),
                    Column("Original"),
                    Column("Size", BYTES),
                    Column("State"),
                    Column("Eligible from (UTC)"),
                ],
                [
                    [
                        i["id"],
                        i["path"],
                        i["size"],
                        i["status"],
                        datetime.fromtimestamp(
                            i["expires_at"], timezone.utc
                        ).isoformat()
                        if i["expires_at"] is not None
                        else None,
                    ]
                    for i in volume["items"]
                ],
            )
        )
    if not volumes:
        result.notes.append("No trash records for this phone.")
    return result


def purge(record, outcome):
    """Only unlink the catalogued file, never enumerate or remove a directory."""
    path = Path(record["path"])
    destination = record["destination"]
    try:
        with transfer_job.plan_lock(record):
            selection.require(trash.state(record) == "available", REVIEW)
            info = path.lstat()
            selection.require(
                info.st_ino == record.get("inode") and info.st_nlink == 1, REVIEW
            )
            selection.require(path.resolve(strict=True) == path, REVIEW)
            transfer_plan.validate(destination)
            path.unlink()
            try:
                path.lstat()
            except FileNotFoundError:
                transfer_plan.validate(destination)
                selection.require(path.parent.is_dir(), OFFLINE)
                transfer_plan.write_json(trash.marker(record), outcome)
                return outcome
    except (OSError, OptimizerError, RuntimeError, ValueError):
        pass
    return "failed"


def change(args, records, now):
    serial = args.serial
    volume = inspect(serial, records, now)
    selection.require(volume["free_bytes"] is not None, OFFLINE)
    days = getattr(args, "days", volume["days"])
    eligible = [
        r
        for r, item in zip(records, volume["items"])
        if item["status"] == "available"
        and (args.step == "empty" or (days != "manual" and expiry(r, days) <= now))
    ]
    rows = [
        dict(id=r["id"], path=r["item"]["path"], size=r["item"]["size"])
        for r in eligible
    ]
    data = dict(
        serial=serial,
        volume=args.volume,
        action=args.step,
        days=days,
        previous=volume["days"],
        items=rows,
        **selection.totals(rows),
    )
    review = trash.review_once(args, data)
    data.update(review=review, status="preview")
    result = Report("Computer trash · " + args.step, data=data)
    result.notes.append(
        f"{volume['path']} · {len(rows)} files · {human_size(data['bytes'])}"
    )
    if args.step == "retention":
        result.notes.append(
            f"Retention (days): {volume['days']} → {days}. Shortening retention makes older copies eligible sooner. These files would be eligible now. Saving does not purge them."
        )
    else:
        result.notes.append(
            "Permanent removal of the listed recovery copies cannot be undone."
        )
    if not args.confirm:
        result.notes.append(
            f"Nothing changed. After approval repeat with --review {review} --confirm."
        )
    else:
        data["status"] = "complete"
        if args.step == "retention":
            transfer_plan.write_json(policy_file(serial, args.volume), days)
            runlog.record(
                serial,
                "retention",
                f"{volume['path']} · {days}",
                None,
                outcome="complete",
            )
        else:
            for record, row in zip(eligible, rows):
                if sessions.stopping():
                    data["status"] = "partial"
                    break
                row["outcome"] = purge(
                    record, "expired" if args.step == "expire" else "emptied"
                )
                if row["outcome"] == "failed":
                    data["status"] = "partial"
                runlog.record(
                    serial, args.step, json.dumps({**row, "record": record["id"]}), None
                )
        result.notes.append("Result: " + data["status"])
    result.tables.append(
        Table(
            "Affected copies",
            [
                Column("Recovery ID"),
                Column("Original"),
                Column("Size", BYTES),
                Column("Outcome"),
            ],
            [[r["id"], r["path"], r["size"], r.get("outcome")] for r in rows],
        )
    )
    return result


def report(args):
    selection.require(args.serial, "choose a phone profile with --serial")
    runlog.device_folder(args.serial)
    try:
        if args.step == "recover":
            return recovery.report(args)
        if args.step == "restore":
            return restore.report(args)
        groups = {}
        for record in trash.records(args.serial):
            volume = transfer_plan.fingerprint(record["destination"])
            groups.setdefault(volume, []).append(record)
        now = int(time.time())
        if args.step == "list":
            return inventory(args.serial, groups, now)
        selection.require(args.volume in groups, REVIEW)
        return change(args, groups[args.volume], now)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise OptimizerError(
            "check the local trash history and storage and retry"
        ) from exc
