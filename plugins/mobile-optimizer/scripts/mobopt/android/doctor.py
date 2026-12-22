"""Connection check: is adb installed, is a phone attached and authorized."""

from __future__ import annotations

from mobopt.android.adb import (
    READY_STATE,
    AdbError,
    attached_devices,
    choose_device,
    run_adb,
    state_hint,
)
from mobopt.android.disk import data_partition
from mobopt.android.system import battery_charge, read_battery, read_properties
from mobopt.render import BYTES, Column, Report, Table

PROPERTIES = {
    "Manufacturer": "ro.product.manufacturer",
    "Model": "ro.product.model",
    "Android version": "ro.build.version.release",
    "API level": "ro.build.version.sdk",
    "Security patch": "ro.build.version.security_patch",
}


def doctor(serial: str | None) -> Report:
    report = Report("Connection check")
    adb_version = run_adb(["version"]).partition("\n")[0]
    if not adb_version:
        raise AdbError("cannot read adb version; check Android platform-tools")
    report.notes.append(f"adb found: {adb_version}")
    attached = attached_devices()
    report.tables.append(
        Table(
            "Attached devices",
            [Column("Serial"), Column("State"), Column("What to do")],
            [
                [
                    device.serial,
                    device.state,
                    "ready"
                    if device.state == READY_STATE
                    else state_hint(device.state),
                ]
                for device in attached
            ],
        )
    )
    devices = [{"serial": item.serial, "state": item.state} for item in attached]
    try:
        device = choose_device(attached, serial)
    except AdbError as problem:
        report.data = {"status": problem.code, "devices": devices}
        report.notes.append(f"Not ready: {problem}")
        return report
    properties = read_properties(device, list(PROPERTIES.values()))
    if len(properties) != len(PROPERTIES):
        raise AdbError("incomplete phone properties; reconnect the phone")
    try:
        total, free = data_partition(device)
        if not total:
            total = free = None
    except (AdbError, ValueError):
        total = free = None
    try:
        battery = battery_charge(read_battery(device))
    except AdbError:
        # A failed last read can also mean the cable was unplugged.
        choose_device(attached_devices(), device.serial)
        battery = None
    report.data = {
        "status": "ready",
        "devices": devices,
        "phone": {
            "serial": device.serial,
            "model": properties["ro.product.model"],
            "manufacturer": properties["ro.product.manufacturer"],
            "android": properties["ro.build.version.release"],
            "api_level": properties["ro.build.version.sdk"],
            "security_patch": properties["ro.build.version.security_patch"],
            "adb_version": adb_version.removeprefix("Android Debug Bridge version "),
            "battery": battery,
            "total": total,
            "free": free,
        },
    }
    rows = [[label, properties[name]] for label, name in PROPERTIES.items()]
    rows.append(["Serial", device.serial])
    rows.append(["Battery", f"{battery if battery is not None else '?'}%"])
    report.tables.append(Table("Phone", [Column("Item"), Column("Value")], rows))
    report.tables.append(
        Table(
            "Storage",
            [Column("Total", BYTES), Column("Free", BYTES)],
            [[total, free]],
        )
    )
    report.notes.append("Ready: the phone answers adb commands.")
    return report
