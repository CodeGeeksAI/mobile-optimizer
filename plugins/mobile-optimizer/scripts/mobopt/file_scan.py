"""CLI adapter for one report or newline-delimited progress and final events."""

from __future__ import annotations

import json
import os
import signal
import sys
import threading
from datetime import datetime, timezone

from mobopt import combined, preview, selection
from mobopt.android import browser, file_dates, offload
from mobopt.android.adb import AdbError, select_device
from mobopt.android.alternatives import Alternatives
from mobopt.android.file_filters import (
    CATEGORIES,
    SOURCES,
    Criteria,
    MatchTotals,
    classify,
)
from mobopt.assistant import capabilities
from mobopt.errors import OptimizerError
from mobopt.render import Report, to_json, to_markdown


def arguments(commands):
    files = commands.add_parser("files", help="browse shared files without changes")
    steps = files.add_subparsers(dest="step", required=True)
    selection.arguments(steps)
    combined.arguments(steps)
    preview.arguments(steps)
    steps.add_parser(
        "filter", help="apply file criteria to a scan snapshot from JSON on stdin"
    )
    steps.add_parser(
        "archive", help="group a files scan snapshot on stdin by Offload year"
    )
    scan = steps.add_parser("scan", help="inventory shared collections")
    scan.add_argument("--date-from", help="first day, inclusive (YYYY-MM-DD)")
    scan.add_argument("--date-to", help="last day, inclusive (YYYY-MM-DD)")
    scan.add_argument("--date-basis", choices=file_dates.BASES, default="auto")
    scan.add_argument(
        "--exclude-month", type=int, help="exclude this calendar month (1–12)"
    )
    scan.add_argument("--exclude-year", type=int, help="exclude this calendar year")
    scan.add_argument(
        "--largest", type=int, help="return the N largest matches by size"
    )
    scan.add_argument("--latest", type=int, help="return the N newest matches by date")
    scan.add_argument("--source", choices=SOURCES)
    scan.add_argument("--category", choices=CATEGORIES)
    scan.add_argument(
        "--review-media",
        action="store_true",
        help="set aside images of uncertain origin before automatic selection",
    )
    scan.add_argument(
        "--extension",
        dest="extensions",
        action="append",
        default=[],
        help="case-insensitive final suffix, repeat for alternatives (pdf, zip, gpx)",
    )
    scan.add_argument("--name", default="", help="case-insensitive filename substring")
    scan.add_argument(
        "--exact-name", action="store_true", help="match the full name or stem"
    )
    scan.add_argument(
        "--min-bytes", type=int, help="inclusive minimum file size in bytes"
    )
    scan.add_argument(
        "--max-bytes", type=int, help="inclusive maximum file size in bytes"
    )
    scan.add_argument(
        "--stream", action="store_true", help="stream JSON lines with --json"
    )
    scan.add_argument(
        "--cancel-on-eof", action="store_true", help="stop a stream when stdin closes"
    )


def cancel_on_eof():
    # The desktop owns the writing end. Closing it also interrupts a blocked
    # adb read, including when the desktop exits without sending a command.
    while os.read(0, 1):
        pass
    os.kill(os.getpid(), signal.SIGINT)


def event(kind: str, data: dict):
    print(json.dumps({"event": kind, "data": data}), flush=True)


def filtered_snapshot(request: dict, expected_serial: str | None) -> Report:
    try:
        serial = request["serial"]
        if (
            not isinstance(serial, str)
            or not serial
            or (expected_serial and serial != expected_serial)
        ):
            raise OptimizerError("use the active phone's scan snapshot")
        criteria = Criteria(**request["criteria"])
        candidates = selection.exact_files(serial, request["files"])
    except (KeyError, TypeError, ValueError, UnicodeError) as exc:
        raise OptimizerError(
            "provide a valid filter request as JSON on standard input"
        ) from exc
    for entry in request["files"]:
        for key in ("captured", "downloaded"):
            if entry.get(key) is not None:
                if not file_dates.valid_day(entry[key]):
                    raise OptimizerError("use the dates from the original scan")
                candidates[entry["id"]][key] = entry[key]
                stamp = entry.get(key + "_ms")
                if stamp is not None:
                    if (
                        type(stamp) is not int
                        or not 0 < stamp < 10**15
                        or file_dates.local_day(stamp // 1000) != entry[key]
                    ):
                        raise OptimizerError(
                            "use the timestamps from the original scan"
                        )
                    candidates[entry["id"]][key + "_ms"] = stamp
    alternatives = Alternatives(criteria)
    initial = criteria.before_ranking()
    deferred = set()
    matching, uncertain = [], []
    dates = {}
    for identity, file in candidates.items():
        classified = classify(file["path"], captured=bool(file.get("captured_ms")))
        match, evidence = file_dates.evaluate(initial, file, classified)
        alternatives.consider(match, file, classified)
        if evidence:
            dates[identity] = evidence
            file["date"] = evidence
        if match == "match":
            matching.append(identity)
            if initial is not criteria and "photo" in classified["uncertain"]:
                deferred.add(identity)
        elif match == "uncertain":
            uncertain.append(identity)
    if criteria.limit:
        matching.sort(key=lambda identity: criteria.rank(candidates[identity]))
        matching = matching[: criteria.limit]
        if deferred:
            uncertain.extend(identity for identity in matching if identity in deferred)
            matching = [identity for identity in matching if identity not in deferred]
    totals = MatchTotals(criteria.extensions)
    for identity in matching:
        totals.add(candidates[identity])
    report = Report(
        "Filtered files",
        data={
            "serial": serial,
            "matching": matching,
            **totals.report(),
            "dates": dates,
            "uncertain": uncertain,
            "criteria": criteria.report(),
        },
    )
    report.notes.append(
        f"{totals.count} matches, {totals.bytes} bytes, {len(uncertain)} uncertain."
    )
    # Compare only the final matches, across all pages. The desktop supplies
    # the active serial and discards results on disconnection.
    if len(matching) > 1:
        tools = capabilities.catalog(connected=bool(expected_serial), profile=False)
        tool = tools.get("files")
        if (
            tool
            and tool["available"]
            and not tool["side_effects"]
            and "chart" in tool["views"]
        ):
            largest = max(candidates[key]["size"] for key in matching)
            if any(candidates[key]["size"] < largest for key in matching):
                report.data["comparison_max_bytes"] = largest
    alternatives.publish(report)
    return report


def filter_report(args) -> Report:
    try:
        request = json.load(sys.stdin)
        if args.step == "archive":
            return offload.archive_snapshot(request, args.serial)
        return filtered_snapshot(request, args.serial)
    except (ValueError, UnicodeError) as exc:
        raise OptimizerError(
            "provide a valid files request as JSON on standard input"
        ) from exc


def run(args) -> int:
    result = 0
    try:
        if args.stream and not args.json:
            raise OptimizerError("use --json before files scan --stream")
        if args.cancel_on_eof:
            if not args.stream:
                raise OptimizerError("use --cancel-on-eof only with --stream")
            threading.Thread(target=cancel_on_eof, daemon=True).start()
        criteria = Criteria(
            args.source,
            args.category,
            args.name,
            args.exact_name,
            args.min_bytes,
            args.max_bytes,
            args.date_from,
            args.date_to,
            args.date_basis,
            args.exclude_month,
            args.exclude_year,
            args.largest,
            args.latest,
            extensions=args.extensions,
            review_media=args.review_media,
        )
        device = select_device(args.serial)
        emit = (lambda data: event("batch", data)) if args.stream else None
        report = browser.scan(
            device, emit, criteria if criteria != Criteria() else None
        )
        report.data["measured_at"] = datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        )
    except (OptimizerError, KeyboardInterrupt) as problem:
        cancelled = isinstance(problem, KeyboardInterrupt)
        data = {
            "status": "cancelled" if cancelled else "failed",
            "serial": args.serial,
            "error": problem.code if isinstance(problem, AdbError) else "scan_stopped",
        }
        report = Report("Shared files", data=data)
        message = "scan cancelled" if cancelled else str(problem)
        print(
            f"error: {message}. Check phone access and repeat files scan.",
            file=sys.stderr,
        )
        result = 130 if cancelled else 2
    if args.json and args.stream:
        event("final", report.data)
    elif args.json or not result:
        print(to_json(report) if args.json else to_markdown(report))
    return result
