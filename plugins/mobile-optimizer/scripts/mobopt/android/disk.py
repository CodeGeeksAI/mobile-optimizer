"""Disk usage as Android accounts for it, and the app cache trim."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError

KILOBYTE = 1024
CATEGORY_LINE = re.compile(r"^([A-Za-z ]+) Size: (\d+)$", re.MULTILINE)
PACKAGE_ARRAYS = {
    "names": "Package Names",
    "app": "App Sizes",
    "data": "App Data Sizes",
    "cache": "Cache Sizes",
}
# Asking for more free space than the phone has makes Android drop every app cache.
TRIM_EVERYTHING = "999G"
TRIM_TIMEOUT_SECONDS = 600


@dataclass(frozen=True)
class PackageSize:
    app: int
    data: int
    cache: int

    @property
    def total(self) -> int:
        return self.app + self.data + self.cache


@dataclass(frozen=True)
class DiskStats:
    categories: dict[str, int]
    packages: dict[str, PackageSize]


def parse_diskstats(text: str) -> DiskStats:
    """Parse `dumpsys diskstats`. Android refreshes these figures about once a day."""
    arrays = {}
    for key, label in PACKAGE_ARRAYS.items():
        match = re.search(rf"^{label}: (\[.*\])$", text, re.MULTILINE)
        arrays[key] = json.loads(match[1]) if match else []
    sizes = zip(arrays["app"], arrays["data"], arrays["cache"])
    packages = {
        name: PackageSize(app, data, cache)
        for name, (app, data, cache) in zip(arrays["names"], sizes)
    }
    categories = {name: int(size) for name, size in CATEGORY_LINE.findall(text)}
    return DiskStats(categories, packages)


def shared_disk(device):
    try:
        text = device.shell("dumpsys diskstats", tolerate_failure=True)
    except (OptimizerError, OSError, ValueError, OverflowError):
        return DiskStats({}, {})
    try:
        return parse_diskstats(text)
    except (ValueError, TypeError):
        # A bad package array does not invalidate the category totals.
        return DiskStats({k: int(v) for k, v in CATEGORY_LINE.findall(text)}, {})


def read_diskstats(device) -> DiskStats:
    return parse_diskstats(device.shell("dumpsys diskstats"))


def read_android_categories(device) -> dict[str, int]:
    """Read cached category bytes independently of the app-size arrays."""
    data = device.shell("dumpsys diskstats", tolerate_failure=True)
    return {name: int(size) for name, size in CATEGORY_LINE.findall(data)}


def data_partition(device) -> tuple[int, int]:
    """Total and free bytes of the user data partition, measured now."""
    fields = device.shell("df -k /data").strip().rpartition("\n")[2].split()
    if len(fields) < 4 or not fields[1].isdigit() or not fields[3].isdigit():
        raise AdbError(f"unexpected `df` output: {fields}")
    total, free = int(fields[1]), int(fields[3])
    if free > total:
        raise AdbError(
            "Android reported more free space than total space; retry the measurement"
        )
    return total * KILOBYTE, free * KILOBYTE


def trim_app_caches(device) -> str:
    """Only acknowledge a completed command. A lost connection proves nothing."""
    try:
        response = device.shell(
            f"pm trim-caches {TRIM_EVERYTHING}", timeout=TRIM_TIMEOUT_SECONDS
        ).strip()
    except (AdbError, OSError) as exc:
        response = str(exc)
    else:
        if response in ("", "Success"):
            return "complete"
    if re.search(
        r"permission deni|securityexception|refused|failure|^error:", response, re.I
    ):
        return "refused"
    return "uncertain"
