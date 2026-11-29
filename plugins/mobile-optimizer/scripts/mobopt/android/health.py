"""Health check: signs that the phone is tampered with, outdated or worn. Read-only."""

from __future__ import annotations

from datetime import datetime

from mobopt.android.apps import list_packages
from mobopt.android.disk import data_partition
from mobopt.android.system import (
    phone_now,
    read_battery,
    read_properties,
    read_settings,
)
from mobopt.render import Column, Report, Table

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
BATTERY_HEALTH_GOOD = "2"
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


def patch_check(properties: dict[str, str], now: datetime) -> list:
    patch = properties[SECURITY_PATCH]
    if not patch:
        return ["Security patch", "unknown", INFO, "the phone does not report it"]
    age = (now - datetime.strptime(patch, "%Y-%m-%d")).days
    return [
        "Security patch",
        f"{patch} ({age} days old)",
        WARNING if age > PATCH_WARNING_DAYS else OK,
        "check Settings > Software update",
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


def battery_checks(device) -> list[list]:
    battery = read_battery(device)
    celsius = int(battery.get("temperature", "0")) / 10
    healthy = battery.get("health") == BATTERY_HEALTH_GOOD
    return [
        [
            "Battery health",
            "good" if healthy else f"code {battery.get('health', '?')}",
            OK if healthy else WARNING,
            "as reported by the battery controller",
        ],
        [
            "Battery temperature",
            f"{celsius:.1f} C",
            WARNING if celsius > HOT_BATTERY_CELSIUS else OK,
            f"above {HOT_BATTERY_CELSIUS} C the phone slows down to protect itself",
        ],
    ]


def storage_check(device) -> list:
    total, free = data_partition(device)
    percent = free * 100 // total
    return [
        "Free storage",
        f"{percent}%",
        WARNING if percent < LOW_STORAGE_PERCENT else OK,
        f"below {LOW_STORAGE_PERCENT}% Android slows down and updates fail",
    ]


def uptime_check(device) -> list:
    days = int(float(device.shell("cat /proc/uptime").split()[0]) // SECONDS_PER_DAY)
    return [
        "Days since restart",
        days,
        INFO if days > RESTART_ADVICE_DAYS else OK,
        "a restart clears leaked memory and stuck services",
    ]


def health_report(device) -> Report:
    properties = read_properties(
        device, [VERIFIED_BOOT, BOOTLOADER_LOCKED, SECURITY_PATCH]
    )
    rows = [
        *boot_checks(properties),
        patch_check(properties, phone_now(device)),
        *settings_checks(device),
        sideloaded_check(device),
        *battery_checks(device),
        storage_check(device),
        uptime_check(device),
    ]
    report = Report("Health check")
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
    report.notes.append(
        "This is a set of quick indicators, not a malware scan or a forensic analysis."
    )
    return report
