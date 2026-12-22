"""Offload: move photos and videos to a folder on the computer, verified.

A file leaves the phone only after a copy with the same SHA-256 exists in the
destination. Only an opted-in plan can reuse a renamed copy.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from mobopt import (
    plans,
    runlog,
    selection,
    sessions,
    transfer_plan,
    transfer_progress,
    transfer_timings,
    trash,
)
from mobopt.android import transfer
from mobopt.android.browser import ROOT, file_id, public_path
from mobopt.android.files import IMAGES, VIDEOS, as_folder, category_of, scan_files
from mobopt.android.transfer import dated
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, NUMBER, Column, Report, Table, human_size

PLAN_KIND = "offload"
REPORT_NAME = "offload-report.tsv"
DEFAULT_ROOTS = ["/sdcard/DCIM/", "/sdcard/Pictures/", "/sdcard/Movies/"]
KINDS = {"image": {IMAGES}, "video": {VIDEOS}, "all": {IMAGES, VIDEOS}}
MEGABYTE = 1024 * 1024
ALREADY_ARCHIVED = "ALREADY-ARCHIVED"
COPIED = "COPIED"
KEPT_NAME_TAKEN = "KEPT-NAME-TAKEN"
KEPT_COPY_DIFFERS = "KEPT-COPY-DIFFERS"
MISSING_ON_PHONE = "MISSING-ON-PHONE"
DELETE_FAILED_SUFFIX = "-DELETE-FAILED"
REVIEW = "this offload plan is outdated or changed; run offload plan again"
OUTCOMES = {
    "archived": ALREADY_ARCHIVED,
    "copied": COPIED,
    "collision": KEPT_NAME_TAKEN,
    "unverified": KEPT_COPY_DIFFERS,
    "full": "KEPT-NO-SPACE",
}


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


def destination_index(destination, items, search):
    if not search:
        return None
    sizes = {item["size"] for item in items if item["outcome"] == "ready"}
    try:
        return transfer.index_files(destination, sizes) if sizes else None
    except OSError as exc:
        raise OptimizerError(
            "cannot scan the archive; check the destination and retry"
        ) from exc


def search_note(search):
    return f"Recursive duplicate search: {'on' if search else 'off'} for this plan."


def source_folders(roots):
    selection.require(isinstance(roots, list) and roots, "choose a source folder")
    folders = []
    for path in roots:
        selection.require(
            isinstance(path, str)
            and not any(ch in path for ch in "\0\r\n")
            and (ROOT.fullmatch(as_folder(path)) or public_path(path.rstrip("/"))),
            "choose a public shared-storage folder",
        )
        folders.append(as_folder(path))
    return tuple(dict.fromkeys(folders))


def eligible(file, kind, before_year, min_size_mb):
    path = file["path"]
    if (
        not public_path(path)
        or category_of(path) not in KINDS[kind]
        or file["size"] < min_size_mb * MEGABYTE
    ):
        return None
    try:
        year, month, source = dated(path, file["modified"])
    except (ValueError, OverflowError, OSError) as exc:
        raise OptimizerError("invalid modification time; repeat the scan") from exc
    if before_year is not None and int(year) >= before_year:
        return None
    return dict(file, year=year, month=month, date_source=source)


def annual_totals(items):
    totals = defaultdict(lambda: dict(count=0, bytes=0))
    for item in items:
        row = totals[item["year"]]
        row["count"] += 1
        row["bytes"] += item["size"]
    return [dict(year=y, **totals[y]) for y in sorted(totals)]


def annual_table(title, years):
    return Table(
        title,
        [Column("Year"), Column("Files", NUMBER), Column("Size", BYTES)],
        [[row["year"], row["count"], row["bytes"]] for row in years],
    )


def archive_snapshot(request, expected_serial):
    """Apply Offload rules to the completed Files inventory without rescanning."""
    error = "use the active phone's completed or partial files scan"
    selection.require(isinstance(request, dict), error)
    serial = request.get("serial")
    status = request.get("status")
    selection.require(
        isinstance(serial, str)
        and serial
        and (expected_serial is None or serial == expected_serial)
        and status in ("complete", "partial"),
        error,
    )
    roots = source_folders(request.get("roots", DEFAULT_ROOTS))
    kind = request.get("kind", "all")
    cutoff = request.get("before_year")
    minimum = request.get("min_size_mb", 0)
    selection.require(
        isinstance(kind, str)
        and kind in KINDS
        and (cutoff is None or (type(cutoff) is int and 1000 <= cutoff <= 9999))
        and selection.measured(minimum),
        "choose image, video or all, a four-digit year and nonnegative minimum size",
    )
    candidates = selection.exact_files(serial, request.get("files"))
    items = [
        item
        for file in candidates.values()
        if file["path"].startswith(roots)
        and (item := eligible(file, kind, cutoff, minimum))
    ]
    # Offload ignores capture dates. Preserve capture evidence only for the
    # independent safety check on moving images of uncertain origin.
    matched = {item["id"] for item in items}
    selected = selection.edit(
        dict(
            serial=serial,
            action="select-matching",
            files=[f for f in request["files"] if f["id"] in matched],
            scan_status=status,
        )
    )
    years = annual_totals(items)
    report = Report(
        "Archive by year",
        data=dict(selection=selected, years=years, roots=roots),
    )
    report.tables.append(annual_table("Eligible files", years))
    report.notes.append("Using dates in filenames, otherwise modification times.")
    if status == "partial":
        report.notes.append("Partial scan. Check the original scan for coverage gaps.")
    if selected["needs_review"]:
        report.notes.append("Review uncertain images individually before moving.")
    return report


@transfer_timings.measure(False)
def plan(
    device,
    destination: str,
    kind: str,
    before_year: int | None,
    min_size_mb: int,
    roots: list[str],
    layout: str | None = None,
) -> Report:
    transfer_progress.phase("destination")
    target = require_destination(destination)
    binding = transfer_plan.identify(str(target), mounted=True)
    search = transfer_plan.duplicate_search()
    organization = transfer_plan.folder_layout(device.serial, binding, layout)
    items = []
    seen = set()
    transfer_progress.phase("source")
    gaps = []
    for root in source_folders(roots):
        files, coverage = scan_files(device, root)
        if coverage != "complete":
            gaps.append(root)
        for file in files:
            if file.path in seen:
                continue
            seen.add(file.path)
            match = eligible(vars(file), kind, before_year, min_size_mb)
            if match:
                match["id"] = file_id(device.serial, file.path)
                items.append(transfer.preview(device, match, layout=organization))
    transfer_progress.counts(0, len(items))
    try:
        conflicts = transfer.collisions(binding, items)
    except OSError as exc:
        raise OptimizerError(
            "cannot check archive targets; review the destination"
        ) from exc
    for item in items:
        if item["id"] in conflicts:
            item["outcome"] = "collision"
    index = destination_index(binding, items, search)
    # Give each review its own path even when two plans share a run directory.
    review = dict(
        kind=PLAN_KIND,
        serial=device.serial,
        destination=binding,
        items=items,
        layout=organization,
        inherited_layout=layout is None and not sessions.current(),
        duplicate_search=search,
        timings=transfer_timings.snapshot(),
    )
    path = (
        runlog.run_directory(device.serial)
        / f"offload-{transfer_plan.fingerprint(review)}.json"
    )
    transfer_plan.write_json(path, review)
    years = annual_totals(items)
    table = annual_table(f"Selected files for {target}, by year", years)
    if index is not None:
        table.columns.append(Column("Same-size file already there", NUMBER))
        hints = defaultdict(int)
        for item in items:
            if index.get(item["size"]):
                hints[item["year"]] += 1
        for row in table.rows:
            row.append(hints[row[0]])
    report = Report(
        "Offload plan",
        tables=[table],
        data=dict(
            plan=str(path),
            duplicate_search=search,
            layout=organization,
            timings=review["timings"],
            years=years,
            gaps=gaps,
        ),
    )
    if gaps:
        report.notes.append("Incomplete source folders: " + ", ".join(gaps))
    report.notes += [
        f"Plan file: {path}",
        f"Folder organization: {organization}.",
        f"Total: {len(items)} files, "
        f"{human_size(sum(item['size'] for item in items))}.",
        search_note(search),
        "Nothing was changed.",
    ]
    if index is not None:
        report.notes.append(
            "Same size is only a hint. Reuse requires matching SHA-256."
        )
    skipped = sum(item["outcome"] != "ready" for item in items)
    if skipped:
        report.notes.append(f"Will skip {skipped} conflicting or unverified files.")
    return report


def archive_one(device, item, destination, index, keep_on_phone):
    planned = Path(destination["path"]) / item["target"]
    state = item["outcome"]
    if state == "collision":
        return KEPT_NAME_TAKEN, planned
    if state == "ready":
        state = transfer.evidence(device, item)["outcome"]
    if state == "missing":
        return MISSING_ON_PHONE, ""
    if state != "ready":
        return "KEPT-SOURCE-CHANGED" if state == "changed" else "KEPT-UNVERIFIED", ""
    try:
        result, target = transfer.archive(device, item, destination, index)
    except OSError:
        return "KEPT-UNVERIFIED", planned
    outcome = OUTCOMES[result]
    if not keep_on_phone and result in {"archived", "copied"}:
        try:
            removal = transfer.remove_verified(device, item, destination, target)
        except OSError:
            return "KEPT-UNVERIFIED", target
        if removal == "refused":
            outcome += DELETE_FAILED_SUFFIX
        elif removal == "missing":
            outcome = MISSING_ON_PHONE
        elif removal != "removed":
            outcome = "KEPT-UNVERIFIED"
    return outcome, target


def run(device, plan_path: str, keep_on_phone: bool, confirm: bool) -> Report:
    review = plans.load_plan(plan_path, device.serial, PLAN_KIND)
    search = review.get("duplicate_search")
    selection.require(
        isinstance(search, bool)
        and not (search and sessions.current())
        and Path(plan_path).name == f"offload-{transfer_plan.fingerprint(review)}.json",
        REVIEW,
    )
    transfer_plan.check_layout(review)
    items = review["items"]
    selection.require(
        len(selection.exact_files(device.serial, items)) == len(items), REVIEW
    )
    with transfer_timings.measure(confirm):
        transfer_timings.restore(review.get("timings"))
        return _run(device, review, keep_on_phone, confirm)


def _run(device, review, keep_on_phone, confirm):
    items = review["items"]
    search = review["duplicate_search"]
    binding = review["destination"]
    transfer_progress.counts(0, len(items))
    transfer_progress.phase("destination")
    data = dict(
        duplicate_search=search,
        keep_on_phone=keep_on_phone,
        layout=review.get("layout"),
    )
    if not confirm:
        destination = transfer_plan.validate(binding)
        data["timings"] = transfer_timings.snapshot()
        report = Report("Offload dry run", data=data)
        after = "kept on the phone" if keep_on_phone else "deleted from the phone"
        ready = [item for item in items if item["outcome"] == "ready"]
        total_bytes = sum(item["size"] for item in ready)
        report.notes += [
            search_note(search),
            f"{len(ready)} files, {human_size(total_bytes)}, would be archived in "
            f"{destination}. Verified originals would be {after}.",
            "Nothing was changed. Run the same command with --confirm to apply.",
        ]
        return report
    report_path = runlog.run_directory(device.serial) / REPORT_NAME
    summary = defaultdict(lambda: [0, 0])
    finished = False
    try:
        transfer_plan.validate(binding)
        index = destination_index(binding, items, search)
        with open(report_path, "a", encoding="utf-8") as lines:
            for position, item in enumerate(items, start=1):
                outcome, target = archive_one(
                    device, item, binding, index, keep_on_phone
                )
                transfer_timings.change()
                print(outcome, item["size"], item["path"], target, sep="\t", file=lines)
                lines.flush()
                transfer_progress.offload_completed(
                    position, len(items), outcome, item["path"]
                )
                summary[outcome][0] += 1
                summary[outcome][1] += item["size"]
        finished = True
    finally:
        data["timings"] = transfer_timings.snapshot()
        completed = sum(count for count, _ in summary.values())
        successful = sum(
            summary[outcome][0]
            for outcome in (COPIED, ALREADY_ARCHIVED)
            if outcome in summary
        )
        status = (
            "complete"
            if finished and successful == len(items)
            else "partial"
            if successful
            else "failed"
        )
        detail = f"Processed {completed} of {len(items)} files to {binding['path']}."
        if completed:
            detail += f" Details in {report_path}"
        runlog.record(
            device.serial,
            "offload",
            detail,
            None,
            outcome=status,
            timings=data["timings"],
        )
    report = Report("Offload result", data={**data, "report": str(report_path)})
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
