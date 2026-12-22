"""Storage report: where the space went. Read-only."""

from __future__ import annotations

import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import PurePosixPath

from mobopt.android.disk import data_partition, read_android_categories
from mobopt.android.files import (
    PhoneFile,
    as_folder,
    category_of,
    require_shared_path,
    scan_files,
)
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, NUMBER, Column, Report, Table

FOLDER_DEPTH = 2
FOLDER_ROWS = 15


def totals_by(files: list[PhoneFile], key_of) -> list[list]:
    """Rows of [key, file count, total size], largest total first."""
    counts = defaultdict(int)
    sizes = defaultdict(int)
    for file in files:
        key = key_of(file.path)
        counts[key] += 1
        sizes[key] += file.size
    ordered = sorted(sizes, key=lambda key: (-sizes[key], key))
    return [[key, counts[key], sizes[key]] for key in ordered]


def folder_of(path: str, root: str) -> str:
    """Folder a file is counted under: at most FOLDER_DEPTH levels below root."""
    parents = PurePosixPath(path).relative_to(root).parent.parts[:FOLDER_DEPTH]
    return str(PurePosixPath(root, *parents))


def largest(files: list[PhoneFile], count: int) -> list[list]:
    biggest = sorted(files, key=lambda file: (-file.size, file.path))[:count]
    return [
        [
            file.path,
            category_of(file.path),
            time.strftime("%Y-%m-%d", time.gmtime(file.modified)),
            file.size,
        ]
        for file in biggest
    ]


def storage_report(
    device,
    root: str,
    top: int,
    *,
    scan: tuple[list[PhoneFile], str] | None = None,
    categories: dict[str, int] | None = None,
) -> Report:
    if top < 0:
        raise OptimizerError("choose a nonnegative number of largest files with --top")
    if any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in root):
        raise OptimizerError("choose a shared folder without control characters")
    root = require_shared_path(as_folder(root))
    files, coverage = scan if scan is not None else scan_files(device, root)
    if categories is None:
        categories = read_android_categories(device)
    android = sorted(categories.items(), key=lambda item: (-item[1], item[0]))
    total, free = data_partition(device)
    measured_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    file_types = totals_by(files, category_of)
    folders = totals_by(files, lambda path: folder_of(path, root))[:FOLDER_ROWS]
    biggest = largest(files, top)
    count = len(files) if coverage != "unavailable" else None
    size = sum(file.size for file in files) if coverage != "unavailable" else None
    report = Report(
        "Storage report",
        data={
            "serial": device.serial,
            "measured_at": measured_at,
            "root": root,
            "top": top,
            "total_bytes": total,
            "used_bytes": total - free,
            "free_bytes": free,
            "android_categories": {
                "status": "cached" if android else "unavailable",
                "rows": [{"name": name, "bytes": size} for name, size in android],
            },
            "files": {
                "status": coverage,
                "count": count,
                "bytes": size,
                "categories": [
                    {"name": name, "count": count, "bytes": size}
                    for name, count, size in file_types
                ],
                "folders": [
                    {"path": path, "count": count, "bytes": size}
                    for path, count, size in folders
                ],
                "largest": [
                    {
                        "path": path,
                        "category": category,
                        "modified": modified,
                        "bytes": size,
                    }
                    for path, category, modified, size in biggest
                ],
            },
        },
    )
    report.tables = [
        Table(
            "Overview",
            [Column("Total", BYTES), Column("Used", BYTES), Column("Free", BYTES)],
            [[total, total - free, free]],
        ),
        Table(
            "Space by kind, as Android accounts for it",
            [Column("Kind"), Column("Size", BYTES)],
            android,
        ),
        Table(
            f"Files in {root} by type",
            [Column("Type"), Column("Files", NUMBER), Column("Size", BYTES)],
            file_types,
        ),
        Table(
            f"Heaviest folders in {root}",
            [Column("Folder"), Column("Files", NUMBER), Column("Size", BYTES)],
            folders,
        ),
        Table(
            f"{top} largest files in {root}",
            [
                Column("File"),
                Column("Type"),
                Column("Modified (UTC)"),
                Column("Size", BYTES),
            ],
            biggest,
        ),
        Table(
            f"Measured files in {root}",
            [
                Column("Measured at (UTC)"),
                Column("Coverage"),
                Column("Files", NUMBER),
                Column("Size", BYTES),
            ],
            [[measured_at, coverage.capitalize(), count, size]],
        ),
    ]
    if android:
        report.notes.append(
            "Space by kind shows cached Android category estimates, refreshed about once a day. "
            "The exact age and any omitted categories are unavailable."
        )
    else:
        report.notes.append(
            "Android did not provide readable cached category estimates."
        )
    if coverage != "complete":
        report.notes.append(
            "Android could not list some or all files in the requested folder."
        )
    return report
