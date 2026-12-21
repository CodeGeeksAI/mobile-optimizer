"""Recheck one public file at a time and publish verified archives exclusively."""

from __future__ import annotations

import ctypes
import errno
import os
import shlex
import sys
import stat
import tempfile
from collections import defaultdict
from pathlib import Path, PurePosixPath

from mobopt import selection, transfer_plan, trash
from mobopt.android import files, offload
from mobopt.android.browser import public_path


def metadata(device, path: str) -> str:
    """Check all path components below the shared root, including the final file."""
    selection.require(public_path(path))
    checks = files.regular_file_condition(path)
    quoted = shlex.quote(path)
    command = (
        f"if {checks}; then "
        f"stat -c '%s:%Y:%d:%i:%Z' {quoted}; "
        f"elif [ ! -e {quoted} ]; then echo missing; else echo changed; fi"
    )
    return device.shell(command).strip()


def evidence(device, item: dict) -> dict:
    path = item["path"]
    before = metadata(device, path)
    if before == "missing":
        return dict(outcome="missing")
    fields = before.split(":")
    if len(fields) != 5 or not all(n.isdecimal() for n in fields):
        return dict(outcome="unverified")
    if (int(fields[0]), int(fields[1])) != (item["size"], item["modified"]) or (
        "identity" in item and item["identity"] != before
    ):
        return dict(outcome="changed")
    output = device.shell(
        f"sha256sum {shlex.quote(path)}",
        timeout=offload.TRANSFER_TIMEOUT_SECONDS,
    )
    digest = output.partition(" ")[0]
    if not selection.valid_id(digest):
        return dict(outcome="unverified")
    if metadata(device, path) != before or item.get("digest", digest) != digest:
        return dict(outcome="changed")
    return dict(identity=before, digest=digest, outcome="ready")


def recheck(device, items):
    """Refresh evidence without making a previously skipped item eligible."""
    return [
        {**item, **evidence(device, item)} if item["outcome"] == "ready" else item
        for item in items
    ]


def preview(device, file: dict):
    name = PurePosixPath(file["path"]).name
    if files.category_of(name) in offload.KINDS["all"]:
        year, month, _ = offload.dated(name, file["modified"])
        name = f"{year}/{month}/{name}"
    return dict(**file, target=name, **evidence(device, file))


def index_files(destination: dict, sizes: set[int]):
    by_size = defaultdict(list)
    for folder, directories, names in os.walk(transfer_plan.validate(destination)):
        base = Path(folder)
        directories[:] = [
            name
            for name in directories
            if name.casefold() != trash.FOLDER.casefold()
            and name not in offload.SKIPPED_DESTINATION_FOLDERS
            and not (base / name).is_symlink()
            and (base / name).stat().st_dev == destination["device"]
        ]
        for name in names:
            if name.startswith(".mobopt-"):
                continue
            path = base / name
            info = path.lstat()
            if stat.S_ISREG(info.st_mode) and info.st_size in sizes:
                by_size[info.st_size].append(path)
    return by_size


def verified(destination: dict, path: Path, item: dict):
    root = transfer_plan.validate(destination)
    if not path.is_relative_to(root) or path.resolve(strict=True) != path:
        return False
    info = path.lstat()
    return (
        stat.S_ISREG(info.st_mode)
        and info.st_dev == destination["device"]
        and info.st_size == item["size"]
        and offload.local_sha256(path) == item["digest"]
        and path.lstat().st_mtime_ns == info.st_mtime_ns
        and path.lstat().st_ino == info.st_ino
    )


def publish(partial: Path, target: Path):
    # A rename would overwrite a racing writer. Not every NAS supports hard links.
    try:
        os.link(partial, target)
    except OSError as exc:
        if exc.errno not in {errno.ENOTSUP, errno.EPERM, errno.ENOSYS, errno.EACCES}:
            raise
        # Never stream directly to the final name. On NAS disconnect even
        # removing a half-written target could fail and block every retry.
        libc = ctypes.CDLL(None, use_errno=True)
        source, dest = os.fsencode(partial), os.fsencode(target)
        if sys.platform == "darwin" and hasattr(libc, "renamex_np"):
            failed = libc.renamex_np(source, dest, 4)  # RENAME_EXCL
        elif sys.platform == "linux" and hasattr(libc, "renameat2"):
            # AT_FDCWD with RENAME_NOREPLACE
            failed = libc.renameat2(-100, source, -100, dest, 1)
        elif os.name == "nt":
            return partial.rename(target)
        else:
            raise
        if failed:
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error))


def archive(device, item: dict, destination: dict, index, *, on_publish=None):
    root = transfer_plan.validate(destination)
    target = root / item["target"]
    selection.require(target.is_relative_to(root) and ".." not in target.parts)
    parent = root
    for part in target.parent.relative_to(root).parts:
        parent /= part
        if parent.is_symlink() or (
            parent.exists()
            and (not parent.is_dir() or parent.stat().st_dev != destination["device"])
        ):
            return "collision", target
    if os.path.lexists(target):
        if not target.is_symlink() and verified(destination, target, item):
            return "archived", target
        return "collision", target
    for candidate in index[item["size"]]:
        if verified(destination, candidate, item):
            return "archived", candidate
    if transfer_plan.available(destination) < item["size"]:
        return "full", target
    parent = root
    for part in target.parent.relative_to(root).parts:
        parent /= part
        parent.mkdir(exist_ok=True)
        if parent.is_symlink() or parent.stat().st_dev != destination["device"]:
            return "collision", target
    with tempfile.NamedTemporaryFile(
        dir=parent, prefix=".mobopt-", delete=False
    ) as handle:
        partial = Path(handle.name)
    try:
        device.pull(
            item["path"], str(partial), timeout=offload.TRANSFER_TIMEOUT_SECONDS
        )
        with partial.open("rb") as stream:
            os.fsync(stream.fileno())
        if not verified(destination, partial, item):
            return "unverified", target
        if on_publish:
            on_publish(target)
        try:
            publish(partial, target)
        except FileExistsError:
            return "collision", target
        os.utime(target, (item["modified"], item["modified"]), follow_symlinks=False)
        if not verified(destination, target, item):
            return "unverified", target
        index[item["size"]].append(target)
        return "copied", target
    finally:
        if transfer_plan.validate(destination) == root:
            partial.unlink(missing_ok=True)


def remove_verified(device, item: dict, destination: dict, archive_path: Path):
    """Do not infer a removal from an empty adb response or an earlier copy."""
    if not selection.valid_id(item.get("digest")) or not item.get("identity"):
        return "retained"
    checked = evidence(device, item)
    if checked["outcome"] != "ready":
        return "missing" if checked["outcome"] == "missing" else "retained"
    if not verified(destination, archive_path, item):
        return "retained"
    transfer_plan.validate(destination)
    refused = files.remove_paths(
        device, [item["path"]], files.REMOVE_FILE, expected=item
    )
    return "refused" if refused else "removed"
