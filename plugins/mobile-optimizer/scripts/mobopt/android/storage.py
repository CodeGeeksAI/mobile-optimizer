"""Storage report: where the space went. Read-only."""

from __future__ import annotations

import time
from collections import defaultdict
from pathlib import PurePosixPath

from mobopt.android.disk import data_partition, read_diskstats
from mobopt.android.files import PhoneFile, as_folder, category_of, list_files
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
    ordered = sorted(sizes, key=lambda key: sizes[key], reverse=True)
    return [[key, counts[key], sizes[key]] for key in ordered]


def folder_of(path: str, root: str) -> str:
    """Folder a file is counted under: at most FOLDER_DEPTH levels below root."""
    parents = PurePosixPath(path).relative_to(root).parent.parts[:FOLDER_DEPTH]
    return str(PurePosixPath(root, *parents))


def largest(files: list[PhoneFile], count: int) -> list[list]:
    biggest = sorted(files, key=lambda file: file.size, reverse=True)[:count]
    return [
        [
            file.path,
            category_of(file.path),
            time.strftime("%Y-%m-%d", time.localtime(file.modified)),
            file.size,
        ]
        for file in biggest
    ]


def storage_report(device, root: str, top: int) -> Report:
    root = as_folder(root)
    total, free = data_partition(device)
    files = list_files(device, root)
    categories = read_diskstats(device).categories
    report = Report("Storage report")
    report.tables = [
        Table(
            "Overview",
            [Column("Total", BYTES), Column("Used", BYTES), Column("Free", BYTES)],
            [[total, total - free, free]],
        ),
        Table(
            "Space by kind, as Android accounts for it",
            [Column("Kind"), Column("Size", BYTES)],
            sorted(categories.items(), key=lambda item: item[1], reverse=True),
        ),
        Table(
            f"Files in {root} by type",
            [Column("Type"), Column("Files", NUMBER), Column("Size", BYTES)],
            totals_by(files, category_of),
        ),
        Table(
            f"Heaviest folders in {root}",
            [Column("Folder"), Column("Files", NUMBER), Column("Size", BYTES)],
            totals_by(files, lambda path: folder_of(path, root))[:FOLDER_ROWS],
        ),
        Table(
            f"{top} largest files in {root}",
            [Column("File"), Column("Type"), Column("Modified"), Column("Size", BYTES)],
            largest(files, top),
        ),
    ]
    report.notes.append(
        "Android refreshes the 'by kind' figures about once a day; "
        "the overview and the file tables are measured now."
    )
    return report
