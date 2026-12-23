"""Diagnostic history records deliberate measurements, never private inventories."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from mobopt import cli, diagnostic_history as diagnostics, runlog, sessions
from mobopt.android import health, performance
from mobopt.errors import OptimizerError
from test_health_summary import sample
from test_reports import performance_phone, health_phone


def test_offline_profiles_exclude_polls_and_inventory(
    monkeypatch, optimizer_home, capsys
):
    health.health_report(sample(), summary=True)
    assert not (optimizer_home / "diagnostics").exists()
    phone = performance_phone()
    phone.files = {"/sdcard/private.jpg": b"private bytes"}
    reading = performance.report(phone).data
    health.health_report(health_phone())
    cli.run_storage(phone, cli.build_parser().parse_args(["storage", "--save"]))
    monkeypatch.setattr(cli, "select_device", None)
    args = ["--json", "--serial", phone.serial, "diagnostics", "--days", "7"]
    assert cli.main(args) == 0
    output = capsys.readouterr().out
    data = json.loads(output)["data"]
    assert data["retention_days"] == 90
    rows = data["samples"]
    assert sorted(s["source"] for s in rows) == ["health", "performance", "storage"]
    cpu = next(s for s in rows if s["source"] == "performance")
    assert cpu["cpu_percent"] == reading["cpu_percent"]
    assert cpu["available_ram_bytes"] == reading["available_ram_bytes"]
    [path] = list((optimizer_home / "diagnostics").glob("*.sqlite3"))
    assert path.stat().st_mode & 0o077 == 0
    for private in [
        phone.serial,
        "by_memory",
        "private.jpg",
        reading["by_cpu"][0]["name"],
    ]:
        assert private not in output and private.encode() not in path.read_bytes()
    assert cli.main(["diagnostics"]) == 2


def test_retention_utc_boundary_and_separate_policies(
    monkeypatch, optimizer_home, capsys
):
    now = datetime(2026, 11, 6, 12, 0, tzinfo=timezone.utc)
    clock = now - timedelta(days=90, microseconds=1)
    monkeypatch.setattr(diagnostics, "now", lambda: clock)
    for directory in ("storage-reports", "conversations", "trash", "activity"):
        folder = optimizer_home / directory
        folder.mkdir(parents=True)
        (folder / "test").write_text("keep")
    runlog.record("A", "compile", "", None)
    for i, delta in enumerate(
        [
            timedelta(days=90, microseconds=1),
            timedelta(days=90),
            timedelta(days=1),
            timedelta(),
        ]
    ):
        clock = now - delta
        for serial in ("A", "B"):
            assert diagnostics.save(
                serial, "performance", dict(measured_at=clock.isoformat(), free_bytes=i)
            )

    def read(*args):
        assert (
            cli.main(
                [
                    "--serial",
                    "A",
                    "--json",
                    "diagnostics",
                    "--from",
                    "2026-01-01",
                    "--to",
                    "2026-12-31",
                    *args,
                ]
            )
            == 0
        )
        data = json.loads(capsys.readouterr().out)["data"]
        return data["retention_days"], [s["free_bytes"] for s in data["samples"]]

    assert read("--retention", "1") == (90, [1, 2, 3])
    assert read("--retention", "1", "--confirm") == (1, [2, 3])
    assert read() == (1, [2, 3])
    clock += timedelta(microseconds=1)
    assert read("--retention", "365", "--confirm") == (365, [3])
    assert diagnostics.history("B").data["retention_days"] == 90
    assert len(runlog.read_journal("A")) == 1
    assert [p.read_text() for p in optimizer_home.glob("*/test")] == ["keep"] * 4


def test_periods_use_local_midnight_with_missing_and_incomparable_samples(monkeypatch):
    end = datetime(2026, 11, 7, 0, 0).astimezone(timezone.utc)
    monkeypatch.setattr(diagnostics, "now", lambda: end)
    before = dict(
        measured_at=(end - timedelta(microseconds=1)).isoformat(),
        cores=4,
        sample_seconds=2,
        cpu_percent=10,
        free_bytes=2048,
    )
    after = dict(
        measured_at=end.isoformat(),
        cores=8,
        sample_seconds=2,
        cpu_percent=4,
        free_bytes=0,
    )
    assert diagnostics.save("A", "compile", before, after, "partial")
    assert diagnostics.save(
        "A", "kill-background", before, {**after, "cores": 4}, "complete"
    )
    rows = diagnostics.history("A", 7).data
    assert rows["date_from"] == "2026-11-01" and rows["date_to"] == "2026-11-07"
    assert [s["comparable_cpu"] for s in rows["samples"]] == [False, True, False, True]

    def day(date):
        return diagnostics.history("A", date_from=date, date_to=date).data["samples"]

    assert not day("2026-11-05")
    for s in day("2026-11-07"):
        assert not s["comparable_cpu"] and s["temperature_c"] is None
        assert s["phase"] == "after" and s["free_bytes"] == 0
    # A clock moving backwards must not leak future readings into a current period.
    monkeypatch.setattr(diagnostics, "now", lambda: end - timedelta(microseconds=1))
    assert not day("2026-11-07")
    for kwargs in (
        {"retention": 0},
        {"date_from": "2026-03-01"},
        {"date_from": "2026-03-01", "date_to": "2026-02-01"},
    ):
        with pytest.raises(OptimizerError):
            diagnostics.history("A", **kwargs)


def test_same_phone_in_two_customer_sessions(monkeypatch):
    phone = performance_phone()
    performance.report(phone)
    for _ in range(2):
        monkeypatch.setenv(sessions.VARIABLE, sessions.change("begin")["session"])
        with sessions.lease(phone.serial):
            assert not diagnostics.history(phone.serial).data["samples"]
            performance.report(phone)
            assert len(diagnostics.history(phone.serial).data["samples"]) == 1
            work = runlog.home()
        sessions.change("end")
        assert not work.exists()
        monkeypatch.delenv(sessions.VARIABLE)
    sessions.change("personal")
    assert len(diagnostics.history(phone.serial).data["samples"]) == 1


@pytest.mark.parametrize("blocked", [True, False])
def test_cache_comparison_is_independent_of_recovery_journal(optimizer_home, blocked):
    phone = performance_phone(**{"pm trim-caches": "Success"})
    preview = performance.apply(phone, "trim-caches", "", False)
    assert not (optimizer_home / "diagnostics").exists()
    if blocked:
        (optimizer_home / "diagnostics").write_text("blocked")
    result = performance.apply(phone, "trim-caches", "", True, preview.data["review"])
    assert result.data["history_saved"] is not blocked
    assert len(runlog.read_journal(phone.serial)) == 1
    if not blocked:
        before, after = diagnostics.history(phone.serial).data["samples"]
        assert before["phase"] == "before" and after["phase"] == "after"
        assert before["pair"] == after["pair"]
        assert before["free_bytes"] == after["free_bytes"] > 0
        assert before["cpu_percent"] is None
