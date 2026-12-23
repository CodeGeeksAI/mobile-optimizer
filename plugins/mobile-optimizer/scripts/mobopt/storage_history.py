"""Keep dated storage reports on the computer, scoped to the exact phone."""

import hashlib
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from mobopt import runlog
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table, to_json


def _directory(serial: str) -> Path:
    return (
        runlog.home() / "storage-reports" / hashlib.sha256(serial.encode()).hexdigest()
    )


def save(report: Report) -> None:
    data = report.data
    directory = _directory(data["serial"])
    stamp = datetime.fromisoformat(data["measured_at"]).strftime("%Y%m%dT%H%M%S.%fZ")
    path = directory / f"{stamp}-{uuid4().hex}.json"
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory, delete=False
        ) as temporary:
            try:
                temporary.write(to_json(report))
                temporary.flush()
                os.fsync(temporary.fileno())
                temporary.close()
                os.replace(temporary.name, path)
            finally:
                Path(temporary.name).unlink(missing_ok=True)
    except OSError as exc:
        raise OptimizerError(
            "cannot save the storage report; check the optimizer home folder"
        ) from exc


def _in_period(path: Path, start: str | None, end: str | None) -> bool:
    if start is None and end is None:
        return True
    # Saved filenames use UTC. Compare in the same local calendar as the journal.
    stamp = path.name.split("-", 1)[0]
    day = datetime.strptime(stamp, "%Y%m%dT%H%M%S.%f%z").astimezone().date().isoformat()
    return (not start or day >= start) and (not end or day <= end)


def latest(
    serial: str | None, start: str | None = None, end: str | None = None
) -> Report:
    if not serial:
        raise OptimizerError("provide --serial to open a saved storage report")
    try:
        try:
            path = max(
                (
                    entry
                    for entry in _directory(serial).iterdir()
                    if entry.suffix == ".json" and _in_period(entry, start, end)
                ),
                default=None,
            )
        except FileNotFoundError:
            path = None
        if path is None:
            return Report(
                "Saved storage report",
                notes=["Connect this phone and save its first storage measurement."],
                data={"serial": serial, "report": None},
            )
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        data = snapshot["data"]
        if data["serial"] != serial:
            raise ValueError("unexpected report identity")
        tables = [
            Table(
                table["title"],
                [Column(**column) for column in table["columns"]],
                table["rows"],
            )
            for table in snapshot["tables"]
        ]
        # Older snapshots recorded the limit only in the ranking title.
        if "top" not in data:
            data["top"] = None
            for table in tables:
                limit, _, rest = table.title.partition(" ")
                if limit.isdecimal() and rest == f"largest files in {data['root']}":
                    data["top"] = int(limit)
                    break
        return Report(
            "Saved storage report",
            tables=tables,
            notes=[
                "Saved measurement from " + data["measured_at"] + ".",
                *snapshot["notes"],
            ],
            data={"serial": serial, "report": data},
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise OptimizerError(
            "cannot read the saved storage report; check the optimizer home folder"
        ) from exc
