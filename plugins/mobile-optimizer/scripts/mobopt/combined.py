"""Resolve a transfer and a deletion against one exact selection, without adb."""

from __future__ import annotations

import json
import sys

from mobopt import selection, transfer_plan
from mobopt.android.file_filters import CATEGORIES, Criteria, classify
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table, human_size


def arguments(steps):
    command = steps.add_parser(
        "combine", help="resolve overlaps before preparing two independent plans"
    )
    command.add_argument("--mode", choices=("copy", "move"), required=True)
    command.add_argument("--delete-category", choices=CATEGORIES, required=True)


def unique_keys(pairs):
    result = dict(pairs)
    selection.require(len(result) == len(pairs), "use one choice per file")
    return result


def combine(serial, request, mode, category):
    selection.require(
        serial and serial not in {".", ".."} and serial.strip(),
        "select the original phone with --serial",
    )
    selection.require(
        isinstance(request, dict)
        and request.keys() <= {"selection", "choices"}
        and isinstance(request.get("selection"), dict)
        and request["selection"].get("serial") == serial,
        "provide this phone's exact selection and overlap choices",
    )
    current = selection.snapshot(serial, request["selection"], removal=mode == "move")
    files = current["files"]
    # Reclassify from paths. Never trust the caller's category or uncertain hints.
    criteria = Criteria(category=category)
    overlaps = {
        file["id"]: file
        for file in files
        if criteria.match(file["path"], file["size"], classify(file["path"])) == "match"
    }
    choices = request.get("choices", {})
    selection.require(
        isinstance(choices, dict)
        and choices.keys() <= overlaps.keys()
        and all(value in ("transfer", "trash", "skip") for value in choices.values()),
        "choose transfer, trash or skip only for the overlapping file IDs",
    )

    assigned = {"transfer": [], "trash": []}
    included = []
    for file in files:
        identity = file["id"]
        choice = choices.get(identity) if identity in overlaps else "transfer"
        if choice != "skip":
            included.append(file)
        if choice in assigned:
            assigned[choice].append(file)
    unresolved = len(overlaps) - len(choices)
    sequence = {}
    if not unresolved and assigned["transfer"] and assigned["trash"]:
        sequence["sequence"] = transfer_plan.fingerprint(dict(mode=mode, **assigned))

    def partition(key):
        if unresolved:
            return None
        subset = assigned[key]
        ids = {file["id"] for file in subset}
        return dict(
            serial=serial,
            files=subset,
            manual=[key for key in current["manual"] if key in ids],
            captured_ms={
                key: ms for key, ms in current["captured_ms"].items() if key in ids
            },
            excluded=current["excluded"],
            scope=current["scope"],
            previous=None,
            **sequence,
            **selection.totals(subset),
        )

    totals = selection.totals(included)
    return dict(
        serial=serial,
        mode=mode,
        conflicts=list(overlaps.values()),
        unresolved=unresolved,
        **totals,
        estimate=totals["bytes"]
        if mode == "move"
        else selection.totals(assigned["trash"])["bytes"],
        transfer_count=len(assigned["transfer"]),
        trash_count=len(assigned["trash"]),
        transfer=partition("transfer"),
        trash=partition("trash"),
    )


def report(args):
    try:
        request = json.load(sys.stdin, object_pairs_hook=unique_keys)
        data = combine(args.serial, request, args.mode, args.delete_category)
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise OptimizerError("provide a valid selection and choices as JSON") from exc
    report = Report("Combined review", data=data)
    report.notes.extend(
        [
            f"{args.serial} · {data['count']} files · {human_size(data['bytes'])}",
            f"{args.mode.title()}: {data['transfer_count']} · Local trash: {data['trash_count']} · Undecided: {data['unresolved']}",
            f"Estimated phone space to free: {human_size(data['estimate'])}.",
            "Choose transfer, trash or skip for the undecided files before planning."
            if data["unresolved"]
            else "Preview each nonempty selection separately. For both steps use delete plan --after-transfer <transfer plan ID>. Recheck and approve each step separately.",
        ]
    )
    if data["conflicts"]:
        choices = request.get("choices", {})
        report.tables.append(
            Table(
                "Overlapping files",
                [Column("ID"), Column("File"), Column("Size", BYTES), Column("Choice")],
                [
                    [i["id"], i["path"], i["size"], choices.get(i["id"], "undecided")]
                    for i in data["conflicts"]
                ],
            )
        )
    return report
