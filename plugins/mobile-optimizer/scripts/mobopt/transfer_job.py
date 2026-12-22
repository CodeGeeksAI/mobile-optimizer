"""Private per-plan progress, independent of the destination and Android."""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from pathlib import Path

from mobopt import (
    operator_archive,
    runlog,
    selection,
    sessions,
    transfer_plan,
    transfer_timings,
)
from mobopt.android import transfer as android
from mobopt.errors import OptimizerError

RECHECK = "a completed copy changed or is unavailable; check the original storage and review again"


@contextmanager
def plan_lock(plan: dict):
    """Hold an OS lock only during execution. Process exit releases it."""
    path = transfer_plan.directory(plan["serial"]) / plan["plan"]
    with file_lock(path / "plan.json"):
        yield


@contextmanager
def file_lock(path: Path):
    with path.open("rb") as source:
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(source.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(source, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise OptimizerError("wait for the current transfer to finish") from exc
        yield


@contextmanager
def locked(plan: dict):
    with plan_lock(plan):
        yield Job(plan)


def _checkpoint(path, data):
    transfer_plan.write_json(
        path, {**data, "checksum": transfer_plan.fingerprint(data)}
    )


def _read_checkpoint(path):
    data = json.loads(path.read_bytes())
    selection.require(isinstance(data, dict), transfer_plan.REVIEW)
    checksum = data.pop("checksum", None)
    selection.require(checksum == transfer_plan.fingerprint(data), transfer_plan.REVIEW)
    return data


class Job:
    def __init__(self, plan: dict):
        self.plan = plan
        self.path = transfer_plan.directory(plan["serial"]) / plan["plan"]
        self.header = self.path / "job.json"
        self.stop_file = self.path / "stop"
        self.state = _read_checkpoint(self.header) if self.header.exists() else {}
        if self.state:
            selection.require(
                self.state["plan"] == plan["plan"]
                and self.state["mode"] == plan["mode"]
                and selection.measured(self.state["done"])
                and self.state["done"] <= len(plan["items"]),
                transfer_plan.REVIEW,
            )

    def stopping(self):
        return sessions.stopping() or self.stop_file.exists()

    @property
    def destination(self):
        if "archive" not in self.plan:
            return self.plan["destination"]
        child = self.state["archive"]
        selection.require(
            child["path"] == self.plan["archive"]["path"], transfer_plan.REVIEW
        )
        return child

    def save(self, **changes):
        self.state.update(changes)
        _checkpoint(self.header, self.state)

    def start(self, before):
        if "archive" in self.plan:
            self.state["archive"] = operator_archive.create(self.plan)
        self.save(
            plan=self.plan["plan"],
            mode=self.plan["mode"],
            before=before,
            done=0,
            status="paused",
            current=None,
        )

    def check(self, resume: bool):
        if resume:
            selection.require(
                self.state.get("status") == "paused", "choose a paused transfer"
            )
            if "archive" in self.plan:
                transfer_plan.capacity(self.destination)
        else:
            selection.require(
                not self.state,
                "use resume for a paused transfer or prepare a fresh preview",
            )
            if "archive" in self.plan:
                selection.require(
                    not os.path.lexists(self.plan["archive"]["path"]),
                    operator_archive.COLLISION,
                )

    def completed(self):
        rows = []
        for source in self.plan["items"][: self.state["done"]]:
            row = _read_checkpoint(self.path / (source["id"] + ".json"))
            selection.require(
                all(
                    row.get(key) == source.get(key)
                    for key in ("id", "path", "size", "modified", "digest", "identity")
                ),
                transfer_plan.REVIEW,
            )
            if row["outcome"] in {"archived", "copied"}:
                try:
                    valid = android.verified(
                        self.destination, Path(row["target"]), source
                    )
                except OSError:
                    valid = False
                selection.require(valid, RECHECK)
            rows.append(row)
        return rows

    def intent(self, row, phase):
        # If USB fails during removal, the next run knows which archive to check.
        self.save(
            current=dict(
                id=row["id"], target=row["target"], outcome=row["outcome"], phase=phase
            )
        )

    def finish_item(self, row):
        expected = self.plan["items"][self.state["done"]]
        selection.require(row["id"] == expected["id"], transfer_plan.REVIEW)
        _checkpoint(self.path / (expected["id"] + ".json"), row)
        self.save(done=self.state["done"] + 1, current=None)

    def journaled(self, entries=None):
        """Detect a crash between journal fsync and advancing the durable cursor."""
        seen = {}
        if entries is None:
            entries = runlog.read_journal(self.plan["serial"])
        for entry in entries:
            if entry["action"] != self.plan["mode"]:
                continue
            try:
                detail = json.loads(entry["detail"])
                if detail["plan"] == self.plan["plan"]:
                    transfer_timings.restore(entry.get("timings"))
                    seen[detail["path"]] = {
                        field: detail[field]
                        for field in ("target", "outcome", "removal")
                    }
                    if detail.get("pending"):
                        seen[detail["path"]]["pending"] = True
            except (TypeError, KeyError, ValueError):
                continue
        return seen


def pending(serial: str):
    entries = None
    for header in sorted(transfer_plan.directory(serial).glob("*/job.json")):
        try:
            state = json.loads(header.read_bytes())
            if state["status"] != "paused" or state["mode"] not in {"copy", "move"}:
                continue
            plan = transfer_plan.load(serial, state["mode"], header.parent.name)
            job = Job(plan)
            try:
                transfer_plan.validate(job.destination)
                available = True
            except OptimizerError:
                available = False
            if entries is None:
                entries = runlog.read_journal(serial)
            recorded = job.journaled(entries)
            done = job.state["done"]
            cause = job.state.get("cause")
            if done < len(plan["items"]):
                last = recorded.get(plan["items"][done]["path"])
                if last and not last.get("pending"):
                    done += 1
                elif last and not cause:
                    cause = last["removal"]
            yield dict(
                plan=plan["plan"],
                mode=plan["mode"],
                done=done,
                cause=cause,
                destination=job.destination["path"],
                available=available,
                copied_bytes=sum(
                    item["size"]
                    for item in plan["items"]
                    if recorded.get(item["path"], {}).get("outcome") == "copied"
                ),
                **selection.totals(plan["items"]),
            )
        except (OSError, ValueError, KeyError, TypeError, OptimizerError):
            # A damaged or changed record must never become an approval.
            continue
