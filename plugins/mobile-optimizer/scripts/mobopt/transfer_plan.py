"""Private, independent transfer plans and explicitly saved destinations."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import stat
import tempfile
from pathlib import Path

from mobopt import runlog, selection
from mobopt.errors import OptimizerError

REVIEW = "this plan has changed or belongs to another operation or phone; review again"
RECONNECT = "reconnect the original folder or choose a destination and review again"


def directory(serial: str) -> Path:
    return runlog.home() / "transfers" / hashlib.sha256(serial.encode()).hexdigest()


def write_json(path: Path, data: dict):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temporary = Path(out.name)
        try:
            out.write(json.dumps(data, sort_keys=True).encode())
            out.flush()
            os.fsync(out.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def fingerprint(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def save(serial: str, mode: str, destination: dict, items: list[dict]):
    plan = dict(
        serial=serial,
        mode=mode,
        destination=destination,
        items=items,
        nonce=secrets.token_hex(16),
    )
    reference = fingerprint(plan)
    write_json(directory(serial) / reference / "plan.json", plan)
    return {**plan, "plan": reference}


def load(serial: str, mode: str, reference: str):
    selection.require(selection.valid_id(reference), REVIEW)
    try:
        path = directory(serial) / reference / "plan.json"
        plan = json.loads(path.read_bytes())
        selection.require(
            fingerprint(plan) == reference
            and plan["serial"] == serial
            and plan["mode"] == mode,
            REVIEW,
        )
        files = selection.exact_files(serial, plan["items"])
        selection.require(files and len(files) == len(plan["items"]), REVIEW)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise OptimizerError(REVIEW) from exc
    return {**plan, "plan": reference}


def identify(folder: str) -> dict:
    try:
        path = Path(folder).expanduser().resolve(strict=True)
        info = path.stat()
        if not stat.S_ISDIR(info.st_mode):
            raise OSError
        return dict(
            path=str(path),
            device=info.st_dev,
            inode=info.st_ino,
            birth=getattr(info, "st_birthtime", None),
        )
    except (RuntimeError, ValueError, OSError) as exc:
        raise OptimizerError(RECONNECT) from exc


def validate(destination: dict) -> Path:
    selection.require(destination == identify(destination["path"]), RECONNECT)
    return Path(destination["path"])


def available(destination: dict) -> int:
    return shutil.disk_usage(validate(destination)).free


def preference(serial: str) -> dict | None:
    try:
        return json.loads((directory(serial) / "destination.json").read_bytes())
    except FileNotFoundError:
        return None


def choose(serial: str, folder: str | None) -> dict:
    if folder:
        return identify(folder)
    destination = preference(serial)
    selection.require(destination, "choose a destination folder with --dest")
    validate(destination)
    return destination


def settings(serial: str, remember: str | None, forget: bool, confirm: bool):
    path = directory(serial) / "destination.json"
    if remember:
        destination = identify(remember)
        if confirm:
            write_json(path, destination)
    elif forget:
        if confirm:
            path.unlink(missing_ok=True)
        destination = None
    else:
        destination = preference(serial)
    space = None
    if destination:
        try:
            space = available(destination)
        except (OptimizerError, OSError):
            pass
    return dict(
        serial=serial,
        destination=destination and destination["path"],
        free_bytes=space,
        dry_run=bool((remember or forget) and not confirm),
    )
