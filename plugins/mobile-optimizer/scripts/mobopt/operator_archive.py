"""A fresh, previewed folder for each professional transfer."""

from __future__ import annotations

import hashlib
import os
import unicodedata
from datetime import date
from pathlib import Path

from mobopt import sessions, transfer_plan
from mobopt.android.system import read_properties
from mobopt.errors import OptimizerError
from mobopt.selection import require

DEFAULT = "{date}_{device}_{session}"
COLLISION = "the proposed archive folder is taken; review a new transfer"
TEMPLATE = "use {date}, {device} and {session} once each in a single folder name"


def valid_text(value):
    return all(c.isalnum() or c in " _-" for c in value)


def template(value):
    require(isinstance(value, str), TEMPLATE)
    value = unicodedata.normalize("NFC", value.strip())
    require(len(value.encode()) <= 80, TEMPLATE)
    literals = value
    for token in ("{date}", "{device}", "{session}"):
        require(value.count(token) == 1, TEMPLATE)
        literals = literals.replace(token, "")
    require(valid_text(literals), TEMPLATE)
    return value


def propose(device, destination, label):
    session = sessions.current()
    require(session, "start an operator session to use a professional folder")
    if label is None:
        model = read_properties(device, ["ro.product.model"])["ro.product.model"]
        safe = "".join(c if valid_text(c) else " " for c in model)
        label = " ".join(safe.split())[:32].strip() or "Phone"
    label = unicodedata.normalize("NFC", label.strip())
    require(
        1 <= len(label) <= 32 and valid_text(label),
        "use up to 32 letters, digits, spaces, hyphens or underscores for the label",
    )
    # Never publish the session credential or phone serial as a folder name.
    suffix = hashlib.sha256(session.encode()).hexdigest()[:16]
    name = destination["template"].format(
        date=date.today().isoformat(), device=label, session=suffix
    )
    root = Path(destination["path"])
    for number in range(1, 1001):
        path = root / (name if number == 1 else f"{name}-{number}")
        if not os.path.lexists(path):
            return dict(path=str(path), label=label)
    raise OptimizerError(COLLISION)


def create(plan):
    """Claim exactly the approved child, even if another preview raced ours."""
    root = plan["destination"]
    path = Path(plan["archive"]["path"])
    require(path.parent == transfer_plan.validate(root), transfer_plan.REVIEW)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        require(
            (info.st_dev, info.st_ino) == (root["device"], root["inode"]),
            transfer_plan.RECONNECT,
        )
        os.mkdir(path.name, mode=0o700, dir_fd=fd)
    except FileExistsError as exc:
        raise OptimizerError(COLLISION) from exc
    finally:
        os.close(fd)
    child = transfer_plan.identify(str(path), mounted=True)
    require(
        child["path"] == str(path)
        and child["device"] == root["device"]
        and child["volume"] == root["volume"],
        transfer_plan.RECONNECT,
    )
    return child
