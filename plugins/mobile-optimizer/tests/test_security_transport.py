"""The app security and DNS workflows require the selected USB phone."""

import pytest

from mobopt.android import adb


def test_require_usb_checks_the_physical_adb_transport(monkeypatch):
    def run(arguments, **options):
        assert arguments == ["-d", "get-serialno"]
        assert options["timeout"] == 10
        return "FAKE_USB\n"

    monkeypatch.setattr(adb, "run_adb", run)
    adb.require_usb("FAKE_USB")
    with pytest.raises(adb.AdbError, match="selected phone by USB"):
        adb.require_usb("fake-phone.local:5555")


def test_require_usb_reports_unavailable_transport(monkeypatch):
    def unavailable(*args, **kwargs):
        raise adb.AdbError("multiple devices")

    monkeypatch.setattr(adb, "run_adb", unavailable)
    with pytest.raises(adb.AdbError, match="selected phone by USB"):
        adb.require_usb("FAKE_USB")
