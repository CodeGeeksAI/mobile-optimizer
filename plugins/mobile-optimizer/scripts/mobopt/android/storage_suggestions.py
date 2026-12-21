"""Measure browse-only suggestions over the public Files collections."""

from datetime import datetime, timezone

from mobopt.android import browser
from mobopt.android.file_filters import Criteria
from mobopt.render import BYTES, NUMBER, Column, Report, Table

LARGE_VIDEO_BYTES = 100 * 1024**2
RULES = (
    ("screenshots", "Screenshots", Criteria(category="screenshot")),
    (
        "large-videos",
        "Large videos",
        Criteria(category="video", min_bytes=LARGE_VIDEO_BYTES),
    ),
)


def measure(device) -> Report:
    counts = dict.fromkeys((kind for kind, _, _ in RULES), 0)
    sizes = counts.copy()

    def collect(batch):
        for file in batch["files"]:
            for kind, _, criteria in RULES:
                if criteria.match(file["path"], file["size"], file) == "match":
                    counts[kind] += 1
                    sizes[kind] += file["size"]

    scan = browser.scan(device, emit=collect).data
    data = {key: scan[key] for key in ("serial", "status", "sources", "gaps")}
    data["measured_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []
    data["suggestions"] = []
    for kind, title, criteria in sorted(
        RULES, key=lambda rule: (-sizes[rule[0]], rule[0])
    ):
        if not sizes[kind]:
            continue
        data["suggestions"].append(
            {
                "kind": kind,
                "count": counts[kind],
                "bytes": sizes[kind],
                "criteria": criteria.report(),
            }
        )
        filters = f"--category {criteria.category}"
        if criteria.min_bytes is not None:
            filters += f" --min-bytes {criteria.min_bytes}"
        rows.append([title, counts[kind], sizes[kind], f"files scan {filters}"])

    report = Report("Storage suggestions", data=data)
    report.tables.append(
        Table(
            "Measured groups",
            [
                Column("Group"),
                Column("Files", NUMBER),
                Column("Occupied", BYTES),
                Column("Browse command"),
            ],
            rows,
        )
    )
    report.notes.extend(
        [
            f"Measured {data['measured_at']} ({data['status']}).",
            "Occupied bytes describe individual groups. They are not estimates of space available to recover.",
            "Searched: " + ", ".join(data["sources"]),
        ]
    )
    if data["gaps"]:
        report.notes.append("Incomplete coverage: " + ", ".join(data["gaps"]))
    return report
