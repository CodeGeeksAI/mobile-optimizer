"""Restore a single verified trash entry to its recorded Android location."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

from mobopt import runlog, selection, transfer_job, trash
from mobopt.android import adb, restore as android
from mobopt.errors import OptimizerError
from mobopt.render import Report, human_size


def _journaled(record):
    # A file supplied alongside a freshly constructed record and plan is not a
    # managed deletion. Cross-check the independent local change journal.
    for entry in runlog.read_journal(record["serial"]):
        if entry["action"] != "trash":
            continue
        detail = json.loads(entry["detail"])
        if (
            detail["record"] == record["id"]
            and detail["plan"] == record["plan"]
            and detail["path"] == record["item"]["path"]
            and detail["selected_bytes"] == record["item"]["size"]
            and detail["recovery"] is True
        ):
            return True
    return False


def _apply(device, record):
    # A path on a removable volume can be replaced during transfer. Hash a
    # private snapshot before sending anything and stream from that same handle.
    item = record["item"]
    path = Path(record["path"])
    with tempfile.TemporaryFile(dir=runlog.home()) as snapshot:
        digest = hashlib.sha256()
        with path.open("rb") as source:
            info = os.fstat(source.fileno())
            if info.st_ino != record["inode"] or info.st_nlink != 1:
                return "changed"
            while chunk := source.read(1024 * 1024):
                if snapshot.tell() + len(chunk) > item["size"]:
                    return "changed"
                snapshot.write(chunk)
                digest.update(chunk)
        if (
            snapshot.tell() != item["size"]
            or digest.hexdigest() != item["digest"]
            or not os.path.samestat(path.lstat(), info)
            or path.lstat().st_mtime_ns != info.st_mtime_ns
        ):
            return "changed"
        snapshot.seek(0)
        return android.restore(device, record, snapshot)


def _attempt(record, confirm):
    try:
        with transfer_job.plan_lock(record):
            status = trash.state(record)
            if status != "available":
                return status + "_copy" if status in {"expired", "emptied"} else status
            info = Path(record["path"]).lstat()
            if info.st_ino != record["inode"] or info.st_nlink != 1:
                return "changed"
            device = adb.select_device(record["serial"])
            outcome = android.check(device, record)
            if outcome != "ready" or not confirm:
                return outcome
            return _apply(device, record)
    except adb.AdbError:
        return "phone_unavailable"
    except (OSError, OptimizerError, RuntimeError):
        return "unavailable"


def report(args):
    record = trash.load_record(args.serial, args.record)
    item = record["item"]
    selection.require(
        item["outcome"] == "ready"
        and selection.valid_id(item["digest"])
        and _journaled(record),
        trash.INVALID,
    )
    data = dict(
        serial=args.serial,
        action="restore",
        record=args.record,
        path=item["path"],
        size=item["size"],
        destination=item["path"],
    )
    if args.confirm:
        review = trash.review_once(args, data)
        outcome = _attempt(record, True)
        status = "complete" if outcome == "restored" else "failed"
        runlog.record(
            args.serial,
            "restore",
            json.dumps({**data, "outcome": outcome}),
            None,
            selected_bytes=item["size"],
        )
    else:
        outcome = _attempt(record, False)
        review = trash.review_once(args, data) if outcome == "ready" else None
        status = "preview" if review else "blocked"
    data.update(status=status, review=review, outcome=outcome)
    result = Report("Restore to original phone", data=data)
    result.notes.extend(
        [
            f"{args.serial} · {item['path']} · {human_size(item['size'])}",
            f"{status} · {outcome}. Restore keeps the trash copy and never overwrites a file.",
        ]
    )
    if review and not args.confirm:
        result.notes.append(f"After approval repeat with --review {review} --confirm.")
    elif outcome == "unverified":
        result.notes.append(
            "Check the original path for a partial file before trying again."
        )
    elif outcome == "collision":
        result.notes.append("A file already occupies the original path.")
    elif status != "complete":
        result.notes.append(
            "Check the original phone, folder and trash volume and preview again."
        )
    result.notes.append(
        f"To recover without a phone use trash recover --record {args.record} --dest FOLDER."
    )
    return result
