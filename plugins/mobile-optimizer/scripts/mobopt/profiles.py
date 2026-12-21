"""Local labels and last contact. ADB serials alone identify profiles."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from mobopt import runlog
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table


def saved_profiles(
    *, seen: str | None = None, rename: tuple[str, str] | None = None
) -> list[dict]:
    path = runlog.home() / "profiles.sqlite3"
    try:
        if seen is None and rename is None and not path.exists():
            return []
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute(
                "CREATE TABLE IF NOT EXISTS profiles "
                "(serial TEXT PRIMARY KEY, name TEXT NOT NULL DEFAULT '', "
                "last_seen TEXT NOT NULL)"
            )
            if seen is not None:
                # The desktop polls frequently. Write at most once per minute.
                now = datetime.now(timezone.utc).isoformat(timespec="minutes")
                db.execute(
                    "INSERT INTO profiles (serial, last_seen) VALUES (?, ?) "
                    "ON CONFLICT(serial) DO UPDATE SET last_seen=excluded.last_seen "
                    "WHERE profiles.last_seen < excluded.last_seen",
                    (seen, now),
                )
            if rename is not None:
                name, serial = rename
                changed = db.execute(
                    "UPDATE profiles SET name=? WHERE serial=?", (name, serial)
                )
                if not changed.rowcount:
                    raise OptimizerError("unknown profile; run doctor for this phone")
            return [
                dict(row)
                for row in db.execute(
                    "SELECT serial, name, last_seen FROM profiles ORDER BY serial"
                )
            ]
    except (OSError, sqlite3.Error) as exc:
        raise OptimizerError(
            "cannot access local profiles; check the optimizer home folder"
        ) from exc


def add_profiles(data: dict) -> None:
    """A local profile failure must not change the result of a phone check."""
    try:
        profiles = saved_profiles(seen=data.get("phone", {}).get("serial"))
    except OptimizerError:
        data["profile_error"] = True
    else:
        if profiles:
            data["profiles"] = profiles


def profile_report(serial: str | None, name: str | None, confirm: bool) -> Report:
    profiles = saved_profiles()
    if serial:
        profiles = [profile for profile in profiles if profile["serial"] == serial]
        if not profiles:
            raise OptimizerError("unknown profile; run doctor for this phone")
    report = Report("Phone profiles")
    if name is not None:
        name = name.strip()
        if not serial or len(name) > 64 or (name and not name.isprintable()):
            raise OptimizerError(
                "provide --serial and up to 64 printable characters for --name"
            )
        if confirm:
            updated = saved_profiles(rename=(name, serial))
            profiles = [item for item in updated if item["serial"] == serial]
            report.notes.append(
                "Name saved on this computer." if name else "Local name cleared."
            )
        else:
            action = (
                f"rename {serial} to {name}" if name else f"clear the name for {serial}"
            )
            report.notes.append(f"Dry run: {action}. Add --confirm to save.")
    report.data = {"profiles": profiles}
    report.tables.append(
        Table(
            "Saved on this computer",
            [Column("Serial"), Column("Name"), Column("Last contact (UTC)")],
            [[item["serial"], item["name"], item["last_seen"]] for item in profiles],
        )
    )
    return report
