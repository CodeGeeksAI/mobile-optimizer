"""One reviewed, version-bound change to one primary-profile app."""

from __future__ import annotations

import json
import shlex

from mobopt import plans, runlog, transfer_plan
from mobopt.android import apps, security
from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table

REVIEW = "review this app again on the same phone before confirming"


def check_protection(device, package):
    reason = apps.protected_reason(device, package, strict=True)
    if reason:
        raise OptimizerError(f"refusing to change {package}: {reason}")


def factory_identity(serial, package, metadata):
    # Per-user installation times can change when profile access is removed.
    return transfer_plan.fingerprint(
        dict(
            serial=serial,
            package=package,
            uid=metadata["uid"],
            version=metadata["version_code"],
            updated=metadata["last_update_time"],
        )
    )


def review_target(device, package, action, confirm, review=None, *, extra=None):
    """Read the installed identity again, even if a list or plan already has it."""
    if device.shell("am get-current-user").strip() != "0":
        raise OptimizerError("switch to the primary Android profile (user 0)")
    shipped = apps.require_installed(device, package, primary=True)
    if not confirm or review is None:
        check_protection(device, package)
    metadata = security.package_metadata(device, package)
    identity = security.identity_for(
        package, metadata, *security.installed_paths(device, package)
    )
    if not identity:
        raise OptimizerError("cannot verify the installed app. Refresh Apps and retry.")
    entry = apps.vendor_packages(device).get(package) if shipped else None
    status = "unclassified" if shipped else "installed"
    if entry:
        status = "tested" if entry["verified"] else "untested"
    data = dict(
        action=action,
        serial=device.serial,
        user=0,
        package=package,
        name=metadata["name"] or (entry["name"] if entry else None),
        version_code=identity["version_code"],
        preinstalled=shipped,
        status=status,
        **(extra or {}),
    )
    directory = runlog.home() / "app-reviews" / action
    # Keep the original CLI spelling for a repeated command with --confirm.
    # An explicit token identifies one preview even across overlapping clients.
    latest = directory / "latest"
    try:
        if confirm and review is None:
            review = json.loads(latest.read_bytes())
        token = plans.review_once(
            directory,
            dict(target=data, identity=identity, uid=metadata["uid"]),
            confirm=confirm,
            review=review,
            message=REVIEW,
        )
        if not confirm:
            transfer_plan.write_json(latest, token)
    except (OSError, ValueError) as exc:
        raise OptimizerError(REVIEW) from exc
    if confirm:
        if device.shell("am get-current-user").strip() != "0":
            raise OptimizerError(
                "switch to the primary Android profile and review again"
            )
        check_protection(device, package)
    if shipped and action == "uninstall":
        data["factory"] = factory_identity(device.serial, package, metadata)
    return dict(data, review=token, outcome="preview")


def removal_receipt(record):
    return runlog.journal_home() / ".app-removals" / record


def record_change(data, action, outcome, *, undo=None, recovery=False):
    app = {
        key: data[key] for key in ("package", "user", "preinstalled", "version_code")
    }
    app["record"] = transfer_plan.fingerprint(data["review"])
    if action == "uninstall-profile":
        app["factory"] = data["factory"]
    try:
        runlog.record(
            data["serial"],
            action,
            data["package"],
            undo,
            app=app,
            outcome=outcome,
            recovery=recovery,
            attempt=outcome == "pending",
        )
        if action == "uninstall-profile" and outcome == "removed" and recovery:
            # A journal entry alone cannot authorize recovery of another package.
            transfer_plan.write_json(
                removal_receipt(app["record"]), transfer_plan.fingerprint(app)
            )
    except OSError as exc:
        if outcome == "pending":
            raise OptimizerError(
                "cannot write the app journal. Check storage."
            ) from exc
        raise OptimizerError(
            "cannot journal completion. Check the app on the phone before retrying."
        ) from exc


def removal_result(device, package, version, shipped):
    """A Success line alone cannot confirm absence or factory availability."""
    try:
        output = device.shell(
            f"pm uninstall --user 0 --versionCode {version} {package}",
            tolerate_failure=True,
        ).strip()
        if output.startswith("Failure"):
            return "refused", False
        installed = device.shell("pm list packages --user 0").splitlines()
        if (
            output != apps.SUCCESS
            or "package:android" not in installed
            or f"package:{package}" in installed
        ):
            return "uncertain", False
    except AdbError:
        return "uncertain", False
    if shipped:
        try:
            available = device.shell("pm list packages -s -u --user 0").splitlines()
            return "removed", f"package:{package}" in available
        except AdbError:
            return "removed", None
    return "removed", False


def uninstall(device, package, confirm, review):
    data = review_target(device, package, "uninstall", confirm, review)
    version = data["version_code"]
    shipped = data["preinstalled"]
    report = Report("Remove app from primary Android profile (user 0)", data=data)
    report.tables.append(
        Table(
            "Selected app",
            [Column(label) for label in ("Phone", "App", "Package", "Version code")],
            [[device.serial, data["name"], package, version]],
        )
    )
    if not confirm:
        if shipped:
            report.notes.append(
                "Remove access for user 0. The factory copy remains. Restoring access "
                "cannot restore deleted local data."
            )
            if data["status"] == "tested":
                report.notes.append(
                    "Removal tested on a documented configuration only."
                )
            else:
                report.notes.append("Removal untested. Check dependencies first.")
        else:
            report.notes.append("Uninstall this app for user 0. Reinstall separately.")
        report.notes.append("Local data will be permanently deleted.")
        report.notes.append(
            f"Nothing was changed. Repeat with --review {data['review']} --confirm."
        )
        return report

    action = "uninstall-profile" if shipped else "uninstall"
    record_change(data, action, "pending")
    outcome, recovery = removal_result(device, package, version, shipped)
    data.update(outcome=outcome, recovery=recovery)
    undo = None
    if recovery:
        undo = (
            f"adb -s {shlex.quote(device.serial)} shell cmd package "
            f"install-existing --user 0 {package}"
        )
        report.notes.append("Only app access can be restored. Local data stays lost.")
    record_change(data, action, outcome, undo=undo, recovery=recovery)
    report.notes.append(
        {
            "removed": "Verified removal from user 0.",
            "refused": "Android refused removal. Check the phone.",
            "uncertain": "Removal could not be verified. Check Apps before retrying.",
        }[outcome]
    )
    return report


def reset_result(device, package):
    # Diskstats is cached. Only report Android's acknowledgement, never infer
    # a reset or reclaimed space from a size change.
    try:
        output = device.shell(
            f"pm clear --user 0 {package}", tolerate_failure=True
        ).strip()
    except AdbError:
        return "uncertain"
    if output == apps.SUCCESS:
        return "cleared"
    if output == "Failed" or output.startswith("Failure"):
        return "refused"
    return "uncertain"


def clear_data(device, package, confirm, review):
    size = apps.cached_sizes(device).get(package)
    estimates = dict(
        data_bytes=apps.estimate(size.data) if size else None,
        cache_bytes=apps.estimate(size.cache) if size else None,
    )
    data = review_target(
        device, package, "clear-data", confirm, review, extra=estimates
    )
    report = Report("Reset app in primary Android profile (user 0)", data=data)
    report.tables.append(
        Table(
            "Selected app and estimated storage before reset",
            [
                Column("Phone"),
                Column("App"),
                Column("Package"),
                Column("Version code"),
                Column("Data", BYTES),
                Column("Cache", BYTES),
            ],
            [
                [
                    device.serial,
                    data["name"],
                    package,
                    data["version_code"],
                    data["data_bytes"],
                    data["cache_bytes"],
                ]
            ],
        )
    )
    report.notes.append(
        "Android usually updates estimates daily. A dash means unavailable."
    )
    if not confirm:
        report.notes.append(
            "The app stays installed. Reset permanently deletes local accounts, "
            "settings, offline content and cache. This cannot be undone."
        )
        report.notes.append(
            f"Nothing was changed. Repeat with --review {data['review']} --confirm."
        )
        return report

    record_change(data, "clear-data", "pending")
    outcome = reset_result(device, package)
    data.update(outcome=outcome, recovery=False)
    record_change(data, "clear-data", outcome)
    report.notes.append(
        {
            "cleared": "Android reported a successful reset. Deleted data cannot be recovered.",
            "refused": "Android refused the reset. Check the phone.",
            "uncertain": "Reset could not be verified. Check the app before retrying.",
        }[outcome]
    )
    return report
