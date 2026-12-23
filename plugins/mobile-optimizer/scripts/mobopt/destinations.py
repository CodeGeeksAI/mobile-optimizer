"""Names for existing local folders and already-mounted volumes."""

from __future__ import annotations

import json
import secrets
import unicodedata
from pathlib import Path

from mobopt import operator_archive, sessions, transfer_plan, transfer_progress, trash
from mobopt.android import transfer as android
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table
from mobopt.selection import require

CHOOSE = "choose a unique destination name or register it in transfer aliases"
USAGE = "register a name with --dest, rename an ID with --name, or forget an ID"
KINDS = {
    "computer": ("computer", "pc"),
    "network": (
        "network drive",
        "disco di rete",
        "nas",
        "network share",
        "unità di rete",
    ),
}
LABELS = {label: kind for kind, labels in KINDS.items() for label in labels}


def arguments(actions):
    command = actions.add_parser("aliases", help="inspect and manage named folders")
    change = command.add_mutually_exclusive_group()
    change.add_argument("--register", metavar="NAME")
    change.add_argument("--rename", metavar="ID")
    change.add_argument("--forget", metavar="ID")
    command.add_argument("--dest", metavar="FOLDER")
    command.add_argument("--name", metavar="NAME")
    command.add_argument(
        "--kind", choices=[*KINDS, "alias"], help="optional use for generic requests"
    )
    command.add_argument("--layout", choices=(*transfer_plan.LAYOUTS, "default"))
    command.add_argument(
        "--binding", help="folder identity from transfer layout or aliases"
    )
    command.add_argument("--template", help=operator_archive.TEMPLATE)
    command.add_argument("--confirm", action="store_true")


def registry(serial: str) -> Path:
    if sessions.current():
        return sessions.professional() / "aliases.json"
    return transfer_plan.directory(serial) / "aliases.json"


def clean(name):
    require(isinstance(name, str), CHOOSE)
    name = " ".join(unicodedata.normalize("NFC", name).split())
    require(
        1 <= len(name) <= 48
        and name[0].isalnum()
        and all(c.isalnum() or c in " _-" for c in name),
        "use a name of up to 48 letters, digits, spaces, hyphens or underscores",
    )
    return name


def read(serial):
    try:
        entries = json.loads(registry(serial).read_bytes())
    except FileNotFoundError:
        return {}
    require(isinstance(entries, dict), CHOOSE)
    for entry in entries.values():
        require(
            isinstance(entry, dict)
            and isinstance(entry.get("folder"), dict)
            and entry.get("kind", "alias") in (*KINDS, "alias"),
            CHOOSE,
        )
        clean(entry.get("name"))
    return entries


def matching(entries, name):
    key = clean(name).casefold()
    return [
        ref for ref, entry in entries.items() if clean(entry["name"]).casefold() == key
    ]


def binding(serial, alias, kind=None):
    entries = read(serial)
    matches = set(matching(entries, alias)) if alias is not None else set()
    if kind is not None:
        require(kind in KINDS, CHOOSE)
        if alias is not None:
            require(LABELS.get(clean(alias).casefold()) == kind, CHOOSE)
        # A legacy, name-only registration retains its exact spelling. Never
        # infer a kind from a path, or break a tie by availability or recency.
        require(
            all(
                entries[ref].get("kind", "alias") in (kind, "alias") for ref in matches
            ),
            CHOOSE,
        )
        matches.update(ref for ref, row in entries.items() if row.get("kind") == kind)
    require(len(matches) == 1, CHOOSE)
    (ref,) = matches
    entry = entries[ref]
    require(len(matching(entries, entry["name"])) == 1, CHOOSE)
    folder = entry["folder"]
    require("volume" in folder, transfer_plan.RECONNECT)
    result = dict(**folder, alias=alias, registration=ref, name=entry["name"])
    if entry.get("kind", "alias") != "alias":
        result["registered_kind"] = entry["kind"]
    if kind:
        result["kind"] = kind
    if sessions.current():
        result["template"] = operator_archive.template(
            entry.get("template", operator_archive.DEFAULT)
        )
    return result


def resolve(serial, alias, kind=None):
    destination = binding(serial, alias, kind)
    transfer_plan.capacity(destination)
    return destination


def check(plan, remaining):
    """Refuse stale names, registrations or storage before any transfer starts."""
    transfer_progress.phase("destination")
    destination = plan["destination"]
    if "alias" in destination:
        require(
            binding(plan["serial"], destination["alias"], destination.get("kind"))
            == destination,
            "the named destination changed; review again",
        )
    usage = transfer_plan.capacity(destination)
    ready = [item for item in remaining if item["outcome"] == "ready"]
    required = sum(item["size"] for item in ready)
    if usage.free < required and "archive" not in plan:
        # Check the exact name first, even on a full disk. Only identical
        # bytes at that path can avoid a write when search is disabled.
        root = Path(destination["path"])
        pending = {}
        for item in ready:
            outcome, target = android.inspect_target(root, destination, item)
            if outcome == "ready":
                pending[target] = item
        required = sum(item["size"] for item in pending.values())
        if usage.free < required and plan["duplicate_search"]:
            sizes = {item["size"] for item in pending.values()}
            index = android.index_files(destination, sizes)
            for item in pending.values():
                if any(
                    android.verified(destination, p, item) for p in index[item["size"]]
                ):
                    required -= item["size"]
    require(
        usage.free >= required,
        f"not enough free space for the selected files; free {required - usage.free} more bytes or select fewer files",
    )
    return usage


def inspect(serial, ref, entry, entries):
    folder, name = entry["folder"], entry["name"]
    row = dict(
        id=ref,
        name=name,
        kind=entry.get("kind", "alias"),
        destination=folder["path"],
        capacity_bytes=None,
        free_bytes=None,
        status="unavailable",
    )
    if sessions.current():
        row["template"] = entry.get("template", operator_archive.DEFAULT)
    if len(matching(entries, name)) != 1:
        row.update(status="ambiguous")
        return row
    try:
        usage = transfer_plan.capacity(folder)
        if not sessions.current() and "volume" in folder:
            layout, inherited = transfer_plan.layout_preference(serial, folder)
            row.update(
                binding=transfer_plan.layout_id(folder),
                layout=layout,
                inherited=inherited,
            )
    except (OSError, OptimizerError):
        return row
    row.update(status="ready", capacity_bytes=usage.total, free_bytes=usage.free)
    return row


def report(args):
    serial = args.serial
    entries = read(serial)
    require((args.register is None) == (args.dest is None), USAGE)
    require((args.rename is None) == (args.name is None), USAGE)
    require(not args.kind or args.register or args.rename, USAGE)
    require((args.layout is None) == (args.binding is None), USAGE)
    if args.layout is not None:
        require(not sessions.current() and (args.register or args.rename), USAGE)
    if args.template is not None:
        require(
            sessions.current() and (args.register or args.rename),
            "set a folder template when registering or editing a professional destination",
        )
        args.template = operator_archive.template(args.template)
    original = entries.copy()
    changed = False
    if args.register is not None:
        name = clean(args.register)
        require(not matching(entries, name), CHOOSE)
        require(args.dest, USAGE)
        folder = transfer_plan.identify(args.dest, mounted=True)
        require(
            trash.FOLDER.casefold()
            not in [p.casefold() for p in Path(folder["path"]).parts],
            "choose an archive outside managed trash",
        )
        entry = dict(name=name, folder=folder, kind=args.kind or "alias")
        if sessions.current():
            entry["template"] = args.template or operator_archive.DEFAULT
        entries[secrets.token_hex(16)] = entry
        changed = True
    elif args.rename is not None:
        require(args.rename in entries, CHOOSE)
        name = clean(args.name)
        require(not set(matching(entries, name)) - {args.rename}, CHOOSE)
        folder = entries[args.rename]["folder"]
        entries[args.rename] = dict(entries[args.rename], name=name)
        if args.kind:
            entries[args.rename]["kind"] = args.kind
        if args.template is not None:
            entries[args.rename]["template"] = args.template
        changed = True
    elif args.forget is not None:
        require(args.forget in entries, CHOOSE)
        del entries[args.forget]
        changed = True

    rows = [inspect(serial, ref, entry, entries) for ref, entry in entries.items()]
    if args.layout is not None:
        require(
            "volume" in folder and transfer_plan.layout_id(folder) == args.binding,
            transfer_plan.RECONNECT,
        )
        affected = [row for row in rows if row.get("binding") == args.binding]
        require(affected, transfer_plan.RECONNECT)
        layout = transfer_plan.folder_layout(serial, folder, args.layout)
        for row in affected:
            row.update(layout=layout, inherited=args.layout == "default")
    if changed and args.confirm:
        transfer_plan.write_json(registry(serial), entries)
        if args.layout is not None:
            try:
                transfer_plan.folder_layout(serial, folder, args.layout, confirm=True)
            except (OSError, OptimizerError):
                # The form saves both fields together. Restore the names on failure.
                transfer_plan.write_json(registry(serial), original)
                raise
    data = dict(serial=serial, aliases=rows, dry_run=changed and not args.confirm)
    result = Report("Named transfer destinations", data=data)
    result.tables.append(
        Table(
            "Folders",
            [
                Column("ID"),
                Column("Name"),
                Column("Kind"),
                Column("Folder"),
                Column("Layout"),
                Column("Status"),
                Column("Capacity", BYTES),
                Column("Free", BYTES),
            ],
            [
                [
                    r["id"],
                    r["name"],
                    r["kind"],
                    r["destination"],
                    r.get("layout", ""),
                    r["status"],
                    r["capacity_bytes"],
                    r["free_bytes"],
                ]
                for r in rows
            ],
        )
    )
    if sessions.current():
        result.notes.extend(
            f"{r['name']} folder template: {r['template']}" for r in rows
        )
    if data["dry_run"]:
        result.notes.append("Dry run. Add --confirm to change named folders.")
    return result
