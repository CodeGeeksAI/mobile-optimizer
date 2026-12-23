"""Installed apps, cached size estimates, recorded usage and package actions."""

from __future__ import annotations

import re
import shlex
from datetime import datetime, timezone

from mobopt import rules, runlog
from mobopt.android import security
from mobopt.android.adb import AdbError
from mobopt.android.disk import read_diskstats
from mobopt.android.system import (
    PHONE_TIME_FORMAT,
    phone_now,
    read_properties,
    read_settings,
)
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, NUMBER, Column, Report, Table

USAGE_LINE = re.compile(r'package=(\S+) .*?lastTimeUsed="([^"]+)"')
# Android prints the epoch for an app that was never opened.
NEVER_USED_PREFIX = "1970"
PACKAGE_NAME = re.compile(r"[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)+")
HOME_ACTIVITY_COMMAND = (
    "cmd package resolve-activity --brief "
    "-a android.intent.action.MAIN -c android.intent.category.HOME"
)
USAGESTATS_TIMEOUT_SECONDS = 180
SUCCESS = "Success"
SHIPPED_ROWS = 10


def list_packages(device, flag: str, *, primary: bool = False) -> dict[str, str | None]:
    """Installed packages with the app that installed each one.

    `flag` is -3 for apps the user installed, -s for apps shipped with the phone.
    """
    packages = {}
    scope = " --user 0" if primary else ""
    for line in device.shell(f"pm list packages {flag} -i{scope}").splitlines():
        match = re.match(r"package:(\S+)\s+installer=(\S+)", line)
        if match:
            packages[match[1]] = None if match[2] == "null" else match[2]
    return packages


def parse_last_used(usagestats_dump: str) -> dict[str, str]:
    """Most recent `lastTimeUsed` of each package; never-opened apps are left out."""
    last_used = {}
    primary = True
    for line in usagestats_dump.splitlines():
        if user := re.match(r"^\s*user=(\d+)\s*$", line):
            primary = user[1] == "0"
        if not primary or not (record := USAGE_LINE.search(line)):
            continue
        package, moment = record.groups()
        if moment.startswith(NEVER_USED_PREFIX):
            continue
        try:
            datetime.strptime(moment, PHONE_TIME_FORMAT)
        except ValueError:
            continue
        last_used[package] = max(moment, last_used.get(package, ""))
    return last_used


def days_since(moment: str | None, now: datetime) -> int | None:
    if moment is None:
        return None
    return (now - datetime.strptime(moment, PHONE_TIME_FORMAT)).days


PROTECTIONS = {
    "essential": "the phone needs it to work",
    "family": "it belongs to a protected system family",
    "keyboard": "it is the keyboard in use",
    "home": "it is the home screen in use",
}


def active_apps(device) -> tuple[str, str]:
    keyboard = read_settings(device, "secure", ["default_input_method"])
    home_lines = device.shell(HOME_ACTIVITY_COMMAND).strip().splitlines()
    return (
        (keyboard["default_input_method"] or "").split("/")[0],
        home_lines[-1].split("/")[0] if home_lines else "",
    )


def static_protection(package: str, protected: dict) -> str | None:
    if package in protected["packages"]:
        return "essential"
    if package.startswith(tuple(protected["prefixes"])):
        return "family"
    return None


def active_protection(package: str, active: tuple[str, str]) -> str | None:
    if package == active[0]:
        return "keyboard"
    if package == active[1]:
        return "home"
    return None


def protected_reason(device, package: str, *, strict=False) -> str | None:
    """Always re-read live protections for an action, never trust an inventory."""
    reason = static_protection(package, rules.protected_packages())
    if not reason:
        active = active_apps(device)
        reason = active_protection(package, active)
        if (
            strict
            and not reason
            and not all(security.PACKAGE.fullmatch(p) for p in active)
        ):
            raise OptimizerError("cannot verify the active keyboard or home screen")
    return PROTECTIONS[reason] if reason else None


def package_labels(device) -> dict[str, str]:
    # Fetch available labels in one pass, without transferring full package dumps.
    output = device.shell(
        r"dumpsys package packages | grep -E '^  Package \[|^    nonLocalizedLabel=|^[^ ]'",
        tolerate_failure=True,
    )
    labels = {}
    _, _, packages = output.partition("Packages:\n")
    packages = re.split(r"(?m)^\S", packages, maxsplit=1)[0]
    for block in re.split(r"(?m)^  Package \[", packages)[1:]:
        package, _, fields = block.partition("]")
        if name := security.parse_package_metadata(fields)["name"]:
            labels[package] = name
    return labels


def vendor_packages(device) -> dict[str, dict]:
    props = read_properties(device, ["ro.product.manufacturer"])
    vendor = rules.vendor_rules(props["ro.product.manufacturer"])
    return {entry["package"]: entry for entry in vendor.get("removable_packages", [])}


def estimate(value) -> int | None:
    return value if type(value) is int and 0 <= value < 2**53 else None


def cached_sizes(device):
    try:
        return read_diskstats(device).packages
    except (AdbError, ValueError, TypeError):
        return {}


def inventory(device, *, include_labels: bool = True, sizes=None) -> list[dict]:
    if device.shell("am get-current-user").strip() != "0":
        raise OptimizerError("switch to the primary Android profile to list apps")
    installed = list_packages(device, "-3", primary=True)
    shipped = list_packages(device, "-s", primary=True)
    if not shipped:
        raise OptimizerError("Android did not return system apps. Check USB access.")
    if sizes is None:
        sizes = cached_sizes(device)
    last_used = parse_last_used(
        device.shell(
            "dumpsys usagestats",
            timeout=USAGESTATS_TIMEOUT_SECONDS,
            tolerate_failure=True,
        )
    )
    try:
        now = phone_now(device)
    except ValueError:
        now = None
    labels = package_labels(device) if include_labels else {}
    vendor = vendor_packages(device)
    protected = rules.protected_packages()
    active = active_apps(device)
    rows = []
    for package in installed | shipped:
        size = sizes.get(package)
        app = estimate(size.app) if size else None
        data = estimate(size.data) if size else None
        cache = estimate(size.cache) if size else None
        moment = last_used.get(package)
        idle_days = days_since(moment, now) if now else None
        if idle_days is not None and idle_days < 0:
            idle_days = moment = None
        entry = vendor.get(package) if package in shipped else None
        reason = static_protection(package, protected) or active_protection(
            package, active
        )
        status = "installed" if package not in shipped else "unclassified"
        if entry:
            status = "tested" if entry["verified"] else "untested"
        if reason:
            status = "protected"
        rows.append(
            {
                "package": package,
                "name": labels.get(package) or (entry["name"] if entry else None),
                "preinstalled": package in shipped,
                "status": status,
                "protection": reason,
                "note": entry["note"] if entry and not reason else None,
                "note_it": entry.get("note_it") if entry and not reason else None,
                "app_bytes": app,
                "data_bytes": data,
                "cache_bytes": cache,
                "total_bytes": size.total if None not in (app, data, cache) else None,
                "last_used": moment,
                "idle_days": idle_days,
            }
        )
    return sorted(
        rows, key=lambda row: (row["total_bytes"] is None, -(row["total_bytes"] or 0))
    )


def list_apps(
    device, unused_days: int = 0, *, summary: bool = False, sizes=None
) -> Report:
    if unused_days < 0:
        raise OptimizerError("choose a non-negative number of days, or 0 for all apps")
    rows = inventory(device, include_labels=not summary, sizes=sizes)
    shipped = [r for r in rows if r["preinstalled"]]
    installed = [r for r in rows if not r["preinstalled"]]
    unknown = sum(r["idle_days"] is None for r in installed)
    if unused_days:
        installed = [
            r
            for r in installed
            if r["idle_days"] is not None and r["idle_days"] >= unused_days
        ]
    filter_note = (
        f" with at least {unused_days} days since recorded use" if unused_days else ""
    )
    report = Report("Apps report")
    report.notes = [
        "Sizes are cached Android estimates, typically updated daily.",
        f"Usage history is limited. Missing records cannot establish inactivity ({unknown} user apps without an idle estimate).",
        "Removal tests apply only to the configurations described. No change is approved.",
    ]
    if summary:
        measured = [r["total_bytes"] for r in installed if r["total_bytes"] is not None]
        report.data = {
            "matching": len(installed),
            "unknown_usage": unknown,
            "measured": len(measured),
            "estimated_bytes": sum(measured) if measured else None,
            "preinstalled": len(shipped),
            "protected": sum(r["status"] == "protected" for r in rows),
        }
        report.tables = [
            Table(
                "Apps you installed" + filter_note,
                [
                    Column("Matching"),
                    Column("Usage unknown (all)"),
                    Column("With size"),
                    Column("Estimated total", BYTES),
                    Column("Preinstalled (all)"),
                    Column("Protected (all)"),
                ],
                [list(report.data.values())],
            )
        ]
        return report

    report.data = {
        "serial": device.serial,
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "apps": rows if not unused_days else installed + shipped,
    }
    held = sorted(
        [
            r
            for r in shipped
            if r["data_bytes"] is not None
            and r["cache_bytes"] is not None
            and r["data_bytes"] + r["cache_bytes"] > 0
        ],
        key=lambda r: (r["data_bytes"] + r["cache_bytes"], r["package"]),
        reverse=True,
    )
    report.tables = [
        Table(
            f"Apps you installed{filter_note}, largest first",
            [
                Column("Package"),
                Column("Total", BYTES),
                Column("Data", BYTES),
                Column("Cache", BYTES),
                Column("Last recorded use"),
                Column("Days idle", NUMBER),
                Column("Name"),
                Column("App", BYTES),
                Column("Protected because"),
            ],
            [
                [
                    r["package"],
                    r["total_bytes"],
                    r["data_bytes"],
                    r["cache_bytes"],
                    r["last_used"],
                    r["idle_days"],
                    r["name"],
                    r["app_bytes"],
                    PROTECTIONS.get(r["protection"]),
                ]
                for r in installed
            ],
        ),
        Table(
            "Preinstalled apps with vendor evidence or protection",
            [
                Column("Package"),
                Column("Name"),
                Column("Total", BYTES),
                Column("Last recorded use"),
                Column("Removal tested"),
                Column("Note"),
            ],
            [
                [
                    r["package"],
                    r["name"],
                    r["total_bytes"],
                    r["last_used"],
                    {"tested": "yes", "untested": "no", "protected": "protected"}[
                        r["status"]
                    ],
                    PROTECTIONS.get(r["protection"]) or r["note"],
                ]
                for r in shipped
                if r["status"] != "unclassified"
            ],
        ),
        Table(
            "Preinstalled apps holding the most data and cache",
            [
                Column("Package"),
                Column("Data", BYTES),
                Column("Cache", BYTES),
                Column("Last recorded use"),
                Column("Name"),
                Column("Status"),
            ],
            [
                [
                    r["package"],
                    r["data_bytes"],
                    r["cache_bytes"],
                    r["last_used"],
                    r["name"],
                    r["status"],
                ]
                for r in held[:SHIPPED_ROWS]
            ],
        ),
    ]
    return report


def require_installed(device, package: str, *, primary=False) -> bool:
    """Validate the package and return True when it shipped with the phone."""
    if not PACKAGE_NAME.fullmatch(package):
        raise OptimizerError(f"not a package name: {package}")
    if package in list_packages(device, "-s", primary=primary):
        return True
    if package in list_packages(device, "-3", primary=primary):
        return False
    raise OptimizerError(f"{package} is not installed for this user")


def run_package_command(device, command: str) -> None:
    output = device.shell(command, tolerate_failure=True).strip()
    if SUCCESS not in output.splitlines():
        raise OptimizerError(f"`{command}` failed: {output}")


def uninstall(
    device,
    package: str,
    confirm: bool,
    *,
    review=None,
    expected_identity: dict | None = None,
) -> Report:
    if expected_identity is None:
        from mobopt.android import app_change

        return app_change.uninstall(device, package, confirm, review)

    # Report-based security removals have their own evidence and preview.
    if device.shell("am get-current-user").strip() != "0":
        raise OptimizerError(
            "switch to the primary personal profile (user 0) before removing the app"
        )
    shipped = require_installed(device, package)
    reason = protected_reason(device, package)
    if reason:
        raise OptimizerError(f"refusing to remove {package}: {reason}")
    quoted = shlex.quote(package)
    current_identity = security.read_identity(device, package)
    if current_identity != expected_identity:
        raise OptimizerError(
            f"the installed identity of {package} changed or could not be verified. "
            "Create a fresh security report and review the recommendation again."
        )
    version_code = int(expected_identity["version_code"])
    command = f"pm uninstall --user 0 --versionCode {version_code} {quoted}"
    effect = "Uninstalling removes the app and its data from user 0."
    undo = None
    if shipped:
        serial = shlex.quote(device.serial)
        undo = f"adb -s {serial} shell cmd package install-existing --user 0 {quoted}"
        effect += " The factory copy remains. The undo restores app access only."
    report = Report(f"Uninstall {package}")
    report.notes.append(effect)
    report.notes.append(f"Undo: {undo or 'not possible, the app data is lost'}")
    if not confirm:
        report.notes.append(
            "Nothing was changed. Run the same command with --confirm to apply."
        )
        return report
    try:
        runlog.record(
            device.serial, "uninstall started", f"{package} ({command})", None
        )
    except OSError as exc:
        raise OptimizerError(
            "cannot write the local uninstall journal; check its permissions"
        ) from exc
    run_package_command(device, command)
    try:
        runlog.record(
            device.serial, "uninstall", f"{package} removed ({command})", undo
        )
    except OSError as exc:
        raise OptimizerError(
            f"Android removed {package}, but the local journal could not record completion; check its permissions"
        ) from exc
    report.notes.append("Done.")
    return report


def clear_data(device, package: str, confirm: bool, *, review=None) -> Report:
    from mobopt.android import app_change

    return app_change.clear_data(device, package, confirm, review)
