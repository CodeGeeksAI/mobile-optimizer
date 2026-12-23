"""Recheck one public file at a time and publish verified archives exclusively."""

from __future__ import annotations

import ctypes
import errno
import hashlib
import os
import re
import shlex
import shutil
import sys
import stat
import tempfile
import time
from collections import defaultdict
from pathlib import Path, PurePosixPath

from mobopt import selection, sessions, transfer_plan, transfer_timings, trash
from mobopt.android import files
from mobopt.android.browser import ROOT, public_path
from mobopt.transfer_progress import phase


# Date in a file name: 20240131, 2024-01-31 or 2024_01_31, not part of a longer number.
NAME_DATE = re.compile(
    r"(?<!\d)(20\d{2})[-_]?(0[1-9]|1[0-2])[-_]?(0[1-9]|[12]\d|3[01])(?!\d{3})"
)
# Folders a Synology NAS keeps for its recycle bin and thumbnails.
SKIPPED_DESTINATION_FOLDERS = {"#recycle", "@eaDir", ".operator"}
HASH_CHUNK_BYTES = 4 * 1024 * 1024
TRANSFER_TIMEOUT_SECONDS = 7200


def dated(path: str, modified: int) -> tuple[str, str, str]:
    """Year, month and where the date came from: the file name, else its mtime."""
    match = NAME_DATE.search(PurePosixPath(path).name)
    if match:
        return match[1], match[2], "name"
    local = time.localtime(modified)
    return f"{local.tm_year:04d}", f"{local.tm_mon:02d}", "modified"


def local_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        while chunk := stream.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def metadata_command(path: str) -> str:
    """Check all path components below the shared root, including the final file."""
    selection.require(public_path(path))
    checks = files.regular_file_condition(path)
    quoted = shlex.quote(path)
    return (
        f"if {checks}; then "
        f"stat -c '%s:%Y:%d:%i:%Z' {quoted}; "
        f"elif [ ! -e {quoted} ]; then echo missing; else echo changed; fi"
    )


def metadata(device, path: str) -> str:
    return device.shell(metadata_command(path)).strip()


def check_identities(device, items):
    """Reject a stale set before copying its first file, without another hash pass."""
    if items:
        phase("source")
    commands, expected = [], []
    length = 0

    def check_batch():
        actual = device.shell("\n".join(commands)).splitlines()
        selection.require(actual == expected, transfer_plan.REVIEW)

    for item in items:
        selection.require(item["outcome"] == "ready", transfer_plan.REVIEW)
        command = metadata_command(item["path"])
        # Bound each adb argument in bytes, including long UTF-8 filenames.
        size = len(command.encode()) + 1
        if commands and length + size > 4096:
            check_batch()
            commands, expected = [], []
            length = 0
        commands.append(command)
        expected.append(item["identity"])
        length += size
    if commands:
        check_batch()


def evidence(device, item: dict) -> dict:
    path = item["path"]
    phase("source")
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
        timeout=TRANSFER_TIMEOUT_SECONDS,
    )
    digest = output.partition(" ")[0]
    if not selection.valid_id(digest):
        return dict(outcome="unverified")
    if metadata(device, path) != before or item.get("digest", digest) != digest:
        return dict(outcome="changed")
    return dict(identity=before, digest=digest, outcome="ready")


def deletion_evidence(device, item: dict) -> dict:
    """Check temporary files in one adb round trip, including a second stat."""
    path = item["path"]
    if not path.lower().endswith((".tmp", ".temp")):
        return evidence(device, item)
    check = metadata_command(path)
    quoted = shlex.quote(path)
    # Only emit fixed fields. Redirect stdin to keep filenames out of hash output.
    command = f"""check_temp() {{ {check}; }}
before=$(check_temp) || exit 1
case "$before" in
    missing|changed) echo "$before" ;;
    *) hash=$(sha256sum < {quoted}) || exit 1
       after=$(check_temp) || exit 1
       printf '%s\\n' "$before" "${{hash%% *}}" "$after" ;;
esac"""
    rows = device.shell(command, timeout=TRANSFER_TIMEOUT_SECONDS).splitlines()
    if rows in (["missing"], ["changed"]):
        return dict(outcome=rows[0])
    if len(rows) != 3 or not selection.valid_id(rows[1]):
        return dict(outcome="unverified")
    before, digest, after = rows
    if not re.fullmatch(r"[0-9]+(:[0-9]+){4}", before):
        return dict(outcome="unverified")
    if (
        not before.startswith(f"{item['size']}:{item['modified']}:")
        or before != after
        or item.get("identity", before) != before
        or item.get("digest", digest) != digest
    ):
        return dict(outcome="changed")
    return dict(identity=before, digest=digest, outcome="ready")


def recheck(device, items):
    """Refresh evidence without making a previously skipped item eligible."""
    return [
        {**item, **evidence(device, item)} if item["outcome"] == "ready" else item
        for item in items
    ]


def preview(device, file: dict, *, preserve_paths=False, layout="year-month"):
    path = file["path"]
    selection.require(public_path(path) and layout in transfer_plan.LAYOUTS)
    if preserve_paths:
        return dict(**file, target=file["path"].lstrip("/"), **evidence(device, file))
    name = PurePosixPath(path).name
    if layout == "original":
        name = ROOT.sub("", path, count=1)
    elif layout == "year-month" and files.category_of(name) in {
        files.IMAGES,
        files.VIDEOS,
    }:
        year, month, _ = dated(name, file["modified"])
        name = f"{year}/{month}/{name}"
    relative = Path(name)
    selection.require(
        not relative.anchor and ".." not in relative.parts and relative.parts,
        transfer_plan.REVIEW,
    )
    selection.require(
        all(part.casefold() != trash.FOLDER.casefold() for part in relative.parts),
        "choose a layout outside managed trash",
    )
    return dict(**file, target=name, **evidence(device, file))


def index_files(destination: dict, sizes: set[int]):
    by_size = defaultdict(list)
    if sessions.current():
        # A previous customer's archive must never count as a verified copy.
        return by_size
    phase("search")
    for folder, directories, names in os.walk(transfer_plan.validate(destination)):
        base = Path(folder)
        directories[:] = [
            name
            for name in directories
            if name.casefold() != trash.FOLDER.casefold()
            and name not in SKIPPED_DESTINATION_FOLDERS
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
    phase("verify")
    # Some SMB servers report a provisional modification time after utime.
    # Retry a timestamp-only change once, including a fresh full digest.
    for _ in range(2):
        root = transfer_plan.validate(destination)
        if not path.is_relative_to(root) or path.resolve(strict=True) != path:
            return False
        info = path.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_dev != destination["device"]
            or info.st_size != item["size"]
            or local_sha256(path) != item["digest"]
        ):
            return False
        after = path.lstat()
        if not os.path.samestat(info, after) or info.st_size != after.st_size:
            return False
        if after.st_mtime_ns == info.st_mtime_ns:
            return True
    return False


def publish(partial: Path, target: Path):
    # A rename would overwrite a racing writer. Not every NAS supports hard links.
    try:
        os.link(partial, target)
    except OSError as exc:
        if exc.errno not in {errno.ENOTSUP, errno.EPERM, errno.ENOSYS, errno.EACCES}:
            raise
        # Prefer an atomic publication when the mounted volume supports it.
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
            if error not in {errno.ENOTSUP, errno.ENOSYS}:
                raise OSError(error, os.strerror(error))

            # Some SMB mounts reject links and exclusive renames. Only an
            # exclusive create may claim the final name. Leave an interrupted
            # target for review rather than risk unlinking a replacement.
            def private_file(path, flags):
                return os.open(path, flags, 0o600)

            with (
                partial.open("rb") as source_file,
                open(target, "xb", opener=private_file) as output,
            ):
                shutil.copyfileobj(source_file, output, length=1024 * 1024)
                phase("sync")
                output.flush()
                os.fsync(output.fileno())
                phase("publish")


def inspect_target(root, destination, item, *, publishing=None):
    """Inspect an existing target without creating any of its parents."""
    phase("destination")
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
        if sessions.current() and publishing != str(target):
            return "collision", target
        if not target.is_symlink() and verified(destination, target, item):
            return "archived", target
        return "collision", target
    return "ready", target


def collisions(destination, items):
    """Include conflicts between two selected files mapped to the same name."""
    phase("destination")
    root = transfer_plan.validate(destination)
    targets = defaultdict(list)
    conflicts = set()
    for item in items:
        if item["outcome"] != "ready":
            continue
        outcome, target = inspect_target(root, destination, item)
        if outcome == "collision":
            conflicts.add(item["id"])
        targets[target].append(item)
    for target, group in targets.items():
        if len({item["digest"] for item in group}) > 1:
            conflicts.update(item["id"] for item in group)
        # One file cannot also be a directory for another selected file.
        for parent in target.parents:
            if parent == root:
                break
            if parent in targets:
                conflicts.update(item["id"] for item in group)
                conflicts.update(item["id"] for item in targets[parent])
    return conflicts


def archive(
    device, item: dict, destination: dict, index, *, on_publish=None, publishing=None
):
    phase("destination")
    root = transfer_plan.validate(destination)
    outcome, target = inspect_target(root, destination, item, publishing=publishing)
    if outcome != "ready":
        return outcome, target
    if index is not None:
        for candidate in index[item["size"]]:
            if verified(destination, candidate, item):
                # Another writer may have claimed the planned name while
                # the renamed candidate was being hashed.
                outcome, target = inspect_target(root, destination, item)
                if outcome != "ready":
                    return outcome, target
                return "archived", candidate
    phase("destination")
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
        phase("copy")
        device.pull(item["path"], str(partial), timeout=TRANSFER_TIMEOUT_SECONDS)
        phase("sync")
        with partial.open("rb") as stream:
            os.fsync(stream.fileno())
        if not verified(destination, partial, item):
            return "unverified", target
        if on_publish:
            transfer_timings.change()
            on_publish(target)
        try:
            phase("publish")
            publish(partial, target)
        except FileExistsError:
            return "collision", target
        os.utime(target, (item["modified"], item["modified"]), follow_symlinks=False)
        if not verified(destination, target, item):
            return "unverified", target
        if index is not None and not sessions.current():
            index[item["size"]].append(target)
        return "copied", target
    finally:
        transfer_timings.change("destination")
        if transfer_plan.validate(destination) == root:
            partial.unlink(missing_ok=True)


def remove_verified(
    device, item: dict, destination: dict, archive_path: Path, *, stopping=None
):
    """Do not infer a removal from an empty adb response or an earlier copy."""
    if not selection.valid_id(item.get("digest")) or not item.get("identity"):
        return "retained"
    checked = evidence(device, item)
    if checked["outcome"] != "ready":
        return "missing" if checked["outcome"] == "missing" else "retained"
    if not verified(destination, archive_path, item):
        return "retained"
    root = transfer_plan.validate(destination)
    if archive_path != root / item["target"]:
        # A resumed removal can follow a much earlier renamed match.
        if inspect_target(root, destination, item)[0] == "collision":
            return "retained"
    if (stopping or sessions.stopping)():
        return "retained"
    phase("remove")
    refused = files.remove_paths(
        device, [item["path"]], files.REMOVE_FILE, expected=item
    )
    return "refused" if refused else "removed"
