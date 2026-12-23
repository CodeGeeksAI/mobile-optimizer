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


def test_storage_cli_scope_and_ranking_survive_offline(
    monkeypatch, optimizer_home, capsys
):
    folder = "/sdcard/Trip photos"
    phone = FakePhone(
        files={
            f"{folder}/one.jpg": b"1",
            f"{folder}/two.jpg": b"22",
            "/sdcard/elsewhere.jpg": b"333",
        }
    )
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)

    def run(*options):
        args = ["--serial", phone.serial, "--json", "storage", *options]
        assert cli.main(args) == 0
        return json.loads(capsys.readouterr().out)["data"]

    default = run()
    assert (default["root"], default["top"], default["files"]["count"]) == (
        "/sdcard/",
        20,
        3,
    )
    custom = run(f"--root={folder}", "--top=1", "--save")
    assert (custom["root"], custom["top"]) == (folder + "/", 1)
    assert custom["files"]["count"] == 2
    assert [row["path"] for row in custom["files"]["largest"]] == [f"{folder}/two.jpg"]
    assert custom["total_bytes"] == default["total_bytes"]
    assert custom["android_categories"] == default["android_categories"]
    empty = run("--root=/storage/Example/Empty", "--top=0")
    assert empty["files"]["count"] == 0 and empty["files"]["status"] == "complete"
    monkeypatch.setattr(cli, "select_device", None)
    assert run("--saved")["report"] == custom


def test_storage_invalid_scope_does_not_scan_or_save(
    monkeypatch, optimizer_home, capsys
):
    phone = FakePhone()
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    for option in (
        "--root=/data",
        "--root=/sdcard/../data",
        "--root=/sdcard/a\nb",
        "--top=-1",
    ):
        assert cli.main(["storage", option, "--save"]) == 2
        assert capsys.readouterr().err.startswith("error:")
    assert not phone.commands
    assert not (optimizer_home / "storage-reports").exists()


def test_legacy_storage_limit_comes_from_heading_not_row_count(optimizer_home):
    report = storage.storage_report(FakePhone(), "/sdcard/Trip photos", top=42)
    del report.data["top"]
    storage_history.save(report)
    latest = storage_history.latest(report.data["serial"]).data["report"]
    assert latest["top"] == 42
    assert latest["files"]["largest"] == []
