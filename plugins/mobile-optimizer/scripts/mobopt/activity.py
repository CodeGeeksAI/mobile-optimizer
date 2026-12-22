"""One phone's local activity, with no executable undo instructions."""

from __future__ import annotations

import json

from mobopt import runlog, trash
from mobopt.android.file_dates import check_dates
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table

FAILURES = {
    "failed",
    "phone_unavailable",
    "folder_unavailable",
    "corrupt",
    "emptied_copy",
    "expired_copy",
    "changed",
    "collision",
    "missing",
    "full",
    "unavailable",
    "unverified",
    "refused",
}
SUCCESS = {
    "complete",
    "archived",
    "copied",
    "moved",
    "removed",
    "restored",
    "trashed",
    "expired",
    "emptied",
    "recovered",
}


def normalize(entry, plans=None):
    evidence = entry
    detail = entry.get("detail", "")
    if entry["action"] in {
        "copy",
        "move",
        "trash",
        "delete",
        "restore",
        "expire",
        "empty",
        "recover",
    }:
        try:
            item = json.loads(detail)
        except (ValueError, TypeError):
            item = None
        if isinstance(item, dict):
            evidence = {**item, **entry}
            detail = item.get("destination") or item.get("path", "")
            if item.get("record") and plans is not None:
                try:
                    record = trash.load_record(
                        entry["serial"], item["record"], plans=plans
                    )
                    state = trash.state(record)
                    evidence["recovery"] = (
                        None if state == "unavailable" else state == "available"
                    )
                except OptimizerError:
                    evidence["recovery"] = None
    outcome = evidence.get("outcome")
    removal = evidence.get("removal")
    if outcome in FAILURES:
        status = "failed"
    elif outcome == "partial" or (
        entry["action"] in {"move", "trash"}
        and outcome in SUCCESS
        and removal in {"retained", "refused", "uncertain", "missing"}
    ):
        status = "partial"
    elif (
        entry["action"] in {"move", "trash"}
        and removal is None
        and outcome in {"copied", "archived"}
    ):
        status = "unknown"
    elif outcome in SUCCESS:
        status = "complete"
    else:
        status = "unknown"
    return dict(
        time=entry["time"],
        action=entry["action"],
        detail=detail,
        status=status,
        outcome=outcome,
        removal=removal,
        selected_bytes=evidence.get("selected_bytes"),
        measured_change_bytes=evidence.get("measured_change_bytes"),
        recovery=evidence.get("recovery"),
    )


def summary(entries):
    """Only these aggregates may be used for a scoped assistant summary."""
    counts = {
        key: sum(row["status"] == key for row in entries)
        for key in ("complete", "partial", "failed", "unknown")
    }
    totals = {}
    for key in ("selected_bytes", "measured_change_bytes"):
        known = [row[key] for row in entries if type(row[key]) is int]
        totals[key] = sum(known) if known else None
        totals[key + "_records"] = len(known)
    return dict(records=len(entries), **counts, **totals)


def report(serial, date_from=None, date_to=None, summary_only=False):
    if not serial:
        raise OptimizerError("specify --serial before journal to query one phone")
    check_dates(date_from, date_to, "auto")
    plans = None if summary_only else {}
    entries = [
        normalize(entry, plans)
        for entry in runlog.read_journal(serial, date_from, date_to)
    ]
    entries.sort(key=lambda entry: entry["time"], reverse=True)
    stats = summary(entries)
    data = dict(date_from=date_from, date_to=date_to, summary=stats)
    result = Report("Phone activity", data=data)
    result.notes.append(
        f"{stats['records']} records, {stats['partial']} partial, {stats['failed']} failed, {stats['unknown']} with unknown result."
    )
    if summary_only:
        result.tables.append(
            Table(
                "Known totals",
                [Column("Quantity"), Column("Records"), Column("Total", BYTES)],
                [
                    [label, stats[key + "_records"], stats[key]]
                    for label, key in [
                        ("Selected", "selected_bytes"),
                        ("Measured free space change", "measured_change_bytes"),
                    ]
                ],
            )
        )
        return result
    data.update(serial=serial, entries=entries)
    result.tables.append(
        Table(
            "Local activity",
            [
                Column("Time"),
                Column("Action"),
                Column("Status"),
                Column("Outcome"),
                Column("Removal"),
                Column("Selected", BYTES),
                Column("Measured free space change", BYTES),
                Column("Recoverable now"),
                Column("Detail"),
            ],
            [
                [
                    row["time"],
                    row["action"],
                    row["status"],
                    row["outcome"],
                    row["removal"],
                    row["selected_bytes"],
                    row["measured_change_bytes"],
                    row["recovery"],
                    row["detail"],
                ]
                for row in entries
            ],
        )
    )
    return result
