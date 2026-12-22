"""Read-only inventory of public shared collections, streamed in bounded batches."""

from __future__ import annotations

import hashlib
import re
import subprocess
import threading
from collections.abc import Callable, Iterator

from mobopt import sessions
from mobopt.android import file_dates
from mobopt.android.adb import AdbError, Device, adb_executable
from mobopt.android.alternatives import Alternatives
from mobopt.android.file_filters import (
    PHOTO_EVIDENCE,
    PHOTO_NOTE,
    Criteria,
    MatchTotals,
    classify,
)
from mobopt.android.files import LIST_TIMEOUT_SECONDS, STAT_FORMAT
from mobopt.render import BYTES, Column, Report, Table, human_size

BATCH_SIZE = 200
ROOT = re.compile(r"^(/sdcard/|/storage/[0-9a-fA-F]{4}-[0-9a-fA-F]{4}/)")
EXCLUDED = {".cache", "cache", "caches", ".thumbnails", "thumbnails", ".thumbs"}
# Do not follow links or enter private trees. A newline would split a stat
# record; report the omission instead of mistaking part of a name for a row.
SCAN = f"""for root in /sdcard/ /storage/????-????/; do
    [ "$root" = '/storage/????-????/' ] && continue
    find "$root" \\( -iname cache -o -iname .cache -o -iname caches \\
        -o -iname .thumbnails -o -iname thumbnails -o -iname .thumbs \\
        -o -ipath '*/Android/data' -o -ipath '*/Android/obb' \\
        -o -ipath '*/Android/sandbox' \\) -prune -o \\
        -name '*
*' -prune -exec echo skipped \\; -o \\
        -type d -print -o -type f -exec stat -c '{STAT_FORMAT}' {{}} +
    echo "done:$?:$root"
done"""


def scan_lines(device: Device) -> Iterator[str]:
    """Drain adb incrementally, including diagnostics from unreadable folders."""
    yield from file_dates.metadata_rows(device)
    try:
        process = subprocess.Popen(
            [adb_executable(), "-s", device.serial, "shell", SCAN],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as exc:
        raise AdbError("cannot start adb; check platform-tools") from exc
    with process:
        timer = threading.Timer(LIST_TIMEOUT_SECONDS, process.kill)
        timer.start()
        # A diagnostic can arrive between a path and its newline. Merging
        # stderr into stdout would silently change that file's identity.
        assert process.stderr is not None
        diagnostics = []
        reader = threading.Thread(target=diagnostics.extend, args=(process.stderr,))
        reader.start()
        try:
            assert process.stdout is not None
            for line in process.stdout:
                try:
                    yield line.removesuffix(b"\n").decode()
                except UnicodeDecodeError:
                    yield "skipped"
            reader.join()
            for diagnostic in diagnostics:
                yield "error: " + diagnostic.decode(errors="replace").strip()
            if process.wait():
                raise AdbError("scan interrupted; reconnect the phone and retry")
        finally:
            timer.cancel()
            if process.poll() is None:
                process.kill()
            reader.join()


def public_path(path: str) -> bool:
    root = ROOT.match(path)
    if not root:
        return False
    parts = path[root.end() :].casefold().split("/")
    if any(part in EXCLUDED or part in {"", ".", ".."} for part in parts):
        return False
    return not any(
        parent == "android" and child in {"data", "obb", "sandbox"}
        for parent, child in zip(parts, parts[1:])
    )


def file_id(serial: str, path: str) -> str:
    if session := sessions.current():
        serial = f"{session}\0{serial}"
    return hashlib.sha256(f"{serial}\0{path}".encode()).hexdigest()


def collection(path: str) -> str:
    """Expose top-level collections and public app media separately."""
    root = ROOT.match(path)
    if not root:
        return "Shared storage"
    parts = path[root.end() :].rstrip("/").split("/")
    depth = 3 if parts[:2] == ["Android", "media"] else 1
    return root.group() + "/".join(parts[:depth])


def scan(
    device: Device,
    emit: Callable[[dict], None] | None = None,
    criteria: Criteria | None = None,
) -> Report:
    sources = set()
    gaps = set()
    gap_reasons = {}
    alternatives = Alternatives(criteria) if criteria else None
    seen = set()
    files = []
    uncertain = []
    uncertain_count = 0
    totals = MatchTotals(criteria.extensions if criteria else ())
    limit = criteria.limit if criteria else None
    initial = criteria.before_ranking() if criteria else None
    ranked = []
    completed = set()
    expected = {"/sdcard/"}

    def summary(status):
        data = dict(
            serial=device.serial,
            status=status,
            **totals.report(),
            sources=sorted(sources),
            gaps=sorted(gaps),
            gap_reasons=gap_reasons.copy(),
        )
        if criteria is not None:
            data.update(criteria=criteria.report(), uncertain_count=uncertain_count)
        return data

    def send_batch():
        data = {**summary("scanning"), "files": files}
        if criteria is not None:
            data["uncertain"] = uncertain
        emit(data)

    metadata = {}
    for line in scan_lines(device):
        if line.startswith("Row: "):
            file_dates.index_row(metadata, line)
            continue
        if line.startswith("done:"):
            _, _, result = line.partition(":")
            code, _, root = result.partition(":")
            if code.isdecimal() and ROOT.fullmatch(root):
                completed.add(root)
                sources.add(root)
                if code != "0":
                    gaps.add(root)
                continue
        if match := ROOT.match(line):
            expected.add(match.group())
            if ROOT.fullmatch(line) or public_path(line):
                sources.add(collection(line))
            continue
        fields = line.split("\t", 2)
        if len(fields) != 3 or not all(
            re.fullmatch(r"[0-9]{1,18}", value) for value in fields[:2]
        ):
            # Never include arbitrary adb diagnostics in results.
            _, _, diagnostic = line.removeprefix("error: ").partition(": ")
            path = diagnostic.rsplit(": ", 1)[0].strip("'")
            gap = path if public_path(path) else "Shared storage"
            gaps.add(gap)
            if diagnostic.endswith(": Permission denied"):
                gap_reasons[gap] = "permission"
            elif diagnostic.endswith(": No such file or directory"):
                gap_reasons[gap] = "missing"
            else:
                gap_reasons.setdefault(gap, "unknown")
            continue
        path = fields[2]
        root_match = ROOT.match(path)
        if not root_match:
            gaps.add("Shared storage")
            continue
        if not public_path(path) or path in seen:
            continue
        expected.add(root_match.group())
        seen.add(path)
        sources.add(collection(path.rsplit("/", 1)[0] + "/"))
        size, modified = int(fields[0]), int(fields[1])
        captured = metadata.get((path, fields[0], fields[1]))
        classified = classify(path, captured=bool(captured))
        record = dict(
            id=file_id(device.serial, path),
            path=path,
            size=size,
            modified=modified,
            **classified,
        )
        downloaded = metadata.get((path, fields[0], None))
        if captured:
            record["captured"], record["captured_ms"] = captured
        if downloaded:
            record["downloaded"], record["downloaded_ms"] = downloaded
        match = "match"
        if criteria is not None:
            match, evidence = file_dates.evaluate(initial, record, classified)
            alternatives.consider(match, record, classified)
            if match == "excluded":
                continue
            if evidence:
                record["date"] = evidence
        if match == "uncertain":
            uncertain_count += 1
            uncertain.append(record)
        elif limit:
            # Keep candidates bounded. A later batch can displace earlier matches.
            ranked.append(record)
            if len(ranked) >= 2 * limit:
                ranked = sorted(ranked, key=criteria.rank)[:limit]
        else:
            totals.add(record)
            files.append(record)
        if emit and len(files) + len(uncertain) == BATCH_SIZE:
            send_batch()
            files, uncertain = [], []

    if not expected.issubset(completed):
        raise AdbError("incomplete scan; reconnect the phone and retry")
    if limit:
        for record in sorted(ranked, key=criteria.rank)[:limit]:
            if initial is not criteria and "photo" in record["uncertain"]:
                uncertain_count += 1
                uncertain.append(record)
            else:
                files.append(record)
                totals.add(record)
            if emit and len(files) + len(uncertain) == BATCH_SIZE:
                send_batch()
                files, uncertain = [], []
    if emit and (files or uncertain):
        send_batch()
    data = summary("partial" if gaps else "complete")
    report = Report("Shared files", data=data)
    report.notes.append(
        f"{data['status'].capitalize()}: {totals.count} files, {human_size(totals.bytes)}"
    )
    for suffix, group in totals.formats.items():
        report.notes.append(
            f".{suffix}: {group['count']} files, {group['bytes']} bytes"
        )
    report.notes.append("Searched: " + ", ".join(data["sources"]))
    if gaps:
        reasons = {
            "permission": "permission denied",
            "missing": "no longer available",
            "unknown": "reason unknown",
        }
        for path in data["gaps"]:
            reason = reasons[gap_reasons.get(path, "unknown")]
            report.notes.append(f"Incomplete coverage: {path} ({reason})")
        report.notes.append(
            "Check phone access and repeat files scan, or review only the files found."
        )
    if alternatives:
        alternatives.publish(report)
    if criteria is not None:
        applied = [
            f"{name}={value}"
            for name, value in criteria.report().items()
            if value is not None and value != ""
        ]
        report.notes.append("Criteria: " + ", ".join(applied))
        if criteria.review_media or criteria.category in {
            "image",
            "photo",
            "chat-photo",
            "camera-photo",
            "photo-or-screenshot",
            "media",
            "screenshot",
        }:
            report.notes.append(PHOTO_NOTE)
        if uncertain_count:
            report.notes.append(
                f"Uncertain dates or classification: {uncertain_count} possible matches."
            )
    if criteria and (
        criteria.date_from
        or criteria.date_to
        or criteria.date_basis != "auto"
        or criteria.exclude_month
        or criteria.exclude_year
        or criteria.latest
    ):
        report.notes.append(
            "Calendar days use the computer's local time for timestamps. App dates cannot establish message receipt."
        )
    if not emit:
        data["files"] = files
        if criteria is not None:
            data["uncertain"] = uncertain
        report.tables.append(
            Table(
                "Files",
                [
                    Column("Path"),
                    Column("Size", BYTES),
                    Column("Source"),
                    Column("Categories"),
                    Column("Image evidence"),
                    Column("Date evidence"),
                ],
                [
                    [
                        item["path"],
                        item["size"],
                        item["origin"],
                        ", ".join(item["categories"]),
                        PHOTO_EVIDENCE.get(item.get("photo_evidence")),
                        date_text(item),
                    ]
                    for item in files
                ],
            )
        )
        if uncertain:
            report.tables.append(
                Table(
                    "Possible matches with uncertain dates or classification",
                    [
                        Column("Path"),
                        Column("Size", BYTES),
                        Column("Possible categories"),
                        Column("Image evidence"),
                        Column("Date evidence"),
                    ],
                    [
                        [
                            item["path"],
                            item["size"],
                            ", ".join(item["uncertain"]),
                            PHOTO_EVIDENCE.get(item.get("photo_evidence")),
                            date_text(item),
                        ]
                        for item in uncertain
                    ],
                )
            )
    return report


def date_text(item):
    evidence = item.get("date")
    if not evidence:
        return None
    return f"{evidence['day'] or 'Unknown'} ({evidence['source']})"
