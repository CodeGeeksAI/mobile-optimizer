"""Private per-phone history. Never store or replay a proposal or provider session."""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from uuid import uuid4

from mobopt import runlog
from mobopt.assistant import views
from mobopt.assistant.disclosure import BLOCKED
from mobopt.assistant.history import ask
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table


def arguments(commands):
    parser = commands.add_parser(
        "conversations", help="review local discussions or ask about saved results"
    )
    steps = parser.add_subparsers(dest="step", required=True)
    for name in ("list", "open", "delete", "append", "history", "ask"):
        step = steps.add_parser(name)
        if name in ("open", "delete", "append"):
            step.add_argument("--id", required=name != "append")
        if name == "ask":
            step.add_argument("--id", help="resolve views in this conversation only")
            step.add_argument(
                "--connected",
                action="store_true",
                help="leave live storage questions to the current view",
            )
        if name == "history":
            step.add_argument("--history", required=True, choices=["on", "off"])
        if name in ("append", "delete", "history"):
            step.add_argument("--confirm", action="store_true")


def read_text(step):
    try:
        payload = json.load(sys.stdin)
        limits = {"question": 1600}
        if step == "append":
            limits["answer"] = 64000
        if not isinstance(payload, dict):
            raise ValueError
        extra = {}
        if step == "append" and "view" in payload:
            extra["view"] = views.validate(payload.pop("view"))
        if step == "ask" and "views" in payload:
            extra["views"] = views.temporary(payload.pop("views"))
        if payload.keys() != limits.keys():
            raise ValueError
        for key, limit in limits.items():
            value = payload[key]
            if (
                not isinstance(value, str)
                or not value.strip()
                or len(value) > limit
                or any(not c.isprintable() and c not in "\r\n\t" for c in value)
            ):
                raise ValueError
        return {**payload, **extra}
    except (OSError, ValueError) as exc:
        raise OptimizerError(
            "provide only the requested text as JSON on stdin"
        ) from exc


def transaction(db, args, turn):
    serial = args.serial
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA secure_delete=ON")
    # Check history and conversation existence in the same transaction as append.
    db.execute("BEGIN IMMEDIATE")
    db.execute("CREATE TABLE IF NOT EXISTS disabled (serial TEXT PRIMARY KEY)")
    db.execute(
        "CREATE TABLE IF NOT EXISTS turns (serial TEXT NOT NULL, id TEXT NOT NULL,"
        " time TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS views (serial TEXT NOT NULL, id TEXT NOT NULL,"
        " number INTEGER NOT NULL, summary TEXT NOT NULL, snapshot TEXT NOT NULL,"
        " PRIMARY KEY(serial, id, number))"
    )
    if args.step == "history":
        if args.history == "off":
            db.execute("INSERT OR IGNORE INTO disabled VALUES (?)", (serial,))
        else:
            db.execute("DELETE FROM disabled WHERE serial=?", (serial,))
    enabled = not db.execute(
        "SELECT 1 FROM disabled WHERE serial=?", (serial,)
    ).fetchone()
    thread = getattr(args, "id", None)
    if (
        thread is not None
        and not db.execute(
            "SELECT 1 FROM turns WHERE serial=? AND id=?", (serial, thread)
        ).fetchone()
    ):
        raise OptimizerError("conversation unavailable; reopen this phone's list")
    if args.step == "ask":
        return views.lookup(db, serial, thread, turn, turn["target"])
    if args.step == "delete":
        db.execute("DELETE FROM views WHERE serial=? AND id=?", (serial, thread))
        db.execute("DELETE FROM turns WHERE serial=? AND id=?", (serial, thread))
        thread = None
    if args.step == "append":
        if not enabled:
            raise OptimizerError("conversation history is off for this phone")
        # Activity reports include coverage ratios such as (3/5).
        answer = re.sub(r"\([0-9]+/[0-9]+\)", "", turn["answer"].replace("\n", " "))
        if BLOCKED.search(turn["question"]) or BLOCKED.search(answer):
            raise OptimizerError(
                "remove credentials, paths and pasted transcripts before saving"
            )
        thread = thread or uuid4().hex
        db.execute(
            "INSERT INTO turns VALUES (?, ?, ?, ?, ?)",
            (
                serial,
                thread,
                datetime.now(timezone.utc).isoformat(),
                turn["question"],
                turn["answer"],
            ),
        )
        if "view" in turn:
            view = turn["view"]
            number = db.execute(
                "SELECT count(*) FROM turns WHERE serial=? AND id=?", (serial, thread)
            ).fetchone()[0]
            db.execute(
                "INSERT INTO views VALUES (?, ?, ?, ?, ?)",
                (
                    serial,
                    thread,
                    number,
                    json.dumps(views.summary(view, number)),
                    json.dumps(view),
                ),
            )
            db.execute(
                "DELETE FROM views WHERE serial=? AND id=? AND number NOT IN ("
                "SELECT number FROM views WHERE serial=? AND id=? ORDER BY number DESC LIMIT ?)",
                (serial, thread, serial, thread, views.MAX_VIEWS),
            )
    items = [
        dict(row)
        for row in db.execute(
            "SELECT id, max(time) AS updated, count(*) AS count FROM turns "
            "WHERE serial=? GROUP BY id ORDER BY updated DESC",
            (serial,),
        )
    ]
    turns = [
        dict(row)
        for row in db.execute(
            "SELECT time, question, answer FROM turns WHERE serial=? AND id=? ORDER BY rowid",
            (serial, thread),
        )
    ]
    for row in db.execute(
        "SELECT number, summary FROM views WHERE serial=? AND id=?", (serial, thread)
    ):
        turns[row["number"] - 1]["summary"] = json.loads(row["summary"])
    return dict(history=enabled, conversations=items, id=thread, turns=turns)


def report(args):
    if not (args.serial and args.serial.strip()) and (
        args.step != "ask" or args.connected or args.serial is not None or args.id
    ):
        raise OptimizerError("provide --serial to choose one phone")
    turn = read_text(args.step) if args.step in ("ask", "append") else None
    if args.step == "ask":
        target = views.reference(turn["question"])
        if target is None:
            return ask(args.serial, turn["question"], args.connected)
        if not args.id:
            return views.resolve(turn["question"], target, turn.get("views", []))
        turn["target"] = target
    result = Report("Local conversations")
    if not getattr(args, "confirm", True):
        result.data = {"status": "preview"}
        result.notes.append(f"Dry run: {args.step}. Add --confirm to apply locally.")
        return result
    directory = runlog.home() / "conversations"
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = directory / "history.sqlite3"
        path.touch(mode=0o600, exist_ok=True)
        with closing(sqlite3.connect(path)) as db, db:
            data = transaction(db, args, turn)
    except (OSError, sqlite3.Error, ValueError, IndexError) as exc:
        raise OptimizerError(
            "cannot access conversations; check the optimizer home folder"
        ) from exc
    if args.step == "ask":
        return data
    result.data = data
    result.notes.extend(
        [
            "History on." if data["history"] else "History off.",
            "Local controls leave activity, saved preferences and provider retention unchanged.",
        ]
    )
    result.tables.append(
        Table(
            "Saved on this computer",
            [Column("ID"), Column("Updated"), Column("Turns")],
            [
                [row["id"], row["updated"], row["count"]]
                for row in data["conversations"]
            ],
        )
    )
    if data["turns"]:
        result.tables.append(
            Table(
                "Local history. No actions approved.",
                [Column("View"), Column("Time"), Column("Question"), Column("Answer")],
                [
                    [
                        str(row.get("summary", {}).get("number", "")),
                        row["time"],
                        row["question"],
                        row["answer"],
                    ]
                    for row in data["turns"]
                ],
            )
        )
    return result
