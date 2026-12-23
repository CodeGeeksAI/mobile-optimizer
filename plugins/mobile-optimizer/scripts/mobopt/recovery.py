"""Recover one catalogued file locally, retaining the original trash copy."""

from __future__ import annotations

import errno
import json
import os
import shutil
import tempfile
from pathlib import Path

from mobopt import runlog, selection, transfer_job, transfer_plan, trash
from mobopt.android import transfer as android
from mobopt.errors import OptimizerError
from mobopt.render import Report, human_size


def check(record, destination, target):
    status = trash.state(record)
    if status != "available":
        return status + "_copy" if status in {"expired", "emptied"} else status
    if os.path.lexists(target):
        return "collision"
    if transfer_plan.available(destination) < record["item"]["size"]:
        return "full"
    return "ready"


def copy_verified(record, destination, target):
    with transfer_job.plan_lock(record):
        outcome = check(record, destination, target)
        if outcome != "ready":
            return outcome
        folder = transfer_plan.validate(destination)
        item = record["item"]
        partial = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=folder, prefix=".mobopt-", delete=False
            ) as output:
                partial = Path(output.name)
                with Path(record["path"]).open("rb") as source:
                    shutil.copyfileobj(source, output)
                output.flush()
                os.fsync(output.fileno())
            if not android.verified(destination, partial, item):
                return "unverified"
            android.publish(partial, target)
            if not android.verified(destination, target, item):
                return "unverified"
            return "recovered"
        finally:
            if partial and transfer_plan.validate(destination) == folder:
                partial.unlink(missing_ok=True)


def report(args):
    record = trash.load_record(args.serial, args.record)
    destination = transfer_plan.identify(args.dest)
    folder = Path(destination["path"])
    selection.require(
        all(part.casefold() != trash.FOLDER.casefold() for part in folder.parts),
        "choose a folder outside managed trash",
    )
    item = record["item"]
    target = folder / Path(item["path"]).name
    data = dict(
        serial=args.serial,
        record=args.record,
        path=item["path"],
        size=item["size"],
        destination=str(target),
    )
    intent = {**data, "action": "recover", "folder": destination}
    if not args.confirm:
        outcome = check(record, destination, target)
        review = trash.review_once(args, intent) if outcome == "ready" else None
        status = "preview" if review else "blocked"
    else:
        review = trash.review_once(args, intent)
        try:
            outcome = copy_verified(record, destination, target)
        except FileExistsError:
            outcome = "collision"
        except OSError as exc:
            outcome = "full" if exc.errno == errno.ENOSPC else "failed"
        except (OptimizerError, RuntimeError):
            outcome = "unavailable"
        status = "complete" if outcome == "recovered" else "failed"
        runlog.record(
            args.serial, "recover", json.dumps({**data, "outcome": outcome}), None
        )
    data.update(status=status, review=review, outcome=outcome)
    result = Report("Recover to computer", data=data)
    result.notes.extend(
        [
            f"{item['path']} · {human_size(item['size'])} → {target}",
            f"{status} · {outcome}. Recovery keeps the trash copy and never overwrites a file.",
        ]
    )
    if status == "preview":
        result.notes.append(f"After approval repeat with --review {review} --confirm.")
    elif outcome == "collision":
        result.notes.append("Choose another folder and preview again.")
    elif status != "complete":
        result.notes.append(
            "Check both volumes and the copy in trash list, then preview again."
        )
    return result
