"""Connection check: is adb installed, is a phone attached and authorized."""

from __future__ import annotations

from mobopt.android.adb import (
    READY_STATE,
    AdbError,
    attached_devices,
    run_adb,
    select_device,
    state_hint,
)
from mobopt.android.disk import data_partition
from mobopt.android.system import read_battery, read_properties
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
    adb_version = run_adb(["version"]).splitlines()[0]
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
    try:
        device = select_device(serial)
    except AdbError as problem:
        report.notes.append(f"Not ready: {problem}")
        return report
    properties = read_properties(device, list(PROPERTIES.values()))
    total, free = data_partition(device)
    rows = [[label, properties[name]] for label, name in PROPERTIES.items()]
    rows.append(["Serial", device.serial])
    rows.append(["Battery", f"{read_battery(device).get('level', '?')}%"])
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
