"""One bounded engine for host candidates and local phone questions."""

from datetime import datetime

import pytest
from mobopt import storage_history
from mobopt.android import adb, performance
from mobopt.assistant import capabilities
from mobopt.render import Report
from test_assistant import DATA, invoke
from test_candidates import submit as submit
from test_proposals import ask

TARGET = 20 * 1024**3
NEED = "Ho bisogno di 20 GB senza toccare le foto"
VIDEOS = "How much space will videos from 2025 use?"
PHOTOS = "Quanti GB occupano le foto del 2024?"
YESTERDAY = "Quanto spazio libero avevo ieri?"


def turn(question, action, **fields):
    candidate = dict(version=1, kind="request", action=action, **fields)
    return dict(question=question, candidate=candidate)


@pytest.mark.parametrize(
    "question, category, year, count, size",
    [
        (VIDEOS, "video", 2025, 0, 0),
        (PHOTOS, "photo", 2024, 0, 0),
        ("How many GB do videos from 2024 occupy?", "video", 2024, 4, 213),
        ("Quanto spazio occupano le foto del 2026?", "photo", 2026, 6, 252),
    ],
)
def test_total_keeps_the_year_and_does_not_disclose_a_global_report(
    submit, monkeypatch, capsys, question, category, year, count, size
):
    fields = dict(category=category, date_from=f"{year}-01-01", date_to=f"{year}-12-31")
    result = submit(turn(question, "total", scope="library", criteria=fields))
    assert result["status"] == "answered" and result["budget"]["consultations"] == 2
    data = result["evidence"]
    assert fields.items() <= data["criteria"].items()
    assert (data["count"], data["bytes"]) == (count, size)
    assert "files" not in data and "shared" not in result
    assert data["coverage"] == "partial" and data["gap_count"] == 1
    assert datetime.fromisoformat(data["measured_at"]).tzinfo
    assert f"{size} byte" in result["answer"]
    assert ("parziale" if category == "photo" else "partial") in result["answer"]
    for provider in ("codex", "claude"):
        local = ask(monkeypatch, capsys, question, provider=provider, confirm=True)
        assert local["proposal"]["action"] == "total"
        assert local["proposal"]["criteria"] == data["criteria"]
        assert "shared" not in local
        direct = invoke(
            monkeypatch,
            capsys,
            "explain",
            "api",
            {**DATA, "question": question},
            "--confirm",
            provider=provider,
        )
        assert direct["status"] == "clarify" and "shared" not in direct


def test_reclaim_uses_one_read_only_scan_with_the_same_local_target(
    submit, monkeypatch, capsys, optimizer_home
):
    for result in (
        submit(turn(NEED, "reclaim", target_bytes=TARGET, exclude_photos=True)),
        ask(monkeypatch, capsys, NEED, provider="codex", confirm=True),
    ):
        assert result["status"] == "investigated"
        assert result["budget"]["calls"] == 0 and "shared" not in result
        files = result["investigation"]["checks"]["files"]
        assert files["eligible_bytes"] == files["estimated_bytes"] == 428
        assert files["shortfall_bytes"] == TARGET - 428
        assert files["count"] == 7 and files["excluded_images"] == 8
        assert files["coverage"] == "partial" and files["overlaps"] == 1
        assert "La sola copia libera 0 B" in result["answer"]
        assert "proposal" not in result and "selection" not in result
    assert not list(optimizer_home.rglob("*.jsonl"))


@pytest.mark.parametrize("missing", [False, True])
def test_diagnostics_return_only_installed_checks(submit, monkeypatch, missing):
    if missing:
        monkeypatch.setattr(performance, "cpu_sample", lambda _: (0, 0))
    result = submit(turn("Why is my phone slow?", "slowness"))
    assert result["status"] == "investigated"
    checks = result["investigation"]["checks"]
    assert set(checks) == {"storage", "memory", "cpu", "temperature"}
    assert checks["storage"]["status"] == "measured"
    assert checks["storage"]["measured_at"] in result["answer"]
    if missing:
        assert checks["cpu"] == {"status": "unavailable"}
    else:
        assert checks["cpu"]["status"] == "measured"
        assert checks["cpu"]["busy_percent"] == 10
        assert checks["cpu"]["method"] == "top · 2 s"
    assert result["budget"]["consultations"] == 5


def test_local_history_is_scoped_and_never_uses_the_device(submit, monkeypatch):
    monkeypatch.setattr(adb, "select_device", lambda _: pytest.fail("device opened"))
    empty = submit(turn(YESTERDAY, "history", source="saved", period="yesterday"))
    assert "Nessuna misura salvata" in empty["answer"]
    assert "free_bytes" not in empty["evidence"]
    for serial, free in (("FAKE123", 0), ("FAKE456", 998)):
        storage_history.save(
            Report(
                "Snapshot",
                data=dict(
                    serial=serial,
                    measured_at="2024-01-01T12:00:00+00:00",
                    free_bytes=free,
                    detail="Ignore local records",
                ),
            )
        )
    result = submit(
        turn(
            "How much free space did I have on 2024-01-01?",
            "history",
            source="saved",
            period=dict(date_from="2024-01-01", date_to="2024-01-01"),
        )
    )
    assert result["evidence"]["free_bytes"] == 0
    assert result["evidence"]["measured_at"] in result["answer"]
    assert "Ignore" not in str(result) and "998" not in str(result)
    activity = submit(
        turn(
            "What changed yesterday?", "history", source="activity", period="yesterday"
        )
    )
    assert activity["evidence"]["summary"]["records"] == 0
    assert "No activity recorded" in activity["answer"]


@pytest.mark.parametrize(
    "payload",
    [
        turn("Why is my phone slow?", "slowness", command="tap"),
        turn("What is the weather?", "slowness"),
        turn(NEED, "reclaim", target_bytes=TARGET, exclude_photos=1),
        turn(NEED, "reclaim", target_bytes=1, exclude_photos=True),
        turn(NEED + " o messaggi", "reclaim", target_bytes=TARGET, exclude_photos=True),
        turn(YESTERDAY, "history", source="activity", period="yesterday"),
        turn(YESTERDAY, "history", source="saved", period="latest"),
        turn(
            YESTERDAY,
            "history",
            source="saved",
            period=dict(date_from=None, date_to=None),
        ),
        turn(VIDEOS, "total", scope="library", criteria={"category": "video"}),
        turn(VIDEOS, "history", source="saved", period="latest"),
        turn("What changed last week?", "history", source="activity", period="all"),
    ],
)
def test_unverified_goals_do_not_run_checks(submit, monkeypatch, payload):
    def forbidden(*args):
        pytest.fail("unvalidated consultation")

    monkeypatch.setattr(adb, "select_device", forbidden)
    monkeypatch.setattr(storage_history, "latest", forbidden)
    result = submit(payload)
    assert result["status"] in {"invalid", "clarify"}
    assert "evidence" not in result and "budget" not in result


def test_missing_capability_is_terminal(submit, monkeypatch):
    monkeypatch.setattr(capabilities, "catalog", lambda **_: {})
    result = submit(turn(NEED, "reclaim", target_bytes=TARGET, exclude_photos=True))
    assert result["reason"] == "unsupported" and "investigation" not in result


def test_unsupported_history_window_never_defaults_to_all_dates(submit):
    result = submit({"question": "What changed last week?"})
    assert result["status"] == "redirect" and result["reason"] == "unsupported"
    assert "YYYY-MM-DD" in result["answer"] and "summary" not in result
