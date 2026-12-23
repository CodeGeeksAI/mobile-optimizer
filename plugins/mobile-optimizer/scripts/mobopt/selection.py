"""Edit an exact local snapshot without talking to the phone."""

from __future__ import annotations

import json
import re
import sys

from mobopt import sessions
from mobopt.android import file_dates
from mobopt.android.browser import file_id, public_path
from mobopt.android.file_filters import classify
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table, human_size

STATUSES = {"scanning", "complete", "partial", "cancelled", "failed"}
BULK = {"select-matching", "add-matching", "narrow"}
ACTIONS = BULK | {"mark", "unmark", "clear", "undo", "show", "for-removal"}


def require(
    condition, message="use the selection result and files from this phone's scan"
):
    if not condition:
        raise OptimizerError(message)


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def measured(value):
    return type(value) is int and 0 <= value <= 2**64 - 1


def exact_files(serial, entries):
    require(isinstance(entries, list))
    sessions.bind_phone(serial)
    files = {}
    for entry in entries:
        require(isinstance(entry, dict))
        identity, path = entry.get("id"), entry.get("path")
        size, modified = entry.get("size"), entry.get("modified")
        require(
            isinstance(path, str)
            and not any(ch in path for ch in "\0\n")
            and public_path(path)
            and identity == file_id(serial, path)
            and measured(size)
            and measured(modified)
        )
        file = dict(id=identity, path=path, size=size, modified=modified)
        require(identity not in files or files[identity] == file)
        files[identity] = file
    return files


def totals(files):
    bytes_ = sum(file["size"] for file in files)
    require(measured(bytes_))
    return dict(count=len(files), bytes=bytes_)


def needs_review(snapshot):
    """Only an individual mark can include an ambiguous image in a removal."""
    manual = set(snapshot["manual"])
    uncertain = []
    for file in snapshot["files"]:
        identity = file["id"]
        if identity in manual:
            continue
        captured = identity in snapshot["captured_ms"]
        if "photo" in classify(file["path"], captured=captured)["uncertain"]:
            uncertain.append(identity)
    return uncertain


def snapshot(serial, data, *, removal=False):
    require(isinstance(data, dict))
    files = exact_files(serial, data["files"])
    excluded = data["excluded"]
    require(isinstance(excluded, list) and all(valid_id(value) for value in excluded))
    require(not files.keys() & set(excluded))
    manual = data.get("manual", [])
    require(isinstance(manual, list) and all(valid_id(value) for value in manual))
    require(set(manual) <= files.keys())
    aside = data.get("set_aside", [])
    require(isinstance(aside, list) and all(valid_id(value) for value in aside))
    require(not set(aside) & (files.keys() | set(excluded)))
    captured = data.get("captured_ms", {})
    require(isinstance(captured, dict) and captured.keys() <= files.keys())
    for stamp in captured.values():
        require(
            type(stamp) is int
            and 0 < stamp < 10**15
            and file_dates.local_day(stamp // 1000)
        )
    scope = data["scope"]
    if scope is not None:
        require(isinstance(scope, dict))
        require(
            isinstance(scope.get("status"), str)
            and scope["status"] in STATUSES
            and measured(scope.get("count"))
        )
        scope = dict(count=scope["count"], status=scope["status"])
    result = dict(
        files=list(files.values()),
        excluded=sorted(set(excluded)),
        scope=scope,
        manual=sorted(set(manual)),
        captured_ms=captured,
        set_aside=sorted(set(aside)),
    )
    if removal:
        require(
            not needs_review(result),
            "use files select with action for-removal and review uncertain images individually",
        )
    return result


def edit(request, expected_serial=None):
    """Return the new snapshot and one undo point from a structured request."""
    require(isinstance(request, dict), "provide a JSON object on standard input")
    serial = request.get("serial")
    require(isinstance(serial, str) and bool(serial.strip()) and "\0" not in serial)
    require(
        expected_serial is None or serial == expected_serial,
        "use the active phone's selection",
    )
    action = request.get("action")
    require(
        isinstance(action, str) and action in ACTIONS,
        "choose mark, unmark, select-matching, add-matching, narrow, for-removal, clear, undo or show",
    )
    supplied = request.get("selection")
    current = dict(
        files=[], excluded=[], scope=None, manual=[], captured_ms={}, set_aside=[]
    )
    previous = None
    if supplied is not None:
        require(
            isinstance(supplied, dict) and supplied.get("serial") == serial,
            "use the active phone's selection",
        )
        current = snapshot(serial, supplied)
        if supplied.get("previous") is not None:
            previous = snapshot(serial, supplied["previous"])
    candidates = exact_files(serial, request.get("files", []))
    status = request.get("scan_status")
    require(status is None or (isinstance(status, str) and status in STATUSES))
    if action in BULK:
        require(
            status not in {None, "failed", "cancelled"} and "files" in request,
            "include the matching files from an active or completed scan",
        )

    files = {file["id"]: file for file in current["files"]}
    excluded = set(current["excluded"])
    manual = set(current["manual"])
    captured = current["captured_ms"].copy()
    aside = set(current["set_aside"])
    scope = current["scope"]
    identity = request.get("id")
    if action in {"mark", "unmark"}:
        require(valid_id(identity), "specify an exact file identity")
    if action == "mark":
        require(identity in candidates, "include the file from this phone's scan")
        files[identity] = candidates[identity]
        manual.add(identity)
        excluded.discard(identity)
    elif action == "unmark" and identity in files:
        del files[identity]
        excluded.add(identity)
    elif action in {"select-matching", "add-matching"}:
        # Freeze the set reviewed at this point, even when a scan is still running.
        matches = {key: file for key, file in candidates.items() if key not in excluded}
        if action == "add-matching":
            files.update(matches)
            if not scope or scope["status"] == "complete":
                scope = dict(count=len(files), status=status)
        else:
            files = matches
            aside.clear()
            scope = dict(count=len(candidates), status=status)
    elif action == "narrow":
        files = {
            key: file for key, file in files.items() if file == candidates.get(key)
        }
    elif action == "for-removal":
        for key in needs_review(current):
            del files[key]
            aside.add(key)
    elif action == "clear":
        files.clear()
        excluded.clear()
        aside.clear()
        scope = None

    if action in {"mark", "select-matching", "add-matching"}:
        # A path is not a version. Never inherit a mark or capture timestamp
        # when a new scan supplies a replacement at a previously marked path.
        original = {file["id"]: file for file in current["files"]}
        for entry in request["files"]:
            key = entry["id"]
            if key not in files or (action == "mark" and key != identity):
                continue
            if original.get(key) != files[key] and action != "mark":
                manual.discard(key)
            captured.pop(key, None)
            stamp = entry.get("captured_ms")
            if stamp is not None:
                require(
                    type(stamp) is int
                    and 0 < stamp < 10**15
                    and file_dates.valid_day(entry.get("captured"))
                    and file_dates.local_day(stamp // 1000) == entry["captured"]
                )
                captured[key] = stamp
    updated = dict(
        files=list(files.values()),
        excluded=sorted(excluded),
        scope=scope,
        manual=sorted(manual & files.keys()),
        set_aside=sorted(aside - files.keys()),
        captured_ms={key: stamp for key, stamp in captured.items() if key in files},
    )
    if action == "undo" and previous is not None:
        updated, previous = previous, None
    elif updated != current:
        previous = current
    data = dict(serial=serial, previous=previous, **updated, **totals(updated["files"]))
    data["needs_review"] = needs_review(updated)
    if status is not None:
        data["matching"] = dict(status=status, **totals(list(candidates.values())))
    return data


def arguments(steps):
    steps.add_parser(
        "select", help="edit an exact, local file selection from JSON on stdin"
    )


def report(args) -> Report:
    try:
        data = edit(json.load(sys.stdin), args.serial)
    except (KeyError, ValueError) as exc:
        raise OptimizerError(
            "provide a valid selection request as JSON on standard input"
        ) from exc
    report = Report("File selection", data=data)
    if not args.json:
        report.tables.append(
            Table(
                "Selected files",
                [Column("Path"), Column("Size", BYTES)],
                [[file["path"], file["size"]] for file in data["files"]],
            )
        )
        report.notes.append(
            f"Selected: {data['count']} files, {human_size(data['bytes'])}"
        )
        if matching := data.get("matching"):
            report.notes.append(
                f"Matching: {matching['count']} files, {human_size(matching['bytes'])} ({matching['status']})"
            )
        if (scope := data["scope"]) and scope["status"] != "complete":
            report.notes.append(
                f"Bulk selection used {scope['count']} matches available during the scan."
            )
    return report
