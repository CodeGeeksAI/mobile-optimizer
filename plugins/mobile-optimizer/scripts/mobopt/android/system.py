"""Small facts read from the phone: properties, battery, clock, settings."""

from __future__ import annotations

from datetime import datetime

PHONE_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
UNSET_SETTING = "null"


def read_properties(device, names: list[str]) -> dict[str, str]:
    output = device.shell("; ".join(f"getprop {name}" for name in names))
    values = output.split("\n")
    return {name: value.strip() for name, value in zip(names, values)}


def read_settings(device, namespace: str, names: list[str]) -> dict[str, str | None]:
    """Read settings; a setting never written by the user comes back as None."""
    output = device.shell(
        "; ".join(f"settings get {namespace} {name}" for name in names)
    )
    values = (value.strip() for value in output.split("\n"))
    return {
        name: None if value in ("", UNSET_SETTING) else value
        for name, value in zip(names, values)
    }


def read_battery(device) -> dict[str, str]:
    """`dumpsys battery` as a dictionary, for example {"level": "85"}."""
    pairs = (
        line.split(":", 1) for line in device.shell("dumpsys battery").splitlines()
    )
    return {pair[0].strip(): pair[1].strip() for pair in pairs if len(pair) == 2}


def phone_now(device) -> datetime:
    """Current time on the phone, in the phone's own time zone."""
    text = device.shell("date '+%Y-%m-%d %H:%M:%S'").strip()
    return datetime.strptime(text, PHONE_TIME_FORMAT)
