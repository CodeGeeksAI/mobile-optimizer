"""A separate lightweight sample for Overview and Health."""

from datetime import datetime

import pytest
from fakes import FakePhone
from mobopt.android import health
from mobopt.android.adb import AdbError


def sample(**overrides):
    return FakePhone(
        outputs={
            "getprop ro.build.version.security_patch": "2026-01-01",
            "date": "2026-06-30 14:15:00",
            "dumpsys battery": "health: 2\nlevel: 0\ntemperature: 450",
            "df -k /data": "data 1000 900 100",
            "cat /proc/uptime": "1295999.1 1234",
            "cat /proc/meminfo": "MemAvailable: 2048 kB",
            **overrides,
        }
    )


def test_health_summary_at_thresholds_and_only_lightweight_reads():
    phone = sample()
    result = health.health_report(phone, summary=True).data
    assert result["serial"] == phone.serial
    assert datetime.fromisoformat(result["measured_at"]).tzinfo
    assert result["charge_percent"] == {"value": 0, "status": "info"}
    assert result["battery_condition"] == {"value": 2, "status": "ok"}
    assert result["temperature_c"] == {"value": 45, "status": "ok"}
    assert result["free_bytes"] == {"value": 100 * 1024, "status": "ok"}
    assert result["available_ram_bytes"]["value"] == 2048 * 1024
    assert result["uptime_days"] == {"value": 14, "status": "ok"}
    assert result["patch_age_days"] == {"value": 180, "status": "ok"}
    assert sorted(phone.commands) == sorted(
        [
            "getprop ro.build.version.security_patch",
            "date '+%Y-%m-%d %H:%M:%S'",
            "dumpsys battery",
            "df -k /data",
            "cat /proc/uptime",
            "cat /proc/meminfo",
        ]
    )


def test_health_summary_beyond_thresholds():
    phone = sample(
        **{
            "date": "2026-07-01 00:00:00",
            "dumpsys battery": "health: 3\nlevel: 101\ntemperature: 451",
            "df -k /data": "data 1000 901 99",
            "cat /proc/uptime": "1296000.0 0",
        }
    )
    result = health.health_report(phone, summary=True).data
    for field in ("patch_age_days", "battery_condition", "temperature_c", "free_bytes"):
        assert result[field]["status"] == "warning"
    assert result["charge_percent"]["status"] == "unavailable"
    assert result["uptime_days"] == {"value": 15, "status": "info"}


@pytest.mark.parametrize("temperature", ["", "temperature: ?", "temperature: 0"])
def test_health_summary_incomplete_reads(temperature):
    phone = sample(
        **{
            "getprop ro.build.version.security_patch": "unknown",
            "dumpsys battery": f"level: 76\nhealth: 1\n{temperature}",
            "df -k /data": "data 0 0 0",
            "cat /proc/uptime": "nan",
            "cat /proc/meminfo": "MemFree: 2048 kB",
        }
    )
    result = health.health_report(phone, summary=True).data
    assert result["temperature_c"]["value"] == (
        0 if temperature.endswith("0") else None
    )
    assert result["charge_percent"]["value"] == 76
    for field in (
        "patch_age_days",
        "battery_condition",
        "uptime_days",
        "free_bytes",
        "available_ram_bytes",
    ):
        assert result[field] == {"value": None, "status": "unavailable"}


def test_health_summary_failed_battery_read_preserves_ram(monkeypatch):
    def denied(device):
        raise AdbError("simulated failure")

    monkeypatch.setattr(health, "read_battery", denied)
    result = health.health_report(sample(), summary=True).data
    assert result["temperature_c"] == {"value": None, "status": "unavailable"}
    assert result["available_ram_bytes"]["value"] == 2048 * 1024
