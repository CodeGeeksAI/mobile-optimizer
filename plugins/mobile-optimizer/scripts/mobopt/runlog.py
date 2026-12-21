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
) -> None:
    """Append one applied change to the journal.

    `undo` is the command that reverts the change, or None when it cannot be
    reverted.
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
    ):
        if value is not None:
            entry[key] = value
    path = durable_directory(serial) / JOURNAL_NAME
    descriptor = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "a", encoding="utf-8") as journal:
        journal.write(json.dumps(entry, ensure_ascii=False) + "\n")
        journal.flush()
        os.fsync(journal.fileno())


def read_journal(
    serial: str | None = None, date_from: str | None = None, date_to: str | None = None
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
                    day = entry["time"][:10]
                    if (date_from and day < date_from) or (date_to and day > date_to):
                        continue
                    entries.append(entry)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise OptimizerError(
            "cannot read the local journal; check the optimizer home folder"
        ) from exc
    return entries
