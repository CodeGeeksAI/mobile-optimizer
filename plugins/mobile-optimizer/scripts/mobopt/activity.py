"""One phone's local activity, with no executable undo instructions."""

from __future__ import annotations

import json

from mobopt import runlog, transfer_timings, trash
from mobopt.android import animations, app_restore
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
    "cleared",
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
    elif outcome in {"partial", "paused"} or (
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
    records = runlog.read_journal(serial, date_from, date_to, include_attempts=True)
    # A later restoration outside the displayed period still closes a removal.
    eligible = {}
    animation = None
    if not summary_only and any(
        r["action"] in ("uninstall-profile", animations.CHANGE, animations.RESTORE)
        for r in records
    ):
        history = runlog.read_journal(serial) if date_from or date_to else records
        eligible = app_restore.candidates(history)
        animation = animations.candidate(history)
    # The latest visible file carries the cumulative breakdown for this plan.
    # An interrupted attempt can predate the first file. Never add snapshots.
    entries = []
    shown = set()
    for entry in sorted(reversed(records), key=lambda row: row["time"], reverse=True):
        row = normalize(entry, plans)
        if entry["action"] in (animations.CHANGE, animations.RESTORE):
            row["detail"] = ""
            values = entry.get("animation")
            if isinstance(values, dict):
                for key in ("current", "observed"):
                    group = values.get(key)
                    if isinstance(group, dict):
                        row[key] = {
                            k: group.get(k) if animations.valid(group.get(k)) else None
                            for k in animations.SETTINGS
                        }
                if animation and values == animation:
                    row["animation_restore"] = animation["record"]
            row["recovery"] = "animation_restore" in row
        if entry["action"] == "uninstall-profile":
            app = entry.get("app")
            if isinstance(app, dict) and isinstance(app.get("package"), str):
                row["detail"] = app["package"]
                if eligible.get(app["package"]) == app:
                    row["app_restore"] = dict(
                        package=app["package"], record=app["record"]
                    )
            if row["recovery"] and "app_restore" not in row:
                row["recovery"] = False
        if not summary_only and entry["action"] in {"copy", "move", "offload"}:
            plan = None
            if entry["action"] != "offload":
                try:
                    plan = json.loads(entry["detail"])["plan"]
                except (KeyError, TypeError, ValueError):
                    pass
            if not isinstance(plan, str) or plan not in shown:
                row["timings"] = transfer_timings.clean(entry.get("timings")) or dict(
                    preview_us={}, execution_us={}
                )
                if isinstance(plan, str):
                    shown.add(plan)
        entries.append(row)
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
    for row in entries:
        if record := row.get("animation_restore"):
            result.notes.append(
                f"Review prior animation settings with performance apply restore-animations --record {record}."
            )
        if target := row.get("app_restore"):
            result.notes.append(
                f"Check access restoration for {target['package']} with record {target['record']}."
            )
    return result
