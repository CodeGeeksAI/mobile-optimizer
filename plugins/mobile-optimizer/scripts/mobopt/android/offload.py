"""Offload: move photos and videos to a folder on the computer, verified.

A file leaves the phone only after a copy with the same SHA-256 exists in the
destination. A copy that is already there under another name counts.
"""

from __future__ import annotations

import hashlib
import os
import re
import shlex
import sys
import time
from collections import defaultdict
from pathlib import Path, PurePosixPath

from mobopt import plans, runlog, sessions, trash
from mobopt.android.files import (
    CATEGORY_EXTENSIONS,
    IMAGES,
    REMOVE_FILE,
    VIDEOS,
    as_folder,
    category_of,
    list_files,
    remove_paths,
)
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, NUMBER, Column, Report, Table, human_size

PLAN_KIND = "offload"
REPORT_NAME = "offload-report.tsv"
DEFAULT_ROOTS = ["/sdcard/DCIM/", "/sdcard/Pictures/", "/sdcard/Movies/"]
KINDS = {"image": {IMAGES}, "video": {VIDEOS}, "all": {IMAGES, VIDEOS}}
MEDIA_EXTENSIONS = CATEGORY_EXTENSIONS[IMAGES] | CATEGORY_EXTENSIONS[VIDEOS]
# Date in a file name: 20240131, 2024-01-31 or 2024_01_31, not part of a longer number.
NAME_DATE = re.compile(
    r"(?<!\d)(20\d{2})[-_]?(0[1-9]|1[0-2])[-_]?(0[1-9]|[12]\d|3[01])(?!\d{3})"
)
# Folders a Synology NAS keeps for its recycle bin and thumbnails.
SKIPPED_DESTINATION_FOLDERS = {"#recycle", "@eaDir", ".operator"}
PARTIAL_SUFFIX = ".part"
HASH_CHUNK_BYTES = 4 * 1024 * 1024
SHA256_HEX_LENGTH = 64
TRANSFER_TIMEOUT_SECONDS = 7200
MEGABYTE = 1024 * 1024
ALREADY_ARCHIVED = "ALREADY-ARCHIVED"
COPIED = "COPIED"
KEPT_NAME_TAKEN = "KEPT-NAME-TAKEN"
KEPT_COPY_DIFFERS = "KEPT-COPY-DIFFERS"
MISSING_ON_PHONE = "MISSING-ON-PHONE"
DELETE_FAILED_SUFFIX = "-DELETE-FAILED"


def dated(path: str, modified: int) -> tuple[str, str, str]:
    """Year, month and where the date came from: the file name, else its mtime."""
    match = NAME_DATE.search(PurePosixPath(path).name)
    if match:
        return match[1], match[2], "name"
    local = time.localtime(modified)
    return f"{local.tm_year:04d}", f"{local.tm_mon:02d}", "modified"


def media_by_size(destination: Path) -> dict[int, list[Path]]:
    """Photos and videos already in the destination, grouped by size in bytes."""
    index = defaultdict(list)
    if sessions.current():
        return index
    for folder, subfolders, names in os.walk(destination):
        subfolders[:] = [
            name
            for name in subfolders
            if name not in SKIPPED_DESTINATION_FOLDERS
            and name.casefold() != trash.FOLDER.casefold()
        ]
        for name in names:
            if name.rsplit(".", 1)[-1].lower() in MEDIA_EXTENSIONS:
                path = Path(folder, name)
                # Expiring trash is never proof of a permanent archive, even via a link.
                if not path.is_symlink() and path.is_file():
                    index[path.stat().st_size].append(path)
    return index


def require_destination(destination: str) -> Path:
    path = Path(destination).expanduser()
    if not path.is_dir():
        raise OptimizerError(f"destination folder does not exist: {path}")
    resolved = path.resolve()
    if resolved.is_relative_to(sessions.root().resolve()):
        raise OptimizerError("choose a folder outside operator session storage")
    if any(part.casefold() == trash.FOLDER.casefold() for part in resolved.parts):
        raise OptimizerError("choose an archive outside managed trash")
    return resolved


def plan(
    device,
    destination: str,
    kind: str,
    before_year: int | None,
    min_size_mb: int,
    roots: list[str],
) -> Report:
    target = require_destination(destination)
    index = media_by_size(target)
    items = []
    for root in roots:
        for file in list_files(device, as_folder(root)):
            year, month, source = dated(file.path, file.modified)
            too_recent = before_year is not None and int(year) >= before_year
            if (
                category_of(file.path) not in KINDS[kind]
                or file.size < min_size_mb * MEGABYTE
                or too_recent
            ):
                continue
            items.append(
                {
                    "path": file.path,
                    "size": file.size,
                    "modified": file.modified,
                    "year": year,
                    "month": month,
                    "date_source": source,
                }
            )
    path = plans.save_plan(
        device.serial, PLAN_KIND, {"destination": str(target), "items": items}
    )
    per_year = defaultdict(lambda: [0, 0, 0])
    for item in items:
        totals = per_year[item["year"]]
        totals[0] += 1
        totals[1] += item["size"]
        totals[2] += 1 if index.get(item["size"]) else 0
    report = Report("Offload plan")
    report.tables.append(
        Table(
            f"Files to move to {target}, by year",
            [
                Column("Year"),
                Column("Files", NUMBER),
                Column("Size", BYTES),
                Column("Same-size file already there", NUMBER),
            ],
            [[year, *per_year[year]] for year in sorted(per_year)],
        )
    )
    report.notes += [
        f"Plan file: {path}",
        f"Total: {len(items)} files, "
        f"{human_size(sum(item['size'] for item in items))}.",
        "Nothing was changed. 'Same-size' is a hint; the run compares SHA-256.",
    ]
    return report


def phone_sha256(device, path: str) -> str | None:
    output = device.shell(
        f"sha256sum {shlex.quote(path)}",
        timeout=TRANSFER_TIMEOUT_SECONDS,
        tolerate_failure=True,
    )
    digest = output.split(" ")[0].strip()
    return digest if len(digest) == SHA256_HEX_LENGTH else None


def local_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        while chunk := stream.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def find_identical(candidates: list[Path], name: str, digest: str) -> Path | None:
    same_name_first = sorted(candidates, key=lambda path: path.name != name)
    return next(
        (path for path in same_name_first if local_sha256(path) == digest), None
    )


def copy_verified(device, item: dict, target: Path, digest: str) -> bool:
    """Copy one file to `target`; keep it only when its SHA-256 matches."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + PARTIAL_SUFFIX)
    device.pull(item["path"], str(partial), timeout=TRANSFER_TIMEOUT_SECONDS)
    if local_sha256(partial) != digest:
        partial.unlink()
        return False
    partial.rename(target)
    # Set after the rename: a network share may reset the time on rename.
    os.utime(target, (item["modified"], item["modified"]))
    return True


def archive_one(
    device, item: dict, destination: Path, index: dict[int, list[Path]]
) -> tuple[str, str, bool]:
    """Make sure one file is in the destination.

    Returns the outcome, the destination path, and whether the copy is verified.
    """
    name = PurePosixPath(item["path"]).name
    digest = phone_sha256(device, item["path"])
    if digest is None:
        return MISSING_ON_PHONE, "", False
    existing = find_identical(index[item["size"]], name, digest)
    if existing:
        return ALREADY_ARCHIVED, str(existing), True
    target = destination / item["year"] / item["month"] / name
    if (
        target.is_symlink()
        or target.parent.resolve() != target.parent
        or target.exists()
    ):
        return KEPT_NAME_TAKEN, str(target), False
    if not copy_verified(device, item, target, digest):
        return KEPT_COPY_DIFFERS, str(target), False
    index[item["size"]].append(target)
    return COPIED, str(target), True


def run(device, plan_path: str, keep_on_phone: bool, confirm: bool) -> Report:
    offload_plan = plans.load_plan(plan_path, device.serial, PLAN_KIND)
    items = offload_plan["items"]
    destination = require_destination(offload_plan["destination"])
    total_bytes = sum(item["size"] for item in items)
    if not confirm:
        report = Report("Offload dry run")
        after = "kept on the phone" if keep_on_phone else "deleted from the phone"
        report.notes += [
            f"{len(items)} files, {human_size(total_bytes)}, would be copied to "
            f"{destination} unless an identical copy is already there, then {after}.",
            "Nothing was changed. Run the same command with --confirm to apply.",
        ]
        return report
    index = media_by_size(destination)
    report_path = runlog.run_directory(device.serial) / REPORT_NAME
    summary = defaultdict(lambda: [0, 0])
    with open(report_path, "a", encoding="utf-8") as lines:
        for position, item in enumerate(items, start=1):
            outcome, target, verified = archive_one(device, item, destination, index)
            if verified and not keep_on_phone:
                if remove_paths(device, [item["path"]], REMOVE_FILE):
                    outcome += DELETE_FAILED_SUFFIX
            print(outcome, item["size"], item["path"], target, sep="\t", file=lines)
            lines.flush()
            print(
                f"[{position}/{len(items)}] {outcome} {item['path']}", file=sys.stderr
            )
            summary[outcome][0] += 1
            summary[outcome][1] += item["size"]
    runlog.record(
        device.serial,
        "offload",
        f"{len(items)} files to {destination}; details in {report_path}",
        None,
    )
    report = Report("Offload result")
    report.tables.append(
        Table(
            "Outcome",
            [Column("Outcome"), Column("Files", NUMBER), Column("Size", BYTES)],
            [[outcome, *summary[outcome]] for outcome in sorted(summary)],
        )
    )
    report.notes += [
        f"Per-file report: {report_path}",
        "KEPT-* and *-DELETE-FAILED files are still on the phone.",
    ]
    return report
