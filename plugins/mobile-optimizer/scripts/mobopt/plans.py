"""Plan files: the exact list of changes a later run is allowed to apply.

A plan is written by a read-only command and shown to the user. The command
that changes the phone takes the plan file as input, so it can only do what
was shown.
"""

from __future__ import annotations

import json
from pathlib import Path

from mobopt import sessions
from mobopt.errors import OptimizerError
from mobopt.runlog import home, run_directory


def save_plan(serial: str, kind: str, content: dict) -> Path:
    path = run_directory(serial) / f"{kind}-plan.json"
    plan = {"kind": kind, "serial": serial, **content}
    path.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def load_plan(path: str, serial: str, kind: str) -> dict:
    try:
        if sessions.current() and not Path(path).resolve().is_relative_to(
            home().resolve()
        ):
            raise OptimizerError("prepare a plan in this customer session")
        plan = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OptimizerError(f"cannot read plan {path}: {exc}") from exc
    if not isinstance(plan, dict) or plan.get("kind") != kind:
        raise OptimizerError(f"{path} is not a {kind} plan")
    if plan.get("serial") != serial:
        raise OptimizerError(
            f"plan was made for device {plan.get('serial')}, "
            f"but the attached device is {serial}; make a new plan"
        )
    return plan
