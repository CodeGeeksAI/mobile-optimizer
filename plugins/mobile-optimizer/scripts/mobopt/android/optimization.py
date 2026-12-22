"""One reviewed Android optimization and its observed measurements."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from mobopt import diagnostic_history, plans, runlog, transfer_plan
from mobopt.android import disk
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table, human_size

TRIM_CACHES = "trim-caches"
CACHE_EFFECT = (
    "Ask Android to clear caches across all apps. Apps may start more slowly "
    "while rebuilding them. No undo. App reset and gallery thumbnail cleanup "
    "are separate operations."
)


def review_action(device, action, confirm, review, *, allow_latest=False, **scope):
    data = dict(serial=device.serial, action=action, **scope)
    directory = (
        runlog.home() / runlog.device_folder(device.serial) / "optimization-reviews"
    )
    message = "review this optimization again on the selected phone"
    # Preserve the original CLI spelling after a matching dry run. The desktop
    # always supplies the token, even with multiple previews of the same action.
    latest = directory / f"latest-{action}"
    try:
        if allow_latest and confirm and review is None:
            review = json.loads(latest.read_bytes())
        data["review"] = plans.review_once(
            directory, data, confirm=confirm, review=review, message=message
        )
        if allow_latest and not confirm:
            transfer_plan.write_json(latest, data["review"])
    except (OSError, ValueError) as exc:
        raise OptimizerError(message) from exc
    data["status"] = "preview"
    return data


def record(device, data, status, before, after, *, animation=None, recovery=False):
    start, end = before.get("free_bytes"), after.get("free_bytes")
    delta = end - start if start is not None and end is not None else None
    data.update(status=status, before=before, after=after, measured_change_bytes=delta)
    runlog.record(
        device.serial,
        data["action"],
        "",
        None,
        outcome=status,
        measured_change_bytes=delta,
        recovery=recovery,
        animation=animation,
    )
    data["history_saved"] = diagnostic_history.save(
        device.serial, data["action"], before, after, status
    )


def free_space(device):
    try:
        total, free = disk.data_partition(device)
        return free if 0 < total < 2**53 else None
    except (OptimizerError, OSError, ValueError):
        return None


def trim_caches(device, confirm=False, review=None):
    data = review_action(device, TRIM_CACHES, confirm, review)
    report = Report("App caches", data=data)
    report.notes.append(CACHE_EFFECT)
    if not confirm:
        # Cached estimates describe neither the scope nor the result of a trim.
        try:
            estimate = disk.read_android_categories(device).get("App Cache")
        except (OptimizerError, OSError, ValueError):
            estimate = None
        if estimate is not None and estimate >= 2**53:
            estimate = None
        data["estimate_bytes"] = estimate
        report.notes += [
            f"Android estimate: {human_size(estimate)}. Actual savings can vary."
            if estimate is not None
            else "Android estimate unavailable.",
            f"Nothing was changed. After approval, repeat with --review {data['review']} --confirm.",
        ]
        return report

    start = datetime.now(timezone.utc).isoformat()
    before = free_space(device)
    status = disk.trim_app_caches(device)
    end = datetime.now(timezone.utc).isoformat()
    after = free_space(device)
    record(
        device,
        data,
        status,
        {"measured_at": start, "free_bytes": before},
        {"measured_at": end, "free_bytes": after},
    )
    report.tables.append(
        Table(
            "Observed free space",
            [Column(label, BYTES) for label in ("Before", "After", "Change")],
            [[before, after, data["measured_change_bytes"]]],
        )
    )
    report.notes += [
        {
            "complete": "Android completed the cache request.",
            "refused": "Android refused the cache request.",
            "uncertain": "Could not verify completion. Check the phone before retrying.",
        }[status],
        "Other phone activity may also change free space. Missing readings are unavailable.",
    ]
    return report
