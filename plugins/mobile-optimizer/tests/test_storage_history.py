import json
from datetime import datetime, timezone

from fakes import FakePhone
from mobopt import cli, storage_history
from mobopt.android import storage
from mobopt.assistant import context


def test_saved_storage_uses_latest_measurement_per_exact_serial(
    monkeypatch, optimizer_home, capsys
):
    first = FakePhone()
    first.serial = "test:phone"
    second = FakePhone(files={"/sdcard/demo.jpg": b"data"})
    second.serial = "test_phone"

    def run(serial, mode):
        assert cli.main(["--serial", serial, "--json", "storage", mode]) == 0
        return json.loads(capsys.readouterr().out)["data"]

    def should_not_open_adb(serial):
        raise AssertionError(f"asked adb for {serial}")

    monkeypatch.setattr(cli, "select_device", should_not_open_adb)
    assert run(first.serial, "--saved") == {"serial": first.serial, "report": None}
    monkeypatch.setattr(
        cli, "select_device", lambda serial: first if serial == first.serial else second
    )
    original = run(first.serial, "--save")
    other = run(second.serial, "--save")
    # Write an older report after the newest one to simulate an out-of-order writer.
    old = storage.storage_report(first, "/sdcard/", top=1)
    old.data["measured_at"] = datetime(2026, 1, 1, tzinfo=timezone.utc).isoformat()
    storage_history.save(old)
    monkeypatch.setattr(cli, "select_device", should_not_open_adb)
    assert run(first.serial, "--saved")["report"] == original
    assert run(second.serial, "--saved")["report"] == other
    paths = list((optimizer_home / "storage-reports").glob("*/*.json"))
    assert len(paths) == 3
    assert all(path.stat().st_mode & 0o077 == 0 for path in paths)


def test_historical_measurement_context_uses_date_and_keeps_paths_local():
    report = storage.storage_report(
        FakePhone(files={"/sdcard/private.jpg": b"data"}), "/sdcard/", top=1
    )
    shared = context(
        {
            "question": "How much free space did I have?",
            "report": {**report.data, "historical": True},
        }
    )
    assert shared["historical"]
    assert shared["measured_at"] == report.data["measured_at"]
    assert "private.jpg" not in repr(shared)
    assert "FAKE123" not in repr(shared)
