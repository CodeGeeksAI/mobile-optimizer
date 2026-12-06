"""Observe one Android window snapshot when the owner sees a disruptive ad."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import NamedTuple

from mobopt.android import security
from mobopt.android.adb import AdbError, Device
from mobopt.android.apps import PACKAGE_NAME
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table
from mobopt.runlog import run_directory

WINDOW_COMMAND = "dumpsys -t 4 window windows"
WINDOW_TIMEOUT_SECONDS = 5
IDENTITY_TIMEOUT_SECONDS = 2
PREVIEW_MAX_AGE = timedelta(minutes=2)
NO_OVERLAY = "No visible app overlay was captured. The popup may have disappeared."
WINDOW_SECTION = "WINDOW MANAGER WINDOWS (dumpsys window windows)\n"
WINDOW_HEADER = re.compile(r" {1,2}Window #([0-9]+) Window\{.*\}:")
WINDOW_RECORDS_END = re.compile(
    r"^ {1,2}(?:Hiding System Alert Windows:|Windows force removing:|"
    r"Windows waiting to (?:resize|destroy their surface):|"
    r"Clients waiting for these windows to be drawn:|mGlobalConfiguration=)",
    re.MULTILINE,
)
OVERLAY_TYPES = {
    "2002": "PHONE",
    "2003": "SYSTEM_ALERT",
    "2006": "SYSTEM_OVERLAY",
    "2007": "PRIORITY_PHONE",
    "2038": "APPLICATION_OVERLAY",
}
APPLICATION_TYPES = {
    "1",
    "2",
    "3",
    "4",
    "BASE_APPLICATION",
    "APPLICATION",
    "APPLICATION_STARTING",
    "DRAWN_APPLICATION",
}
BACKGROUND_TYPES = APPLICATION_TYPES | {
    "2000",
    "2011",
    "2012",
    "2013",
    "2019",
    "2024",
    "2040",
    "2041",
    "STATUS_BAR",
    "INPUT_METHOD",
    "INPUT_METHOD_DIALOG",
    "WALLPAPER",
    "NAVIGATION_BAR",
    "NAVIGATION_BAR_PANEL",
    "NOTIFICATION_SHADE",
    "STATUS_BAR_ADDITIONAL",
}
VISIBILITY_FIELDS = (
    (r"^ +mViewVisibility=(0x[0-9a-fA-F]+)\b", "0x0"),
    (r"^ +mViewVisibility=\S+ mHaveFrame=(true|false)\b", "true"),
    (r"^ +mViewVisibility=\S+ mHaveFrame=\S+ mObscured=(true|false)\b", "false"),
    (r"^ +mHasSurface=(true|false)\b", "true"),
    (r"^ +Surface: shown=(true|false)\b", "true"),
    (
        r"^ +(?:Surface: shown=\S+[^\n]*? )?mDrawState=(NO_SURFACE|DRAW_PENDING|COMMIT_DRAW_PENDING|READY_TO_SHOW|HAS_DRAWN)\b",
        "HAS_DRAWN",
    ),
    (r"^ +isOnScreen=(true|false)\b", "true"),
    (r"^ +isVisible=(true|false)\b", "true"),
)
EXITING_WINDOW = re.compile(
    r"^ +(?=mAnimatingExit=)[^\n]*\b(?:mAnimatingExit|mRemoveOnExit|mDestroying|mRemoved)=true\b",
    re.MULTILINE,
)


class Overlay(NamedTuple):
    package: str
    window_type: str
    uid: int


def _unique_field(pattern: str, record: str) -> str | None:
    matches = re.findall(pattern, record, re.MULTILINE)
    return matches[0] if len(matches) == 1 else None


def _visible(record: str, attributes: str) -> bool | None:
    # AOSP distinguishes a surface that exists from one that has drawn and is shown.
    states = [
        (_unique_field(pattern, record), wanted)
        for pattern, wanted in VISIBILITY_FIELDS
    ]
    if any(value is not None and value != wanted for value, wanted in states):
        return False

    alpha = re.search(r" alpha=([^ }]+)", attributes)
    if alpha:
        try:
            if not 0 < float(alpha[1]) <= 1:
                return False
        except ValueError:
            return None
    if EXITING_WINDOW.search(record):
        return False
    if any(value is None for value, _ in states):
        return None
    return True


def _overlay(output: str) -> tuple[Overlay | None, str]:
    _, _, body = output.partition(WINDOW_SECTION)
    if not re.search(r"^ {1,2}mGlobalConfiguration=", body, re.MULTILINE):
        return None, "Android did not return a complete window snapshot."

    records, *_ = WINDOW_RECORDS_END.split(body, maxsplit=1)
    blocks = re.split(r"^(?= {1,2}Window #)", records, flags=re.MULTILINE)
    overlays = []
    uncertain = False
    visible_application = False
    for index, block in enumerate(blocks[1:]):
        header, _, record = block.partition("\n")
        heading = WINDOW_HEADER.fullmatch(header)
        if heading is None or heading[1] != str(index):
            return None, "Android returned window records in an unrecognized format."

        display = _unique_field(r"^ +mDisplayId=([0-9]+)\b", record)
        if display is not None and display != "0":
            continue
        attributes = _unique_field(r"^ +mAttrs=\{([^\n]*)", record) or ""
        window_type = re.search(r" ty=([^ }]+)", attributes)
        if window_type is None:
            uncertain = True
            continue
        window_type = window_type[1].removeprefix("TYPE_")
        is_overlay = (
            window_type in OVERLAY_TYPES or window_type in OVERLAY_TYPES.values()
        )
        if window_type in BACKGROUND_TYPES:
            if (
                window_type in APPLICATION_TYPES
                and display == "0"
                and _visible(record, attributes)
            ):
                visible_application = True
            continue

        visible = _visible(record, attributes)
        if visible is False:
            continue

        # Use the WindowState owner line. Window titles and focused activities are
        # labels and can refer to a different package.
        owner = re.fullmatch(
            r"([0-9]{5}) (?:showForAllUsers=\S+ )?package=(\S+)(?: .*)?",
            _unique_field(r"^ +mOwnerUid=(.+)$", record) or "",
        )
        if display != "0" or visible is None or owner is None or not is_overlay:
            uncertain = True
            continue
        uid, package = owner.groups()
        if not (10_000 <= int(uid) <= 19_999 and PACKAGE_NAME.fullmatch(package)):
            uncertain = True
            continue
        if package == "com.android.systemui":
            uncertain = True
            continue
        overlays.append(
            Overlay(package, OVERLAY_TYPES.get(window_type, window_type), int(uid))
        )

    if len(overlays) > 1:
        return None, "Several visible app overlays match the observation."
    if uncertain:
        return (
            None,
            "The snapshot includes a possible popup without reliable app attribution.",
        )
    if not overlays:
        if visible_application:
            return None, NO_OVERLAY
        return None, "No visible application was available for comparison."
    return overlays[0], ""


def _review(reason: str) -> Report:
    return Report(
        "Guided ad check",
        notes=[
            f"Review required. {reason}",
            "For a popup over other apps, retry from the computer while the popup is visible "
            "and the phone is unlocked.",
            "For a notification, long-press its card on the phone to see the posting app. "
            "If a browser posted it for a known site, open the browser's site notification "
            "settings and review that site's permission. In Chrome, use Settings → "
            "Site settings → Notifications.",
        ],
    )


def _save_evidence(serial: str, observation: dict, identity: dict, kind: str) -> Path:
    evidence = {
        "kind": kind,
        "serial": serial,
        "observation": observation,
        "identity": identity,
    }
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=run_directory(serial),
            prefix=f"{kind}-",
            suffix=".json",
            delete=False,
        ) as file:
            file.write(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
            return Path(file.name)
    except OSError as exc:
        raise OptimizerError(
            "Could not save popup evidence. Check that the local Mobile Optimizer directory "
            "is writable and try again."
        ) from exc


def _snapshot(device: Device) -> tuple[Overlay | None, str]:
    try:
        return _overlay(device.shell(WINDOW_COMMAND, timeout=WINDOW_TIMEOUT_SECONDS))
    except AdbError:
        return None, "Android's window snapshot could not be read."


def _confirm_observation(device: Device, before: str) -> Report:
    _, _, preview = security.read_local_report(device.serial, before)
    observation = preview.get("observation")
    identity = preview.get("identity")
    if (
        preview.get("kind") != "guided-ad-preview"
        or not isinstance(observation, dict)
        or not isinstance(identity, dict)
    ):
        raise OptimizerError("choose the first observation of this visible popup")
    package = observation.get("package")
    moment = observation.get("time")
    window_type = observation.get("window_type")
    try:
        elapsed = datetime.now(timezone.utc) - datetime.fromisoformat(moment)
    except (TypeError, ValueError) as exc:
        raise OptimizerError("the first popup observation has an invalid time") from exc
    if not timedelta() <= elapsed <= PREVIEW_MAX_AGE:
        return _review(
            "The first observation expired. Repeat the check while the popup is visible."
        )
    if (
        not isinstance(package, str)
        or not PACKAGE_NAME.fullmatch(package)
        or window_type not in OVERLAY_TYPES.values()
    ):
        raise OptimizerError("the first observation has no attributable app overlay")

    overlay, reason = _snapshot(device)
    if overlay is not None or reason != NO_OVERLAY:
        return _review(
            "The second observation did not establish that the overlay disappeared."
        )
    if (
        security.read_identity(device, package, timeout=IDENTITY_TIMEOUT_SECONDS)
        != identity
    ):
        return _review(
            "The observed app changed or its installed identity is unavailable."
        )
    evidence = _save_evidence(device.serial, observation, identity, "guided-ad-check")
    return _result(
        observation,
        identity,
        "Attributed visible overlay",
        f"The only visible app overlay disappeared after you dismissed the popup. Evidence saved locally to {evidence}",
    )


def _result(observation: dict, identity: dict, title: str, note: str) -> Report:
    return Report(
        "Guided ad check",
        tables=[
            Table(
                title,
                [
                    Column(name)
                    for name in (
                        "Package",
                        "Window type",
                        "Observed (UTC)",
                        "Version",
                        "Version code",
                    )
                ],
                [
                    [
                        observation["package"],
                        observation["window_type"],
                        observation["time"],
                        identity["version_name"],
                        identity["version_code"],
                    ]
                ],
            )
        ],
        notes=[note],
    )


def observe(device: Device, before: str | None = None) -> Report:
    if before is not None:
        return _confirm_observation(device, before)
    overlay, reason = _snapshot(device)
    if overlay is None:
        return _review(reason)
    observed_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    identity = security.read_identity(
        device,
        overlay.package,
        expected_uid=overlay.uid,
        timeout=IDENTITY_TIMEOUT_SECONDS,
    )
    if identity is None or identity["package"] != overlay.package:
        return _review("The observed owner could not be matched to the installed app.")
    observation = {
        "package": overlay.package,
        "window_type": overlay.window_type,
        "time": observed_at,
    }
    preview = _save_evidence(device.serial, observation, identity, "guided-ad-preview")
    return _result(
        observation,
        identity,
        "Candidate app overlay",
        "Review required. Dismiss only the popup on the phone and take the second observation "
        f"with security observe-ad --after and this local preview: {preview}",
    )
