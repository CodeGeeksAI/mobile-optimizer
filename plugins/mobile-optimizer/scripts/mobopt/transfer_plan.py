"""Private, independent transfer plans and explicitly saved destinations."""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import secrets
import shutil
import stat
import struct
import sys
import tempfile
from pathlib import Path

from mobopt import runlog, selection, sessions
from mobopt.errors import OptimizerError

REVIEW = "this plan has changed or belongs to another operation or phone; review again"
RECONNECT = "reconnect the original folder or choose a destination and review again"


def directory(serial: str) -> Path:
    return (
        sessions.recovery_home()
        / "transfers"
        / hashlib.sha256(serial.encode()).hexdigest()
    )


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


def duplicate_search(change: bool | None = None, *, confirm=False) -> bool:
    """One local preference, never inherited by a customer session."""
    if sessions.current():
        selection.require(change is None, "change duplicate search in personal mode")
        return False
    path = runlog.base_home() / "duplicate-search.json"
    if change is not None:
        if confirm:
            write_json(path, {"duplicate_search": change})
        return change
    try:
        value = json.loads(path.read_bytes())["duplicate_search"]
        if not isinstance(value, bool):
            raise ValueError
        return value
    except FileNotFoundError:
        return False
    except (ValueError, KeyError, TypeError) as exc:
        raise OptimizerError(
            "reset the invalid preference with transfer duplicate-search --set off --confirm"
        ) from exc


LAYOUTS = ("year-month", "original", "flat")


def layout_id(destination: dict) -> str:
    # Named and directly chosen folders share a preference on the same volume.
    keys = ("path", "volume", "device", "inode", "birth")
    return fingerprint({key: destination[key] for key in keys})


def read_layout(path: Path) -> str | None:
    try:
        layout = json.loads(path.read_bytes())["layout"]
        selection.require(layout in LAYOUTS, "reset folder organization")
        return layout
    except FileNotFoundError:
        return None
    except (ValueError, KeyError, TypeError) as exc:
        raise OptimizerError("reset folder organization") from exc


def default_layout(change=None, *, confirm=False):
    if sessions.current():
        selection.require(change is None, "change folder organization in personal mode")
        return "year-month"
    path = runlog.base_home() / "default-layout.json"
    if change is None:
        return read_layout(path) or "year-month"
    selection.require(change in LAYOUTS, REVIEW)
    if confirm:
        write_json(path, {"layout": change})
    return change


def layout_path(serial, destination):
    return directory(serial) / "layouts" / f"{layout_id(destination)}.json"


def layout_preference(serial, destination):
    if not sessions.current():
        saved = read_layout(layout_path(serial, destination))
        if saved:
            return saved, False
    return default_layout(), True


def folder_layout(serial, destination, change=None, *, confirm=False):
    if change is None:
        return layout_preference(serial, destination)[0]
    selection.require(
        not sessions.current(), "change folder organization in personal mode"
    )
    path = layout_path(serial, destination)
    if change == "default":
        layout = default_layout()
        if confirm:
            path.unlink(missing_ok=True)
        return layout
    selection.require(change in LAYOUTS, REVIEW)
    if confirm:
        write_json(path, {"layout": change})
    return change


def check_layout(plan):
    """A changed default requires a new review before starting a fresh job."""
    if plan.get("inherited_layout"):
        selection.require(
            folder_layout(plan["serial"], plan["destination"]) == plan["layout"],
            "folder organization changed; review again",
        )


def save(
    serial: str,
    mode: str,
    destination: dict,
    items: list[dict],
    *,
    sequence=None,
    after_transfer=None,
    archive=None,
    layout=None,
    inherited_layout=False,
):
    plan = dict(
        serial=serial,
        mode=mode,
        destination=destination,
        items=items,
        nonce=secrets.token_hex(16),
    )
    if sequence is not None:
        selection.require(selection.valid_id(sequence), REVIEW)
        plan["sequence"] = sequence
    if after_transfer is not None:
        plan["after_transfer"] = after_transfer
    if archive is not None:
        plan["archive"] = archive
    if mode in {"copy", "move"}:
        plan["duplicate_search"] = duplicate_search()
        if layout is not None:
            plan.update(layout=layout, inherited_layout=inherited_layout)
    reference = fingerprint(plan)
    write_json(directory(serial) / reference / "plan.json", plan)
    return {**plan, "plan": reference}


def load(serial: str, mode: str | tuple[str, ...], reference: str):
    selection.require(selection.valid_id(reference), REVIEW)
    try:
        path = directory(serial) / reference / "plan.json"
        plan = json.loads(path.read_bytes())
        selection.require(
            fingerprint(plan) == reference
            and plan["serial"] == serial
            and plan["mode"] in (mode if isinstance(mode, tuple) else (mode,)),
            REVIEW,
        )
        files = selection.exact_files(serial, plan["items"])
        selection.require(files and len(files) == len(plan["items"]), REVIEW)
        if plan["mode"] in {"copy", "move"}:
            # Legacy personal plans always searched. Keep their original
            # fingerprint and semantics even if today's setting differs.
            search = plan.get("duplicate_search", True)
            selection.require(isinstance(search, bool), REVIEW)
            plan["duplicate_search"] = search and not sessions.current()
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise OptimizerError(REVIEW) from exc
    return {**plan, "plan": reference}


def volume_identity(path: Path) -> str:
    """Bind a named folder to its mounted volume, without retaining mount URLs."""
    if sys.platform == "darwin":
        # sys/attr.h: ATTR_VOL_INFO | ATTR_VOL_MOUNTEDDEVICE | ATTR_VOL_UUID.
        # Network volumes may not expose a UUID, so include the mount source.
        getattrlist = ctypes.CDLL(None).getattrlist
        for volume_attrs in (0x80048000, 0x80008000):
            attrs = struct.pack("=HH5I", 5, 0, 0, volume_attrs, 0, 0, 0)
            data = ctypes.create_string_buffer(4096)
            if getattrlist(os.fsencode(path), attrs, data, len(data), 0):
                continue
            length, offset, source_length = struct.unpack_from("=IiI", data)
            selection.require(
                offset >= 8
                and source_length > 1
                and 4 + offset + source_length <= length <= len(data),
                RECONNECT,
            )
            return hashlib.sha256(data.raw[:length]).hexdigest()
        raise OptimizerError(RECONNECT)
    if hasattr(os, "statvfs"):
        return str(getattr(os.statvfs(path), "f_fsid", path.stat().st_dev))
    return str(path.stat().st_dev)


def identify(folder: str, *, mounted=False, managed_trash=False) -> dict:
    try:
        path = Path(folder).expanduser().resolve(strict=True)
        selection.require(
            not path.is_relative_to(sessions.root().resolve())
            or (managed_trash and path == sessions.recovery_home().resolve()),
            "choose a folder outside operator session storage",
        )
        info = path.stat()
        if not stat.S_ISDIR(info.st_mode):
            raise OSError
        destination = dict(
            path=str(path),
            device=info.st_dev,
            inode=info.st_ino,
            birth=getattr(info, "st_birthtime", None),
        )
        if mounted:
            destination["volume"] = volume_identity(path)
        return destination
    except (RuntimeError, ValueError, OSError) as exc:
        raise OptimizerError(RECONNECT) from exc


def validate(destination: dict) -> Path:
    path = Path(destination["path"])
    current = identify(str(path), mounted="volume" in destination, managed_trash=True)
    labels = {"alias", "registration", "name", "template", "kind", "registered_kind"}
    identity = {k: v for k, v in destination.items() if k not in labels}
    selection.require(identity == current, RECONNECT)
    return path


def capacity(destination: dict):
    path = validate(destination)
    selection.require(os.access(path, os.R_OK | os.W_OK | os.X_OK), RECONNECT)
    try:
        usage = shutil.disk_usage(path)
        selection.require(
            selection.measured(getattr(usage, "total", None))
            and usage.total > 0
            and selection.measured(getattr(usage, "free", None))
            and usage.free <= usage.total,
            "capacity unavailable; reconnect the volume and review again",
        )
        return usage
    except OSError as exc:
        raise OptimizerError(
            "capacity unavailable; reconnect the volume and review again"
        ) from exc


def available(destination: dict) -> int:
    return shutil.disk_usage(validate(destination)).free


def preference(serial: str) -> dict | None:
    try:
        return json.loads((directory(serial) / "destination.json").read_bytes())
    except FileNotFoundError:
        return None


def choose(serial: str, folder: str | None) -> dict:
    if folder:
        return identify(folder, mounted=True)
    destination = preference(serial)
    selection.require(destination, "choose a destination folder with --dest")
    path = validate(destination)
    # Older saved preferences predate volume IDs. Bind the fresh plan too.
    if "volume" not in destination:
        destination["volume"] = volume_identity(path)
    return destination


def settings(serial: str, remember: str | None, forget: bool, confirm: bool):
    path = directory(serial) / "destination.json"
    if remember:
        destination = identify(remember, mounted=True)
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
