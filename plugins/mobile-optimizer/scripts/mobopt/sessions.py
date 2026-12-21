"""One private operator workspace, with separate, durable recovery records."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
from contextlib import contextmanager
from pathlib import Path

from mobopt import runlog
from mobopt.errors import OptimizerError
from mobopt.render import Report

VARIABLE = "MOBILE_OPTIMIZER_SESSION"
LOCKED = "finish closing the customer session before continuing"
WRONG_PHONE = "reconnect this customer's phone or end the session first"
SESSION_ID = re.compile(r"[0-9a-f]{32}")


def arguments(commands):
    control = commands.add_parser("operator", help="manage private customer sessions")
    control.add_argument("step", choices=("startup", "begin", "end", "personal"))
    control.add_argument("--confirm", action="store_true")


def current() -> str | None:
    value = os.environ.get(VARIABLE)
    if value is not None and not SESSION_ID.fullmatch(value):
        raise OptimizerError(LOCKED)
    return value


def root() -> Path:
    return runlog.base_home() / ".operator"


def professional() -> Path:
    if not current():
        raise OptimizerError("start an operator session first")
    return root() / "professional"


def _customer(session: str) -> Path:
    if not SESSION_ID.fullmatch(session) or root().is_symlink():
        raise OptimizerError(LOCKED)
    # Paths appear in journals and undo commands. Never use the session credential.
    reference = hashlib.sha256(f"workspace:{session}".encode()).hexdigest()
    path = root() / f"customer-{reference}"
    if path.is_symlink():
        raise OptimizerError(LOCKED)
    return path


def recovery_home() -> Path:
    session = current()
    return _customer(session) if session else runlog.base_home()


def _state() -> dict:
    try:
        state = json.loads((root() / "session.json").read_bytes())
    except FileNotFoundError:
        return {"mode": "personal"}
    if not isinstance(state, dict) or state.get("mode") not in {"idle", "customer"}:
        raise OptimizerError(LOCKED)
    if state["mode"] == "customer":
        _customer(state["session"])
    return state


def closed_records(directory: Path) -> bool:
    """Only personal mode can recover an explicitly supplied closed customer plan."""
    customer = directory.parent
    try:
        return bool(
            not current()
            and directory.name == "records"
            and re.fullmatch(r"customer-[a-f0-9]{64}", customer.name)
            and not root().is_symlink()
            and customer.parent == root().resolve()
            and _state()["mode"] == "personal"
            and (customer / "closing").is_file()
            and not (customer / "work").exists()
        )
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        return False


def stopping() -> bool:
    session = current()
    if not session:
        return False
    try:
        return (
            _state().get("session") != session or (recovery_home() / "closing").exists()
        )
    except (OSError, ValueError, KeyError, TypeError, OptimizerError):
        return True


@contextmanager
def _lock(name, exclusive):
    # The desktop runs on macOS. Locking across subprocesses also covers children
    # still finishing an approved operation after a crashed desktop restarts.
    if os.name != "posix":
        raise OptimizerError("operator sessions require a POSIX desktop")
    import fcntl

    with (root() / name).open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        yield


def bind_phone(serial: str | None):
    if not current() or not serial:
        return
    with _lock("phone.lock", True):
        path = runlog.home() / "phone"
        try:
            expected = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            path.write_text(serial, encoding="utf-8")
            return
        if expected != serial:
            raise OptimizerError(WRONG_PHONE)


@contextmanager
def lease(serial):
    """Reject stale children and wait for accepted work before purging."""
    if not current():
        yield
        return
    try:
        with _lock("work.lock", False):
            if stopping():
                raise OptimizerError(LOCKED)
            runlog.run_directory.cache_clear()
            bind_phone(serial)
            try:
                yield
            finally:
                runlog.run_directory.cache_clear()
    except OSError as exc:
        raise OptimizerError(LOCKED) from exc


def _purge(customer: Path):
    # Never follow a destination in a plan or trash record. Only remove the
    # disposable workspace, unused reviews and plans without recovery value.
    work = customer / "work"
    if work.exists():
        shutil.rmtree(work)
    transfers = customer / "transfers"
    if transfers.is_symlink():
        raise OptimizerError(LOCKED)
    if not transfers.exists():
        return
    for phone in transfers.iterdir():
        if phone.is_symlink() or not re.fullmatch(r"[a-f0-9]{64}", phone.name):
            raise OptimizerError(LOCKED)
        for entry in phone.iterdir():
            if entry.is_symlink() or entry.is_file():
                entry.unlink()
            elif entry.name not in {"trash-records", "purged", "retention"}:
                job = entry / "job.json"
                if job.exists():
                    state = json.loads(job.read_bytes())
                    if state["mode"] == "trash" or state["status"] != "complete":
                        continue
                shutil.rmtree(entry)


def change(step: str):
    from mobopt.transfer_plan import write_json

    if root().is_symlink():
        raise OptimizerError(LOCKED)
    runlog.base_home().mkdir(parents=True, mode=0o700, exist_ok=True)
    root().mkdir(mode=0o700, exist_ok=True)
    file = root() / "session.json"
    with _lock("change.lock", True):
        state = _state()
        if state["mode"] == "customer":
            if step == "end" and current() and current() != state["session"]:
                raise OptimizerError(LOCKED)
            if step not in {"end", "startup"}:
                raise OptimizerError(LOCKED)
            customer = _customer(state["session"])
            # Retain this marker and the active identity until purge succeeds.
            # A crash at any earlier point makes startup repeat this cleanup.
            (customer / "closing").touch()
            with _lock("work.lock", True):
                _purge(customer)
                state = {"mode": "idle"}
                write_json(file, state)
        if step == "personal":
            file.unlink(missing_ok=True)
            return {"mode": "personal"}
        if step == "begin":
            session = secrets.token_hex(16)
            customer = _customer(session)
            customer.mkdir(mode=0o700)
            (customer / "work").mkdir(mode=0o700)
            state = {"mode": "customer", "session": session}
            write_json(file, state)
        return state


def report(args):
    result = Report("Operator session")
    if not args.confirm:
        result.data = {"dry_run": True}
        result.notes.append("Dry run. Add --confirm to change or clean up a session.")
        return result
    try:
        result.data = change(args.step)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise OptimizerError(LOCKED) from exc
    result.notes.append("Mode: " + result.data["mode"])
    if "session" in result.data:
        result.notes.append(
            f"Use {VARIABLE}={result.data['session']} for this customer."
        )
    return result
