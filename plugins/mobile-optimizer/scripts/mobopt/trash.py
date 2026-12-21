"""Recoverable copies on the chosen volume, with immutable local records."""

from __future__ import annotations

import json
import secrets
import time
from pathlib import Path

from mobopt import selection, sessions, transfer_plan
from mobopt.errors import OptimizerError

REVIEW = "review this phone's trash again before confirming"
FOLDER = "Mobile Optimizer Trash"
INVALID = "cannot verify the trash record; inspect this phone's local history"


def location(serial: str, folder: str | None = None) -> dict:
    default = folder is None
    if folder is None:
        sessions.recovery_home().mkdir(mode=0o700, parents=True, exist_ok=True)
        folder = str(sessions.recovery_home())
    destination = transfer_plan.identify(folder, managed_trash=default)
    path = Path(destination["path"]) / FOLDER
    selection.require(
        not path.is_symlink() and (not path.exists() or path.is_dir()),
        "choose a folder with an available trash location",
    )
    return destination


def catalog(serial: str):
    return transfer_plan.directory(serial) / "trash-records"


def store(plan: dict, item: dict, path: Path) -> str:
    """Persist the original identity and verified location before any removal."""
    serial = plan["serial"]
    record = dict(
        serial=serial,
        plan=plan["plan"],
        item=item,
        destination=plan["destination"],
        stored_at=int(time.time()),
        inode=path.lstat().st_ino,
        path=str(path),
    )
    reference = transfer_plan.fingerprint(record)
    transfer_plan.write_json(catalog(serial) / f"{reference}.json", record)
    return reference


def load_record(serial: str, reference: str, *, plans=None):
    selection.require(selection.valid_id(reference), INVALID)
    try:
        record = json.loads((catalog(serial) / f"{reference}.json").read_bytes())
        selection.require(
            transfer_plan.fingerprint(record) == reference
            and record["serial"] == serial,
            INVALID,
        )
        plan_id = record["plan"]
        if plans is None:
            plans = {}
        if plan_id not in plans:
            plan = transfer_plan.load(serial, "trash", plan_id)
            plans[plan_id] = (plan["destination"], {i["id"]: i for i in plan["items"]})
        destination, items = plans[plan_id]
        item = record["item"]
        target = Path(item["target"])
        selection.require(
            record["destination"] == destination
            and items[item["id"]] == item
            and target.parts[0] == FOLDER
            and ".." not in target.parts
            and str(Path(destination["path"]) / target) == record["path"],
            INVALID,
        )
        return {**record, "id": reference}
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        raise OptimizerError(INVALID) from exc


def records(serial: str):
    plans = {}
    for path in sorted(catalog(serial).glob("*.json")):
        yield load_record(serial, path.stem, plans=plans)


def marker(record):
    return transfer_plan.directory(record["serial"]) / "purged" / record["id"]


def state(record):
    """Distinguish a known purge from a disk or copy that cannot be read."""
    from mobopt.android import transfer as android

    try:
        try:
            outcome = json.loads(marker(record).read_bytes())
            selection.require(outcome in {"expired", "emptied"}, REVIEW)
            return outcome
        except FileNotFoundError:
            pass
        transfer_plan.validate(record["destination"])
        path = Path(record["path"])
        if android.verified(record["destination"], path, record["item"]):
            return "available"
        return "corrupt"
    except FileNotFoundError:
        return "missing"
    except (OSError, OptimizerError, RuntimeError, ValueError):
        return "unavailable"


def review_once(args, data):
    """Bind the complete impact to one approval, even across concurrent clients."""
    directory = transfer_plan.directory(args.serial) / "trash-reviews"
    if not args.confirm:
        token = secrets.token_hex(32)
        transfer_plan.write_json(directory / token, transfer_plan.fingerprint(data))
        return token
    selection.require(selection.valid_id(args.review), REVIEW)
    path = directory / args.review
    try:
        fingerprint = json.loads(path.read_bytes())
        path.unlink()
    except FileNotFoundError as exc:
        raise OptimizerError(REVIEW) from exc
    selection.require(fingerprint == transfer_plan.fingerprint(data), REVIEW)
    return args.review
