"""Reports, plans and the change journal kept on the computer.

Layout: <home>/<device serial>/<run timestamp>/. Nothing is written to the
phone or to the directory the tool is started from, because these files list
personal file names and installed apps.
"""

from __future__ import annotations

import functools
import json
import os
import re
import time
from pathlib import Path

from mobopt import sessions
from mobopt.errors import OptimizerError

HOME_VARIABLE = "MOBILE_OPTIMIZER_HOME"
DEFAULT_HOME_NAME = ".mobile-optimizer"
JOURNAL_NAME = "journal.jsonl"
UNSAFE_NAME_CHARACTERS = re.compile(r"[^A-Za-z0-9._-]")


def base_home() -> Path:
    override = os.environ.get(HOME_VARIABLE)
    return Path(override) if override else Path.home() / DEFAULT_HOME_NAME


def home() -> Path:
    return sessions.recovery_home() / "work" if sessions.current() else base_home()


def journal_home() -> Path:
    return sessions.recovery_home() / "records" if sessions.current() else base_home()


def device_folder(serial: str) -> str:
    name = UNSAFE_NAME_CHARACTERS.sub("_", serial)
    if not name.strip() or name in {".", ".."} or not serial.strip():
        raise OptimizerError("choose a valid phone serial")
    return name


@functools.lru_cache(maxsize=None)
def run_directory(serial: str, *, durable: bool = False) -> Path:
    """Directory of this run for one device, created on first use."""
    device_name = device_folder(serial)
    root = journal_home() if durable else home()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    device_directory = root / device_name
    device_directory.mkdir(mode=0o700, exist_ok=True)
    directory = device_directory / time.strftime("%Y%m%d-%H%M%S")
    directory.mkdir(mode=0o700, exist_ok=True)
    return directory


def durable_directory(serial: str) -> Path:
    if sessions.current():
        return run_directory(serial, durable=True)
    return run_directory(serial)


def record(
    serial: str,
    action: str,
    detail: str,
    undo: str | None,
    *,
    outcome: str | None = None,
    selected_bytes: int | None = None,
    measured_change_bytes: int | None = None,
    recovery: bool | None = None,
    timings: dict | None = None,
    attempt: bool = False,
    app: dict | None = None,
    animation: dict | None = None,
) -> None:
    """Append one applied change to the journal.

    Structured restoration uses the recorded target instead of an undo string.
    """
    entry = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "serial": serial,
        "action": action,
        "detail": detail,
        "undo": undo,
    }
    for key, value in (
        ("outcome", outcome),
        ("selected_bytes", selected_bytes),
        ("measured_change_bytes", measured_change_bytes),
        ("recovery", recovery),
        ("timings", timings),
        ("attempt", attempt or None),
        ("app", app),
        ("animation", animation),
    ):
        if value is not None:
            entry[key] = value
    path = durable_directory(serial) / JOURNAL_NAME
    descriptor = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "a", encoding="utf-8") as journal:
        journal.write(json.dumps(entry, ensure_ascii=False) + "\n")
        journal.flush()
        os.fsync(journal.fileno())


def _reconcile(entries, include_attempts):
    """Keep the audit trail append-only, but count a plan's file only once."""
    items = {}
    measurements = {}
    attempts = {}
    latest_file = {}
    for index, entry in enumerate(entries):
        target = entry.get("app") or entry.get("animation")
        if isinstance(target, dict) and isinstance(target.get("record"), str):
            change = entry["serial"], entry["action"], target["record"]
            if entry.get("attempt"):
                attempts[change] = index
            elif change in attempts:
                entries[attempts.pop(change)] = None
            continue
        if entry.get("action") not in {"copy", "move", "trash"}:
            continue
        try:
            detail = json.loads(entry["detail"])
            plan = entry["serial"], entry["action"], detail["plan"]
            if plan in attempts:
                entries[attempts.pop(plan)] = None
            if entry.get("attempt") and "path" not in detail:
                # A pause can follow a recorded file. Attach its cumulative
                # timing to that outcome without counting a second operation.
                if include_attempts and plan not in latest_file:
                    attempts[plan] = index
                else:
                    if include_attempts and "timings" in entry:
                        latest_file[plan]["timings"] = entry["timings"]
                    entries[index] = None
                continue
            key = (*plan, detail["path"])
            previous = items.get(key)
        except (KeyError, TypeError, ValueError):
            # Older, unstructured records still stand on their own.
            continue
        if previous is not None:
            entries[previous] = None
        items[key] = index
        latest_file[plan] = entry
        # A transfer measurement is cumulative from the original start, even
        # across resumes. Only the latest observation contributes to totals.
        if "measured_change_bytes" in detail:
            prior = measurements.get(plan)
            if prior is not None and entries[prior] is not None:
                old = json.loads(entries[prior]["detail"])
                del old["measured_change_bytes"]
                entries[prior]["detail"] = json.dumps(old)
            measurements[plan] = index
    return [entry for entry in entries if entry is not None]


def read_journal(
    serial: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    *,
    include_attempts: bool = False,
) -> list[dict]:
    """Filter before returning data. A sanitized folder is not a phone identity."""
    entries = []
    folder = "*" if serial is None else device_folder(serial)
    try:
        for journal in sorted(journal_home().glob(f"{folder}/*/{JOURNAL_NAME}")):
            with open(journal, encoding="utf-8") as lines:
                for line in lines:
                    if not line.strip():
                        continue
                    entry = json.loads(line)
                    if serial is not None and entry.get("serial") != serial:
                        continue
                    entries.append(entry)
        # Apply the date filter after resolving updates from a later run.
        return [
            entry
            for entry in _reconcile(entries, include_attempts)
            if (not date_from or entry["time"][:10] >= date_from)
            and (not date_to or entry["time"][:10] <= date_to)
        ]
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise OptimizerError(
            "cannot read the local journal; check the optimizer home folder"
        ) from exc
