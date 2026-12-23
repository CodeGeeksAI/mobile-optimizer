"""One CLI invocation's optional phase stream, independent of recovery state."""

from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from mobopt import transfer_timings

LABELS = {
    "destination": "Checking destination",
    "source": "Checking files on phone",
    "search": "Searching for duplicates",
    "copy": "Copying",
    "verify": "Verifying copy",
    "remove": "Removing original",
}


@dataclass
class Stream:
    serial: str
    plan: str | None
    structured: bool
    done: int | None = None
    count: int | None = None
    last: str | None = None

    def send(self, **data):
        event = dict(
            serial=self.serial, plan=self.plan, done=self.done, count=self.count, **data
        )
        print(json.dumps(event), file=sys.stderr, flush=True)


_current: ContextVar[Stream | None] = ContextVar("transfer_stream", default=None)


def argument(parser):
    parser.add_argument(
        "--phases", action="store_true", help="include live phase events with --json"
    )


@contextmanager
def observe(args, serial):
    # Keep existing JSON clients' stderr streams unchanged unless opted in.
    stream = None
    if args.phases or (not args.json and args.command != "delete"):
        plan = (
            args.plan
            if args.command in {"transfer", "delete"} and args.step != "plan"
            else None
        )
        stream = Stream(serial, plan, args.json)
    token = _current.set(stream)
    try:
        yield
    finally:
        _current.reset(token)


def counts(done: int, count: int):
    if stream := _current.get():
        stream.done, stream.count = done, count


def deletion_progress(done: int, count: int, name: str):
    """Report processed items, including skips. Never stream paths or file hashes."""
    if stream := _current.get():
        counts(done, count)
        stream.last = name
        if stream.structured:
            stream.send(phase=name)
        else:
            print(f"[{done}/{count}] {LABELS[name]}", file=sys.stderr, flush=True)


def phase(name: str):
    """Announce before blocking I/O. Sync and publication stay within the file."""
    transfer_timings.change(name)
    stream = _current.get()
    if not stream or name not in LABELS or name == stream.last:
        return
    stream.last = name
    if stream.structured:
        stream.send(phase=name)
    else:
        print(LABELS[name], file=sys.stderr, flush=True)


def offload_completed(position, total, outcome, path):
    counts(position, total)
    stream = _current.get()
    if stream and stream.structured:
        stream.send(outcome=outcome)
    else:
        print(f"[{position}/{total}] {outcome} {path}", file=sys.stderr, flush=True)
