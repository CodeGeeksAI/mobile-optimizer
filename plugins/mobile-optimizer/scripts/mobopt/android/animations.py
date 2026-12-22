"""One reviewed change of the three global Android animation settings."""

from __future__ import annotations

import json
import re

from mobopt import runlog, selection, transfer_plan
from mobopt.android import optimization
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table

CHANGE = "animations"
RESTORE = "restore-animations"
SCALES = ("0", "0.5", "1.0")
SETTINGS = [
    "window_animation_scale",
    "transition_animation_scale",
    "animator_duration_scale",
]
EFFECT = (
    "Choose off (0), half (0.5) or standard (1.0) visual duration. "
    "Processor speed stays the same. Restore from Activity while values match."
)
INVALID = "choose a recent, verified animation change from this phone's Activity"
CHANGED = "animation settings changed or unavailable. Check the phone and review again"


def valid(value):
    # Android prints literal null for an unset key. Keep it separate from a
    # failed read (None) and an explicitly chosen standard duration (1.0).
    return isinstance(value, str) and (
        value == "null"
        or re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,12})?", value) is not None
    )


def read(device):
    try:
        lines = device.shell(
            "; ".join(f"settings get global {name}" for name in SETTINGS)
        ).splitlines()
    except (OptimizerError, OSError):
        lines = []
    if len(lines) != len(SETTINGS):
        return dict.fromkeys(SETTINGS)
    return {
        name: value if valid(value) else None for name, value in zip(SETTINGS, lines)
    }


def receipt(record):
    return runlog.journal_home() / ".animation-changes" / record


def candidate(records):
    """Only the last verified change can be undone. Ignore journal text."""
    seen = set()
    latest = None
    for entry in records:
        if entry["action"] not in (CHANGE, RESTORE):
            continue
        change = entry.get("animation")
        if not isinstance(change, dict) or not selection.valid_id(change.get("record")):
            latest = None
            continue
        record = change["record"]
        if record in seen:
            return None
        seen.add(record)
        # Reapplying an already active duration leaves the previous undo intact.
        if entry.get("outcome") == "refused" or (
            entry.get("outcome") == "complete"
            and change.get("current") == change.get("observed")
        ):
            continue
        latest = entry
    if not latest or latest.get("recovery") is not True:
        return None
    change = latest["animation"]
    if latest.get("outcome") not in ("complete", "partial") or latest.get("attempt"):
        return None
    try:
        digest = json.loads(receipt(change["record"]).read_bytes())
        if digest != transfer_plan.fingerprint([latest["serial"], change]):
            return None
    except (OSError, ValueError):
        return None
    for key in ("previous", "observed"):
        values = change.get(key)
        if not isinstance(values, dict) or values.keys() != set(SETTINGS):
            return None
        if not all(valid(value) for value in values.values()):
            return None
    return change


def write(device, current, target):
    expected = current.copy()
    for name in SETTINGS:
        value = target[name]
        if current[name] == value:
            continue
        # A second client could have edited a different key since approval.
        verified = read(device)
        if verified != expected:
            # Unknown or intervening edits cannot authorize a future undo.
            if any(verified[k] not in (current[k], expected[k]) for k in SETTINGS):
                return "uncertain", verified
            break
        command = (
            f"settings delete global {name}"
            if value == "null"
            else f"settings put global {name} {value}"
        )
        try:
            device.shell(command)
        except (OptimizerError, OSError):
            break
        expected[name] = value

    observed = read(device)
    if observed == target:
        return "complete", observed
    if observed == current:
        return "refused", observed
    if any(observed[k] not in (current[k], target[k]) for k in SETTINGS):
        return "uncertain", observed
    return "partial", observed


def apply(device, action, scale, record, confirm, review, sample):
    restore = action == RESTORE
    if restore:
        selection.require(selection.valid_id(record) and scale is None, INVALID)
    else:
        if scale is None:
            scale = "0.5"
        selection.require(
            scale in SCALES and record is None,
            "choose an animation scale of 0, 0.5 or 1.0",
        )
    before = sample(device) if confirm else None
    current = read(device)
    selection.require(None not in current.values(), CHANGED)
    if restore:
        change = candidate(runlog.read_journal(device.serial))
        selection.require(change and change["record"] == record, INVALID)
        selection.require(change["observed"] == current, CHANGED)
        target = change["previous"]
    else:
        target = dict.fromkeys(SETTINGS, scale)

    data = optimization.review_action(
        device,
        action,
        confirm,
        review,
        allow_latest=True,
        current=current,
        target=target,
        scale=scale,
        record=record,
    )
    report = Report(
        "Restore animations" if restore else "Animation duration", data=data
    )
    report.notes.append(
        "Restore each previous duration. An unset key returns to the system default."
        if restore
        else EFFECT
    )
    observed = None
    if confirm:
        animation = dict(
            record=transfer_plan.fingerprint(data["review"]),
            source=record,
            previous=target if restore else current,
            current=current,
            target=target,
        )
        try:
            runlog.record(
                device.serial,
                action,
                "",
                None,
                animation=animation,
                outcome="pending",
                attempt=True,
            )
            status, observed = write(device, current, target)
            animation["observed"] = observed
            recoverable = (
                status in ("complete", "partial") and observed != animation["previous"]
            )
            after = sample(device)
            before["animations"] = current
            after["animations"] = observed
            if recoverable:
                transfer_plan.write_json(
                    receipt(animation["record"]),
                    transfer_plan.fingerprint([device.serial, animation]),
                )
            optimization.record(
                device,
                data,
                status,
                before,
                after,
                animation=animation,
                recovery=recoverable,
            )
        except OSError as exc:
            raise OptimizerError(
                "cannot journal the animation change. Check the phone and local storage"
            ) from exc
        report.notes.append(
            {
                "complete": "Verified all three settings.",
                "partial": "Only some settings changed. Check Activity.",
                "refused": "The requested change did not take effect.",
                "uncertain": "Could not verify the change. Check the phone.",
            }[status]
        )
    else:
        report.notes.append(
            f"Nothing was changed. After approval, repeat with --review {data['review']} --confirm."
        )
    columns = ["Setting", "Before", "Requested"]
    if observed:
        columns.append("After")
    report.tables.append(
        Table(
            "Animation scales (null means unset)",
            [Column(label) for label in columns],
            [
                [name, current[name], target[name]]
                + ([observed[name]] if observed else [])
                for name in SETTINGS
            ],
        )
    )
    return report
