"""One phone's journal and assistant summaries never include another phone."""

import json

import pytest

from mobopt import activity, profiles, runlog
from mobopt.cli import main


@pytest.mark.parametrize("action", ["move", "trash"])
@pytest.mark.parametrize("removal", ["uncertain", "refused", "retained", "missing"])
def test_incomplete_removals(action, removal):
    row = activity.normalize(
        dict(
            time="2026-03-05 10:00:00",
            action=action,
            detail=json.dumps(
                dict(outcome="copied", removal=removal, selected_bytes=12)
            ),
        )
    )
    assert row["status"] == "partial" and row["removal"] == removal
    assert row["selected_bytes"] == 12 and row["measured_change_bytes"] is None


def test_scoped_journal_and_summary(monkeypatch, capsys):
    # Friendly names AND sanitized directory names collide.
    a, b = "FAKE:A", "FAKE_A"
    for serial in (a, b):
        profiles.saved_profiles(seen=serial, rename=("Camera", serial))
    runlog.record(a, "old", "local detail", "stale command")
    runlog.record(
        b, "unrelated", "other detail", None, outcome="complete", selected_bytes=9000
    )
    runlog.record(
        a,
        "move",
        json.dumps(
            dict(
                outcome="archived",
                removal="refused",
                selected_bytes=100,
                measured_change_bytes=-20,
                path="/sdcard/Trip.jpg",
            )
        ),
        None,
    )
    runlog.record(
        a, "cleanup", "temporary items", None, outcome="failed", recovery=False
    )
    assert len(runlog.read_journal()) == 4
    assert len(runlog.read_journal(a)) == 3
    assert main(["--json", "journal"]) == 0
    assert len(json.loads(capsys.readouterr().out)["tables"][0]["rows"]) == 4

    def query(*args):
        assert main(["--json", "--serial", a, "journal", *args]) == 0
        output = capsys.readouterr().out
        for forbidden in (b, "other detail", "unrelated", "stale command", "9000"):
            assert forbidden not in output
        if "--summary" in args:
            for forbidden in (a, "Trip.jpg", "local detail", "temporary items"):
                assert forbidden not in output
        return json.loads(output)["data"]

    for attached in ("device", "absent"):
        monkeypatch.setenv("FAKE_ADB_STATE", attached)
        report = query()
        assert report["serial"] == a
        by_action = {row["action"]: row for row in report["entries"]}
        old, partial, failed = by_action["old"], by_action["move"], by_action["cleanup"]
        assert old["status"] == "unknown"
        assert old["recovery"] is None and old["selected_bytes"] is None
        assert partial["status"] == "partial" and partial["removal"] == "refused"
        assert failed["status"] == "failed" and failed["recovery"] is False
        aggregate = query("--summary")
        assert "entries" not in aggregate and "serial" not in aggregate
        assert (
            aggregate["summary"]
            == report["summary"]
            == {
                "records": 3,
                "unknown": 1,
                "partial": 1,
                "failed": 1,
                "complete": 0,
                "selected_bytes": 100,
                "selected_bytes_records": 1,
                "measured_change_bytes": -20,
                "measured_change_bytes_records": 1,
            }
        )


def test_history_boundaries_and_empty_or_absent_serial(capsys):
    path = runlog.run_directory("EXAMPLE") / runlog.JOURNAL_NAME
    path.write_text(
        "".join(
            json.dumps(
                dict(serial="EXAMPLE", action="copy", detail="", undo=None, time=time)
            )
            + "\n"
            for time in (
                "2024-05-31 23:59:59",
                "2024-06-01 00:00:00",
                "2024-08-31 23:59:59",
                "2024-09-01 00:00:00",
            )
        )
    )
    period = ["--date-from", "2024-06-01", "--date-to", "2024-08-31"]
    assert main(["--json", "--serial=EXAMPLE", "journal", *period]) == 0
    data = json.loads(capsys.readouterr().out)["data"]
    assert [row["time"][:10] for row in data["entries"]] == ["2024-08-31", "2024-06-01"]
    assert data["summary"]["selected_bytes"] is None
    for args in (
        ["journal", "--summary"],
        ["journal", *period],
        ["--serial=", "journal"],
        ["--serial=EXAMPLE", "journal", "--date-to", "2024-02-31"],
    ):
        assert main(args) == 2
        assert capsys.readouterr().out == ""
