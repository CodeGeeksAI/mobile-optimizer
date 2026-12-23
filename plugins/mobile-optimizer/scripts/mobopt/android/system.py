"""Small facts read from the phone: properties, battery, clock, settings."""

from __future__ import annotations

import re
from datetime import datetime

from mobopt.android.disk import KILOBYTE

PHONE_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
UNSET_SETTING = "null"


def read_properties(device, names: list[str]) -> dict[str, str]:
    output = device.shell("; ".join(f"getprop {name}" for name in names))
    values = output.split("\n")
    return {name: value.strip() for name, value in zip(names, values)}


def read_settings(
    device, namespace: str, names: list[str], *, skip_blank: bool = False
) -> dict[str, str | None]:
    """Read settings; a setting never written by the user comes back as None."""
    output = device.shell(
        "; ".join(f"settings get {namespace} {name}" for name in names)
    )
    values = (value.strip() for value in output.split("\n"))
    return {
        name: None if value in ("", UNSET_SETTING) else value
        for name, value in zip(names, values)
        if value or not skip_blank
    }


def read_battery(device) -> dict[str, str]:
    """`dumpsys battery` as a dictionary, for example {"level": "85"}."""
    pairs = (
        line.split(":", 1) for line in device.shell("dumpsys battery").splitlines()
    )
    return {pair[0].strip(): pair[1].strip() for pair in pairs if len(pair) == 2}


def battery_charge(battery: dict[str, str]) -> int | None:
    level = battery.get("level", "")
    if level.isascii() and level.isdigit() and len(level) <= 3 and int(level) <= 100:
        return int(level)
    return None


def battery_temperature(battery: dict[str, str]) -> float | None:
    """Android reports tenths of a degree. Missing and zero are different."""
    raw = battery.get("temperature", "")
    digits = raw.removeprefix("-")
    if digits.isascii() and digits.isdigit() and len(digits) <= 4:
        celsius = int(raw) / 10
        if -100 <= celsius <= 150:
            return celsius
    return None


def phone_now(device) -> datetime:
    """Current time on the phone, in the phone's own time zone."""
    text = device.shell("date '+%Y-%m-%d %H:%M:%S'").strip()
    return datetime.strptime(text, PHONE_TIME_FORMAT)


def read_memory(device) -> dict[str, int]:
    """Parse /proc/meminfo in bytes. Retain independent, valid readings."""
    values = re.findall(
        r"^(\w+):[ \t]+([0-9]{1,13}) kB$",
        device.shell("cat /proc/meminfo"),
        re.MULTILINE,
    )
    info = {
        name: int(kb) * KILOBYTE for name, kb in values if int(kb) * KILOBYTE < 2**53
    }
    for total, available in (("MemTotal", "MemAvailable"), ("SwapTotal", "SwapFree")):
        if total in info and info.get(available, 0) > info[total]:
            info.pop(available)
    if info.get("MemTotal") == 0:
        del info["MemTotal"]
    return info
