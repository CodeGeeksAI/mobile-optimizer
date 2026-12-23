"""Health check: signs that the phone is tampered with, outdated or worn. Read-only."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone

from mobopt import diagnostic_history
from mobopt.android.adb import AdbError
from mobopt.android.apps import list_packages
from mobopt.android.disk import data_partition
from mobopt.android.system import (
    battery_charge,
    battery_temperature,
    phone_now,
    read_battery,
    read_memory,
    read_properties,
    read_settings,
)
from mobopt.render import Column, Report, Table, human_size

OK = "ok"
WARNING = "warning"
INFO = "info"
VERIFIED_BOOT = "ro.boot.verifiedbootstate"
BOOTLOADER_LOCKED = "ro.boot.flash.locked"
SECURITY_PATCH = "ro.build.version.security_patch"
PATCH_WARNING_DAYS = 180
LOW_STORAGE_PERCENT = 10
RESTART_ADVICE_DAYS = 14
HOT_BATTERY_CELSIUS = 45
BATTERY_HEALTH_GOOD = 2
UNAVAILABLE = "unavailable"
SECONDS_PER_DAY = 86400
# Installers that are an app store; anything else was installed by hand.
STORE_INSTALLERS = {
    "com.android.vending",
    "com.sec.android.app.samsungapps",
    "com.amazon.venezia",
    "com.huawei.appmarket",
    "com.xiaomi.mipicks",
    "com.heytap.market",
    "org.fdroid.fdroid",
}


def boot_checks(properties: dict[str, str]) -> list[list]:
    state = properties[VERIFIED_BOOT]
    locked = properties[BOOTLOADER_LOCKED]
    return [
        [
            "Verified boot",
            state or "unknown",
            OK if state == "green" else WARNING,
            "green means the system software is the manufacturer's, unmodified",
        ],
        [
            "Bootloader",
            {"1": "locked", "0": "unlocked"}.get(locked, "unknown"),
            WARNING if locked == "0" else OK if locked == "1" else INFO,
            "an unlocked bootloader lets anyone with the phone replace the system",
        ],
    ]


def settings_checks(device) -> list[list]:
    secure = read_settings(device, "secure", ["enabled_accessibility_services"])
    services = secure["enabled_accessibility_services"]
    wireless = read_settings(device, "global", ["adb_wifi_enabled"])["adb_wifi_enabled"]
    return [
        [
            "Accessibility services",
            services.replace(":", ", ") if services else "none",
            INFO if services else OK,
            "these apps can read the screen and act for you; keep only those you know",
        ],
        [
            "Wireless debugging",
            "on" if wireless == "1" else "off",
            WARNING if wireless == "1" else OK,
            "turn it off when not in use",
        ],
    ]


def sideloaded_check(device) -> list:
    installed = list_packages(device, "-3")
    by_hand = sorted(
        package
        for package, installer in installed.items()
        if installer not in STORE_INSTALLERS
    )
    return [
        "Apps installed outside a store",
        ", ".join(by_hand) or "none",
        INFO if by_hand else OK,
        "apps from outside a store get no automatic review or updates",
    ]


@dataclass(frozen=True)
class Reading:
    name: str
    value: int | float | None
    status: str
    display: str | int
    advice: str

    def row(self) -> list:
        return [self.name, self.display, self.status, self.advice]


def missing(name: str, display: str = "Unavailable") -> Reading:
    return Reading(
        name,
        None,
        UNAVAILABLE,
        display,
        "reading unavailable; check the phone and try again",
    )


def patch_check(patch: date | None, now: datetime | None) -> Reading:
    name = "Security patch"
    if not now or not patch:
        return missing(name, str(patch) if patch else "Unavailable")
    age = (now.date() - patch).days
    if age < 0:
        return missing(name, str(patch))
    return Reading(
        name,
        age,
        WARNING if age > PATCH_WARNING_DAYS else OK,
        f"{patch} ({age} days old)",
        "check Settings > Software update",
    )


def condition_check(battery: dict[str, str]) -> Reading:
    name = "Battery health"
    raw = battery.get("health")
    # Android reports 1 for unknown. Do not treat unknown vendor codes as wear.
    if raw not in ("2", "3", "4", "5", "6", "7"):
        return missing(name)
    good = int(raw) == BATTERY_HEALTH_GOOD
    return Reading(
        name,
        int(raw),
        OK if good else WARNING,
        "good" if good else f"code {raw}",
        "reported by the controller" if good else "check the battery in Settings",
    )


def temperature_check(battery: dict[str, str]) -> Reading:
    name = "Battery temperature"
    celsius = battery_temperature(battery)
    if celsius is None:
        return missing(name)
    hot = celsius > HOT_BATTERY_CELSIUS
    return Reading(
        name,
        celsius,
        WARNING if hot else OK,
        f"{celsius:.1f} C",
        "pause heavy tasks and let the phone cool" if hot else "check again under load",
    )


def storage_check(total: int, free: int) -> Reading:
    name = "Free storage"
    if not total:
        return missing(name)
    percent = free * 100 // total
    return Reading(
        name,
        free,
        WARNING if percent < LOW_STORAGE_PERCENT else OK,
        f"{percent}%",
        "leave space for downloads and software updates",
    )


def uptime_check(device) -> Reading:
    name = "Days since restart"
    seconds = float(device.shell("cat /proc/uptime").split()[0])
    if seconds < 0:
        return missing(name)
    days = int(seconds // SECONDS_PER_DAY)
    return Reading(
        name,
        days,
        INFO if days > RESTART_ADVICE_DAYS else OK,
        days,
        "consider a restart if the phone feels slow",
    )


def summary_extras(device, battery: dict[str, str]) -> dict[str, Reading]:
    charge = battery_charge(battery)
    try:
        memory = read_memory(device).get("MemAvailable")
    except (AdbError, ValueError):
        memory = None
    return {
        "charge_percent": missing("Charge")
        if charge is None
        else Reading("Charge", charge, INFO, f"{charge}%", "charge when needed"),
        "available_ram_bytes": missing("Available RAM")
        if memory is None
        else Reading(
            "Available RAM",
            memory,
            INFO,
            human_size(memory),
            "repeat the reading if apps feel slow",
        ),
    }


def health_report(device, *, summary: bool = False) -> Report:
    measured_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fields = (
        [SECURITY_PATCH]
        if summary
        else [VERIFIED_BOOT, BOOTLOADER_LOCKED, SECURITY_PATCH]
    )
    try:
        properties = read_properties(device, fields)
    except AdbError:
        if not summary:
            raise
        properties = {}
    try:
        patch = date.fromisoformat(properties.get(SECURITY_PATCH, ""))
    except ValueError:
        patch = None
    try:
        now = phone_now(device) if patch else None
    except (AdbError, ValueError):
        now = None
    try:
        battery = read_battery(device)
    except AdbError:
        battery = {}
    try:
        storage = storage_check(*data_partition(device))
    except (AdbError, ValueError):
        storage = missing("Free storage")
    try:
        uptime = uptime_check(device)
    except (AdbError, ValueError, IndexError, OverflowError):
        uptime = missing("Days since restart")

    checks = {
        "patch_age_days": patch_check(patch, now),
        "battery_condition": condition_check(battery),
        "temperature_c": temperature_check(battery),
        "free_bytes": storage,
        "uptime_days": uptime,
    }
    rows = []
    report = Report("Health summary" if summary else "Health check")
    if summary:
        checks.update(summary_extras(device, battery))
        report.data = {
            "serial": device.serial,
            "measured_at": measured_at,
            "security_patch": str(patch) if patch else None,
            **{
                key: {"value": item.value, "status": item.status}
                for key, item in checks.items()
            },
        }
        report.notes.append(f"Measured {measured_at}.")
    else:
        rows.extend(boot_checks(properties))
        rows.append(checks.pop("patch_age_days").row())
        rows.extend(settings_checks(device))
        rows.append(sideloaded_check(device))
        sample = dict(
            measured_at=measured_at,
            temperature_c=checks["temperature_c"].value,
            free_bytes=storage.value,
        )
        if not diagnostic_history.save(device.serial, "health", sample):
            report.notes.append("Diagnostic history could not be saved.")
        report.notes.append(
            "This is a set of quick indicators, not a malware scan or a forensic analysis."
        )
    rows.extend(item.row() for item in checks.values())
    report.tables.append(
        Table(
            "Checks",
            [
                Column("Check"),
                Column("Value"),
                Column("Status"),
                Column("Why it matters"),
            ],
            rows,
        )
    )
    return report
