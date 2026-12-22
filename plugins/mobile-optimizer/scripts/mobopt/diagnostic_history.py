"""Offline diagnostic samples. No app, file, process or device names in this store."""

from __future__ import annotations

import hashlib
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone

from mobopt import runlog
from mobopt.android.file_dates import check_dates
from mobopt.errors import OptimizerError
from mobopt.render import NUMBER, Column, Report, Table

PERIODS = (7, 30, 90)
SOURCES = {"health", "storage", "performance"}
ACTIONS = {
    "animations",
    "restore-animations",
    "trim-caches",
    "kill-background",
    "compile",
}
OUTCOMES = {"complete", "partial", "refused", "uncertain"}
FIELDS = (
    "free_bytes",
    "temperature_c",
    "available_ram_bytes",
    "cpu_percent",
    "cores",
    "sample_seconds",
)


def arguments(commands):
    parser = commands.add_parser("diagnostics", help="open local diagnostic history")
    parser.add_argument("--days", type=int, choices=PERIODS)
    parser.add_argument("--from", dest="date_from")
    parser.add_argument("--to", dest="date_to")
    parser.add_argument("--retention", type=int, help="days to keep for this phone")
    parser.add_argument("--confirm", action="store_true")


def now():
    return datetime.now(timezone.utc)


def stamp(moment):
    return moment.astimezone(timezone.utc).isoformat(timespec="microseconds")


@contextmanager
def _store(serial, retention=None):
    if not serial or not serial.strip():
        raise OptimizerError("choose a phone with --serial for diagnostic history")
    # Customer workspaces are disposable. Never write into durable recovery records.
    directory = runlog.home() / "diagnostics"
    path = directory / (hashlib.sha256(serial.encode()).hexdigest() + ".sqlite3")
    try:
        if directory.is_symlink() or path.is_symlink():
            raise OSError
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.touch(mode=0o600, exist_ok=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS samples (measured_at TEXT, source TEXT,"
                " phase TEXT, status TEXT, pair INTEGER, free_bytes INTEGER,"
                " temperature_c REAL, available_ram_bytes INTEGER, cpu_percent REAL,"
                " cores INTEGER, sample_seconds INTEGER)"
            )
            db.execute("CREATE TABLE IF NOT EXISTS policy (days INTEGER)")
            days = (db.execute("SELECT days FROM policy").fetchone() or (90,))[0]
            current = now()
            # Extending the window cannot recover already expired samples, even
            # when the policy change is the first access since they expired.
            cutoff = stamp(current - timedelta(days=min(days, retention or days)))
            db.execute("DELETE FROM samples WHERE measured_at < ?", (cutoff,))
            if retention is not None:
                db.execute("DELETE FROM policy")
                db.execute("INSERT INTO policy VALUES (?)", (retention,))
            yield db, retention or days, current
    except (OSError, sqlite3.Error, ValueError, OverflowError) as exc:
        raise OptimizerError(
            "cannot access diagnostic history; check the optimizer home folder"
        ) from exc


def save(serial, source, before, after=None, status=None):
    """Record a reading or one atomic comparison. Journaled changes stand on failure."""
    if after is None:
        if source not in SOURCES or status is not None:
            return False
        readings = [("reading", before)]
    else:
        if source not in ACTIONS or status not in OUTCOMES:
            return False
        readings = [("before", before), ("after", after)]
    try:
        with _store(serial) as (db, days, current):
            pair = None
            if after is not None:
                pair = db.execute(
                    "SELECT COALESCE(MAX(pair),0)+1 FROM samples"
                ).fetchone()[0]
            for phase, sample in readings:
                at = datetime.fromisoformat(sample["measured_at"])
                if at.tzinfo is None:
                    raise ValueError
                if at < current - timedelta(days=days):
                    continue
                values = [sample.get(key) for key in FIELDS]
                if any(v is not None and type(v) not in (int, float) for v in values):
                    raise ValueError
                db.execute(
                    "INSERT INTO samples VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (stamp(at), source, phase, status, pair, *values),
                )
    except (OptimizerError, TypeError, KeyError):
        return False
    return True


def _comparisons(samples):
    pairs = {}
    for sample in samples:
        sample["comparable_cpu"] = None
        if sample["pair"] is not None:
            pairs.setdefault(sample["pair"], []).append(sample)
    for pair in pairs.values():
        comparable = (
            len(pair) == 2
            and pair[0]["phase"] == "before"
            and pair[0]["cores"] == pair[1]["cores"]
            and pair[0]["sample_seconds"] == pair[1]["sample_seconds"]
            and all(
                s["cpu_percent"] is not None and s["cores"] and s["sample_seconds"]
                for s in pair
            )
        )
        for sample in pair:
            sample["comparable_cpu"] = bool(comparable)


def _validate_retention(days):
    if days is not None and not 1 <= days <= 3650:
        raise OptimizerError("choose between 1 and 3650 days of diagnostic history")


def history(serial, days=None, date_from=None, date_to=None, *, retention=None):
    custom = date_from is not None or date_to is not None
    if custom:
        check_dates(date_from, date_to, "auto")
        if not date_from or not date_to or days is not None:
            raise OptimizerError("choose both dates or a preset, not both")
    elif days is not None and days not in PERIODS:
        raise OptimizerError("choose 7, 30 or 90 days")
    _validate_retention(retention)
    with _store(serial, retention) as (db, keep, current):
        # Presets count inclusive local calendar days. Retention uses elapsed UTC.
        if not custom:
            today = current.astimezone().date()
            date_from = (today - timedelta(days=(days or 30) - 1)).isoformat()
            date_to = today.isoformat()
        samples = []
        for row in db.execute(
            "SELECT measured_at, source, phase, status, pair, free_bytes, temperature_c,"
            " available_ram_bytes, cpu_percent, cores, sample_seconds FROM samples"
            " WHERE measured_at <= ? ORDER BY measured_at, rowid",
            (stamp(current),),
        ):
            day = datetime.fromisoformat(row["measured_at"]).astimezone().date()
            if date_from <= day.isoformat() <= date_to:
                samples.append(dict(row))
    _comparisons(samples)
    report = Report(
        "Diagnostic history",
        data=dict(
            date_from=date_from, date_to=date_to, retention_days=keep, samples=samples
        ),
    )
    columns = [
        "UTC",
        "Source",
        "Phase",
        "Outcome",
        "Pair",
        "Free B",
        "Battery °C",
        "Available RAM B",
        "CPU %",
        "Cores",
        "Sample s",
        "Comparable CPU",
    ]
    report.tables.append(
        Table(
            f"{date_from} – {date_to} (local dates)",
            [Column(c, NUMBER) if i >= 4 else Column(c) for i, c in enumerate(columns)],
            [list(sample.values()) for sample in samples],
        )
    )
    report.notes = [
        f"Diagnostic retention: {keep} days. Only explicit checks are saved.",
        "A dash means unavailable. A missing pair member may be outside the selected dates or retention period.",
        "Compare CPU only with matching core counts and sample durations. A difference cannot establish a cause.",
    ]
    return report


def report(args):
    _validate_retention(args.retention)
    result = history(
        args.serial,
        args.days,
        args.date_from,
        args.date_to,
        retention=args.retention if args.confirm else None,
    )
    if args.retention is not None and not args.confirm:
        result.notes.append(
            f"Dry run. Keeping {args.retention} days permanently removes older diagnostics on this profile. Add --confirm to save."
        )
    return result
