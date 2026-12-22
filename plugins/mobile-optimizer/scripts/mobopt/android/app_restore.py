"""Restore profile access using a verified removal and Android's factory inventory."""

from __future__ import annotations

import json
import re

from mobopt import plans, runlog, selection, transfer_plan
from mobopt.android import app_change, apps, security
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table

INVALID = "choose a recorded factory app removal from this phone's Activity"
UNAVAILABLE = (
    "cannot verify the original factory app. Check Apps and the primary profile."
)
REVIEW = "review this app restoration again on the original phone"


def verified_removal(app):
    try:
        path = app_change.removal_receipt(app["record"])
        return json.loads(path.read_bytes()) == transfer_plan.fingerprint(app)
    except (OSError, ValueError):
        return False


def candidates(records):
    """Only the latest unambiguous removal for a package can still be open."""
    result = {}
    seen = set()
    duplicates = set()
    for entry in records:
        app = entry.get("app")
        if not isinstance(app, dict):
            continue
        package = app.get("package")
        if not isinstance(package, str) or not apps.PACKAGE_NAME.fullmatch(package):
            continue
        record = app.get("record")
        if selection.valid_id(record):
            if record in seen:
                duplicates.add(record)
            seen.add(record)
        if entry["action"] == "restore-access" and entry.get("outcome") != "restored":
            continue
        result.pop(package, None)
        if (
            entry["action"] == "uninstall-profile"
            and entry.get("outcome") == "removed"
            and entry.get("recovery") is True
            and not entry.get("attempt")
            and app.get("preinstalled") is True
            and type(app.get("user")) is int
            and app["user"] == 0
            and selection.valid_id(record)
            and selection.valid_id(app.get("factory"))
            and isinstance(app.get("version_code"), str)
            and app["version_code"].isdigit()
            and verified_removal(app)
        ):
            result[package] = app
    return {p: app for p, app in result.items() if app["record"] not in duplicates}


def primary(device):
    selection.require(
        device.shell("am get-current-user").strip() == "0",
        "switch to the primary Android profile (user 0) and review again",
    )


def inspect(device, app):
    """Check both the system inventory and the explicit state of user 0."""
    primary(device)
    package = app["package"]
    target = f"package:{package}"
    factory = device.shell("pm list packages -s -u --user 0").splitlines()
    selection.require(target in factory, UNAVAILABLE)
    fields = security.read_package_fields(device, package)
    meta = security.parse_package_metadata(fields)
    owner = security.package_user(fields)
    selection.require(
        owner
        and re.search(r"\binstalled=(?:true|false)\b", owner[1])
        and not re.search(r"\b(?:hidden|suspended)=true\b", owner[1])
        and app["version_code"] == meta["version_code"]
        and app["factory"] == app_change.factory_identity(device.serial, package, meta),
        UNAVAILABLE,
    )
    installed = device.shell("pm list packages --user 0").splitlines()
    selection.require(
        "package:android" in installed and (target in installed) == meta["installed"],
        UNAVAILABLE,
    )
    if meta["installed"]:
        enabled = device.shell("pm list packages -s -e --user 0").splitlines()
        selection.require(target in enabled, UNAVAILABLE)
    return meta


def apply(device, app):
    try:
        primary(device)
        output = device.shell(
            f"cmd package install-existing --user 0 {app['package']}",
            tolerate_failure=True,
        )
        if inspect(device, app)["installed"]:
            return "restored"
        if output.startswith(("Failure", "Error")):
            return "refused"
    except OptimizerError:
        pass
    return "uncertain"


def restore(device, record, confirm=False, review=None):
    selection.require(selection.valid_id(record), INVALID)
    eligible = candidates(runlog.read_journal(device.serial))
    app = next((a for a in eligible.values() if a["record"] == record), None)
    selection.require(app, INVALID)
    meta = inspect(device, app)
    package = app["package"]
    data = dict(
        serial=device.serial,
        action="restore-access",
        record=record,
        user=0,
        preinstalled=True,
        package=package,
        name=meta["name"],
        version_code=app["version_code"],
    )
    report = Report("Restore factory app access for user 0", data=data)
    report.tables.append(
        Table(
            "Selected factory app",
            [Column(label) for label in ("Phone", "App", "Package", "Version code")],
            [[device.serial, meta["name"], package, app["version_code"]]],
        )
    )
    report.notes.append("Only access returns. Deleted local app data stays lost.")
    already = meta["installed"]
    if confirm or not already:
        try:
            data["review"] = plans.review_once(
                runlog.home() / "app-reviews" / "restore-access",
                dict(target=data, factory=app["factory"]),
                confirm=confirm,
                review=review,
                message=REVIEW,
            )
        except OSError as exc:
            raise OptimizerError(REVIEW) from exc
    if already:
        data["outcome"] = "available"
        report.notes.append("Already available. Nothing was changed.")
    elif not confirm:
        data["outcome"] = "preview"
        report.notes.append(
            f"Nothing was changed. Repeat with --review {data['review']} --confirm."
        )
    else:
        app_change.record_change(data, "restore-access", "pending")
        data["outcome"] = apply(device, app)
        app_change.record_change(data, "restore-access", data["outcome"])
        report.notes.append(
            {
                "restored": "Verified access for user 0.",
                "refused": "Android refused restoration. Check the phone.",
                "uncertain": "Access could not be verified. Check Apps before retrying.",
            }[data["outcome"]]
        )
    return report
