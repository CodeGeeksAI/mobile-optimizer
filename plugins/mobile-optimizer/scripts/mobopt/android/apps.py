"""Apps: which ones take space and are never opened, and how to remove them."""

from __future__ import annotations

import re
import shlex
from datetime import datetime

from mobopt import rules, runlog
from mobopt.android import security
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


def list_packages(device, flag: str) -> dict[str, str | None]:
    """Installed packages with the app that installed each one.

    `flag` is -3 for apps the user installed, -s for apps shipped with the phone.
    """
    packages = {}
    for line in device.shell(f"pm list packages {flag} -i").splitlines():
        match = re.match(r"package:(\S+)\s+installer=(\S+)", line)
        if match:
            packages[match[1]] = None if match[2] == "null" else match[2]
    return packages


def parse_last_used(usagestats_dump: str) -> dict[str, str]:
    """Most recent `lastTimeUsed` of each package; never-opened apps are left out."""
    last_used = {}
    for package, moment in USAGE_LINE.findall(usagestats_dump):
        if not moment.startswith(NEVER_USED_PREFIX):
            last_used[package] = max(moment, last_used.get(package, ""))
    return last_used


def days_since(moment: str | None, now: datetime) -> int | None:
    if moment is None:
        return None
    return (now - datetime.strptime(moment, PHONE_TIME_FORMAT)).days


def protected_reason(device, package: str) -> str | None:
    """Why a package must never be removed, or None when removal is allowed."""
    protected = rules.protected_packages()
    if package in protected["packages"]:
        return "the phone needs it to work"
    if package.startswith(tuple(protected["prefixes"])):
        return "it belongs to a protected system family"
    keyboard = read_settings(device, "secure", ["default_input_method"])
    if package == (keyboard["default_input_method"] or "").split("/")[0]:
        return "it is the keyboard in use"
    home_lines = device.shell(HOME_ACTIVITY_COMMAND).strip().splitlines()
    if home_lines and package == home_lines[-1].split("/")[0]:
        return "it is the home screen in use"
    return None


def app_rows(packages, sizes, last_used, now, unused_days: int) -> list[list]:
    rows = []
    for package in packages:
        size = sizes.get(package)
        idle_days = days_since(last_used.get(package), now)
        if idle_days is not None and idle_days < unused_days:
            continue
        rows.append(
            [
                package,
                size.total if size else None,
                size.data if size else None,
                size.cache if size else None,
                last_used.get(package, "never"),
                idle_days,
            ]
        )
    return sorted(rows, key=lambda row: row[1] or 0, reverse=True)


def heaviest_shipped(shipped, sizes, last_used) -> list[list]:
    """Preinstalled apps holding the most data and cache."""
    held = sorted(
        (
            (sizes[package].data + sizes[package].cache, package)
            for package in shipped
            if package in sizes
        ),
        reverse=True,
    )
    return [
        [
            package,
            sizes[package].data,
            sizes[package].cache,
            last_used.get(package, "never"),
        ]
        for held_bytes, package in held[:SHIPPED_ROWS]
        if held_bytes
    ]


def list_apps(device, unused_days: int) -> Report:
    installed = list_packages(device, "-3")
    shipped = list_packages(device, "-s")
    sizes = read_diskstats(device).packages
    last_used = parse_last_used(
        device.shell("dumpsys usagestats", timeout=USAGESTATS_TIMEOUT_SECONDS)
    )
    now = phone_now(device)
    manufacturer = read_properties(device, ["ro.product.manufacturer"])
    removable = rules.vendor_rules(manufacturer["ro.product.manufacturer"]).get(
        "removable_packages", []
    )
    preinstalled_rows = [
        [
            entry["package"],
            entry["name"],
            sizes[entry["package"]].total if entry["package"] in sizes else None,
            last_used.get(entry["package"], "never"),
            "yes" if entry["verified"] else "no",
            entry["note"],
        ]
        for entry in removable
        if entry["package"] in shipped
    ]
    filter_note = f" not opened for {unused_days} days or more" if unused_days else ""
    report = Report("Apps report")
    report.tables = [
        Table(
            f"Apps you installed{filter_note}, largest first",
            [
                Column("Package"),
                Column("Total", BYTES),
                Column("Data", BYTES),
                Column("Cache", BYTES),
                Column("Last opened"),
                Column("Days idle", NUMBER),
            ],
            app_rows(installed, sizes, last_used, now, unused_days),
        ),
        Table(
            "Preinstalled apps that can be removed from your profile",
            [
                Column("Package"),
                Column("Name"),
                Column("Total", BYTES),
                Column("Last opened"),
                Column("Removal tested"),
                Column("Note"),
            ],
            preinstalled_rows,
        ),
        Table(
            "Preinstalled apps holding the most data",
            [
                Column("Package"),
                Column("Data", BYTES),
                Column("Cache", BYTES),
                Column("Last opened"),
            ],
            heaviest_shipped(shipped, sizes, last_used),
        ),
    ]
    report.notes += [
        "Sizes come from Android's daily accounting and can be a day old.",
        "'never' means not opened within the usage history Android keeps.",
    ]
    return report


def require_installed(device, package: str) -> bool:
    """Validate the package and return True when it shipped with the phone."""
    if not PACKAGE_NAME.fullmatch(package):
        raise OptimizerError(f"not a package name: {package}")
    if package in list_packages(device, "-s"):
        return True
    if package in list_packages(device, "-3"):
        return False
    raise OptimizerError(f"{package} is not installed for this user")


def run_package_command(device, command: str) -> None:
    output = device.shell(command, tolerate_failure=True).strip()
    if SUCCESS not in output.splitlines():
        raise OptimizerError(f"`{command}` failed: {output}")


def uninstall(
    device, package: str, confirm: bool, *, expected_identity: dict | None = None
) -> Report:
    if expected_identity is not None:
        if device.shell("am get-current-user").strip() != "0":
            raise OptimizerError(
                "switch to the primary personal profile (user 0) before removing the app"
            )
    shipped = require_installed(device, package)
    reason = protected_reason(device, package)
    if reason:
        raise OptimizerError(f"refusing to remove {package}: {reason}")
    quoted = shlex.quote(package)
    if expected_identity is not None:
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
            undo = (
                f"adb -s {serial} shell cmd package install-existing --user 0 {quoted}"
            )
            effect += " The factory copy remains. The undo restores app access only."
    elif shipped:
        command = f"pm uninstall --user 0 {quoted}"
        undo = f"adb shell cmd package install-existing {package}"
        effect = "Removed from your profile only; the factory copy stays on the phone."
    else:
        command = f"pm uninstall {quoted}"
        undo = None
        effect = "App and its data deleted; reinstall it from the store to get it back."
    report = Report(f"Uninstall {package}")
    report.notes.append(effect)
    report.notes.append(f"Undo: {undo or 'not possible, the app data is lost'}")
    if not confirm:
        report.notes.append(
            "Nothing was changed. Run the same command with --confirm to apply."
        )
        return report
    if expected_identity is not None:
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


def clear_data(device, package: str, confirm: bool) -> Report:
    require_installed(device, package)
    reason = protected_reason(device, package)
    if reason:
        raise OptimizerError(f"refusing to clear {package}: {reason}")
    size = read_diskstats(device).packages.get(package)
    report = Report(f"Clear data of {package}")
    report.tables.append(
        Table(
            "Stored now",
            [Column("Data", BYTES), Column("Cache", BYTES)],
            [[size.data, size.cache]] if size else [],
        )
    )
    report.notes.append(
        "The app goes back to its just-installed state: accounts, settings and "
        "offline content inside it are deleted. This cannot be undone."
    )
    if not confirm:
        report.notes.append(
            "Nothing was changed. Run the same command with --confirm to apply."
        )
        return report
    run_package_command(device, f"pm clear {shlex.quote(package)}")
    runlog.record(device.serial, "clear-data", f"data of {package} cleared", None)
    report.notes.append("Done.")
    return report
