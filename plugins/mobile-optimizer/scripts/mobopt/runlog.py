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

HOME_VARIABLE = "MOBILE_OPTIMIZER_HOME"
DEFAULT_HOME_NAME = ".mobile-optimizer"
JOURNAL_NAME = "journal.jsonl"
UNSAFE_NAME_CHARACTERS = re.compile(r"[^A-Za-z0-9._-]")


def home() -> Path:
    override = os.environ.get(HOME_VARIABLE)
    return Path(override) if override else Path.home() / DEFAULT_HOME_NAME


@functools.lru_cache(maxsize=None)
def run_directory(serial: str) -> Path:
    """Directory of this run for one device, created on first use."""
    device_name = UNSAFE_NAME_CHARACTERS.sub("_", serial)
    root = home()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    device_directory = root / device_name
    device_directory.mkdir(mode=0o700, exist_ok=True)
    directory = device_directory / time.strftime("%Y%m%d-%H%M%S")
    directory.mkdir(mode=0o700, exist_ok=True)
    return directory


def record(serial: str, action: str, detail: str, undo: str | None) -> None:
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
    path = run_directory(serial) / JOURNAL_NAME
    descriptor = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "a", encoding="utf-8") as journal:
        journal.write(json.dumps(entry, ensure_ascii=False) + "\n")
        journal.flush()
        os.fsync(journal.fileno())


def read_journal() -> list[dict]:
    entries = []
    for journal in sorted(home().glob(f"*/*/{JOURNAL_NAME}")):
        with open(journal, encoding="utf-8") as lines:
            entries.extend(json.loads(line) for line in lines if line.strip())
    return entries
