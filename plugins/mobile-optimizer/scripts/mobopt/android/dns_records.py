"""Private, device-local DNS previews and checkpoints that survive interruption."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from mobopt import runlog, sessions
from mobopt.errors import OptimizerError

PLAN_NAME = re.compile(r"dns-[0-9a-f]{64}-plan\.json")
STAGES = {"apply-hostname", "apply-mode", "applied", "restore-mode", "restore-hostname"}


def device_directory(serial: str) -> Path:
    if serial in {"", ".", ".."}:
        raise OptimizerError("invalid device serial for a local DNS plan")
    try:
        return runlog.durable_directory(serial).resolve().parent
    except (OSError, RuntimeError) as exc:
        raise OptimizerError(
            "cannot access the local DNS recovery folder; check its permissions"
        ) from exc


def _write(path: Path, data: bytes) -> None:
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
        if os.name == "posix":
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    except OSError as exc:
        raise OptimizerError(
            f"cannot save local DNS recovery data in {path.parent}: {exc}"
        ) from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def save(serial: str, values: dict) -> Path:
    device_directory(serial)
    content = {"kind": "dns", "serial": serial, "id": uuid4().hex, **values}
    data = json.dumps(content, indent=2).encode("utf-8")
    path = (
        runlog.durable_directory(serial).resolve()
        / f"dns-{hashlib.sha256(data).hexdigest()}-plan.json"
    )
    _write(path, data)
    return path


def load(serial: str, name: str, *, restoring=False) -> tuple[Path, dict]:
    try:
        path = Path(name).resolve()
    except (OSError, RuntimeError) as exc:
        raise OptimizerError(
            "select a readable original DNS plan for the attached device"
        ) from exc
    directory = path.parent.parent
    if not PLAN_NAME.fullmatch(path.name) or (
        directory != device_directory(serial)
        and not (
            restoring
            and directory.name == runlog.device_folder(serial)
            and sessions.closed_records(directory.parent)
        )
    ):
        raise OptimizerError("select the original DNS plan for the attached device")
    try:
        data = path.read_bytes()
        content = json.loads(data)
    except (OSError, ValueError) as exc:
        raise OptimizerError(f"cannot read the saved DNS plan {path}: {exc}") from exc
    if path.name != f"dns-{hashlib.sha256(data).hexdigest()}-plan.json":
        raise OptimizerError("DNS plan changed since preview; make a fresh plan")
    if (
        not isinstance(content, dict)
        or content.get("kind") != "dns"
        or content.get("serial") != serial
    ):
        raise OptimizerError("select the original DNS plan for the attached device")
    return path, content


class Recovery:
    """Only the most recent outstanding change can be undone; restoring it exposes its predecessor."""

    def __init__(self, path: Path):
        self.path = path
        try:
            self.entries = json.loads(path.read_bytes())
        except FileNotFoundError:
            self.entries = []
        except (ValueError, OSError) as exc:
            raise OptimizerError(
                f"cannot read DNS recovery data {path}: {exc}"
            ) from exc
        if not isinstance(self.entries, list) or not all(
            isinstance(entry, dict)
            and isinstance(entry.get("plan"), str)
            and isinstance(entry.get("stage"), str)
            and entry["stage"] in STAGES
            for entry in self.entries
        ):
            raise OptimizerError(
                f"invalid DNS recovery data in {path}; use the saved Android Settings steps"
            )

    def start(self, path: Path) -> None:
        if any(entry["plan"] == str(path) for entry in self.entries):
            raise OptimizerError(
                "this plan already has an outstanding change; preview its restore"
            )
        self.entries.append({"plan": str(path), "stage": "apply-hostname"})
        self.persist()

    def stage(self, path: Path) -> str:
        if not self.entries or self.entries[-1]["plan"] != str(path):
            raise OptimizerError(
                "only the latest outstanding DNS change for this phone can be restored; check the journal"
            )
        return self.entries[-1]["stage"]

    def checkpoint(self, stage: str) -> None:
        self.entries[-1]["stage"] = stage
        self.persist()

    def finish(self) -> None:
        self.entries.pop()
        self.persist()

    def persist(self) -> None:
        _write(self.path, json.dumps(self.entries, indent=2).encode("utf-8"))


@contextmanager
def locked(serial: str):
    # DNS state follows the phone across sessions. Keep one lock and undo
    # order per phone, while plans and journal entries stay in their own scope.
    directory = runlog.base_home() / runlog.device_folder(serial)
    # OS advisory locks are released even if the process is killed mid-write.
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        lock = (directory / "dns.lock").open("a+b")
    except OSError as exc:
        raise OptimizerError(f"cannot open the DNS lock in {directory}: {exc}") from exc
    with lock:
        try:
            if os.name == "nt":
                import msvcrt

                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise OptimizerError(
                "another DNS change may be running for this phone; retry after it finishes"
            ) from exc
        yield Recovery(directory / "dns-recovery.json")
