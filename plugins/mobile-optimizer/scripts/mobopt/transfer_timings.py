"""One monotonic timer per invocation. Only cumulative durations cross runs."""

from __future__ import annotations

import json
from contextlib import contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import monotonic_ns

from mobopt import runlog, transfer_plan

PHASES = (
    "destination",
    "source",
    "search",
    "copy",
    "sync",
    "verify",
    "publish",
    "remove",
)
STAGES = ("preview_us", "execution_us")


def clean(snapshot):
    """Treat optional local measurements as untrusted, never as recovery state."""
    if not isinstance(snapshot, dict):
        return None
    result = {}
    for key in STAGES:
        values = snapshot.get(key, {})
        if not isinstance(values, dict):
            return None
        result[key] = {
            name: value
            for name, value in values.items()
            if name in PHASES and type(value) is int and 0 <= value < 2**53
        }
    return result if any(result.values()) else None


@dataclass
class Timer:
    stage: str
    totals: dict = field(default_factory=lambda: {key: {} for key in STAGES})
    current: str | None = None
    started: int = 0

    def change(self, name):
        now = monotonic_ns()
        if self.current:
            durations = self.totals[self.stage]
            durations[self.current] = (
                durations.get(self.current, 0) + (now - self.started) // 1000
            )
        self.current, self.started = name, now


_timer: ContextVar[Timer | None] = ContextVar("transfer_timer", default=None)


@contextmanager
def measure(confirmed):
    token = _timer.set(Timer("execution_us" if confirmed else "preview_us"))
    try:
        yield
    finally:
        _timer.reset(token)


def change(name=None):
    if (timer := _timer.get()) and (name is None or name in PHASES):
        timer.change(name)


def snapshot():
    change()
    if timer := _timer.get():
        return clean(timer.totals)
    return None


def restore(previous):
    """A later checkpoint supersedes earlier totals, including after a crash."""
    timer = _timer.get()
    saved = clean(previous)
    if timer and saved:
        for stage, phases in saved.items():
            totals = timer.totals[stage]
            for name, elapsed in phases.items():
                totals[name] = max(totals.get(name, 0), elapsed)


def save_review(plan):
    data = snapshot()
    if data:
        folder = transfer_plan.directory(plan["serial"]) / plan["plan"]
        # Optional timing I/O cannot invalidate an approval or a file outcome.
        with suppress(OSError):
            transfer_plan.write_json(folder / "timings.json", data)
    return data


@contextmanager
def attempt(job, confirmed):
    """Never infer work from file timestamps, wait for approval or move a cursor."""
    plan = job.plan
    try:
        restore(json.loads((job.path / "timings.json").read_bytes()))
    except (OSError, ValueError, RecursionError):
        pass
    try:
        yield
    finally:
        if not confirmed:
            save_review(plan)
        elif job.state.get("status") not in {"complete", "partial"}:
            # There may be no completed file yet. This observation is not a
            # change and must never be treated as evidence of a finished file.
            data = save_review(plan)
            if data:
                with suppress(OSError):
                    runlog.record(
                        plan["serial"],
                        plan["mode"],
                        json.dumps({"plan": plan["plan"]}),
                        None,
                        outcome="paused" if job.state else "failed",
                        timings=data,
                        attempt=True,
                    )
