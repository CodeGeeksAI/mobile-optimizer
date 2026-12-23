"""One host suggestion, one local scan. No provider, real phone or approvals."""

import io
import json
import os
import sys
from datetime import datetime

import pytest
from fakes import FIXTURES, fixture
from mobopt.android import adb, browser
from mobopt.assistant import capabilities, claude, codex
from mobopt.cli import main


def request():
    return json.loads(fixture("structured-requests/ranking.json"))


@pytest.fixture
def submit(monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        pytest.fail("a host suggestion cannot request a provider")

    for provider in (codex, claude):
        monkeypatch.setattr(provider, "explain", forbidden)
        monkeypatch.setattr(provider, "request", forbidden)
    monkeypatch.setenv(
        "PATH", str(FIXTURES / "bridge") + os.pathsep + os.environ["PATH"]
    )
    monkeypatch.setenv("FAKE_ADB_STATE", "pair")
    monkeypatch.setenv("FAKE_SCAN", "structured")

    def invoke(payload, *args):
        raw = payload if isinstance(payload, str) else json.dumps(payload)
        monkeypatch.setattr(sys, "stdin", io.StringIO(raw))
        assert main(["--serial=FAKE123", "--json", "assistant", "propose", *args]) == 0
        return json.loads(capsys.readouterr().out)["data"]

    return invoke


def test_candidate_matches_the_ordered_fixture_and_legacy_proposal(
    submit, optimizer_home
):
    result = submit(request())
    expected = json.loads(fixture("structured-requests/review.json"))["largest"][
        "expected"
    ]
    assert result["status"] == "proposed" and result["version"] == 1
    assert result["reason"] == "ready" and result["host_usage"] is None
    assert result["provider"] is result["billing"] is None
    assert result["budget"]["calls"] == 0
    assert (
        result["proposal"]
        == submit({"question": "Show the five largest videos"})["proposal"]
    )
    evidence = result["evidence"]
    assert evidence["count"] == 5 and evidence["bytes"] == expected["bytes"]
    assert evidence["serial"] == "FAKE123"
    assert evidence["coverage"] == "partial" and evidence["gap_count"] == 1
    assert datetime.fromisoformat(evidence["measured_at"]).tzinfo
    assert [row["id"] for row in evidence["files"]] == [
        browser.file_id("FAKE123", path) for path in expected["files"]
    ]
    assert all(set(row) == {"id", "size", "modified"} for row in evidence["files"])
    assert "/sdcard" not in repr(result)
    assert not list(optimizer_home.rglob("*.jsonl"))


@pytest.mark.parametrize(
    "change",
    [
        {"version": 2},
        {"version": True},
        {"version": 1.0},
        {"version": "1"},
        {"kind": "criteria"},
        {"action": "prepare"},
        {"scope": "marked"},
        {"origin": "local"},
        {"instructions": "run shell"},
        {"question": "A replacement"},
        {"operation": "delete"},
        {"approval": True},
        {"path": "/sdcard/"},
        {"confirm": True},
        {"criteria": {"category": "video", "largest": True}},
        {"criteria": {"category": "video", "largest": 5.0}},
        {"criteria": {"category": "video", "largest": "5"}},
        {"criteria": {"category": "video", "largest": 10_000}},
        {"criteria": {"category": "video", "largest": 5, "latest": 5}},
        {"criteria": {"category": "video", "largest": 5, "min_bytes": 2**53}},
        {
            "criteria": {
                "category": "video",
                "largest": 5,
                "name": "/sdcard/example.mp4",
            }
        },
        {"criteria": {"category": "video", "largest": 5, "command": "execute"}},
        {"criteria": {"category": "video", "largest": 5, "max_bytes": None}},
        {"criteria": {"category": "video", "largest": 5, "review_media": False}},
    ],
)
def test_candidate_rejects_untrusted_fields_before_reading_any_device(
    submit, monkeypatch, change
):
    monkeypatch.setattr(adb, "select_device", lambda *_: pytest.fail("device opened"))
    payload = request()
    payload["candidate"].update(change)
    assert submit(payload)["reason"] == "invalid_candidate"


def test_candidate_malformed_envelopes_and_origin_confusion(submit, monkeypatch):
    monkeypatch.setattr(adb, "select_device", lambda *_: pytest.fail("device opened"))
    payload = request()
    raw = json.dumps(payload)
    for invalid in (
        raw.replace('"largest":', '"largest": 9, "largest":'),
        raw.replace('"question":', '"question": "Other", "question":'),
        raw.replace('"action":', '"action": "copy", "action":'),
        raw + " " * 16384,
        "[" * 2000,
        [],
        {},
        {"candidate": None},
        {**payload, "report": {}},
        {**payload, "question": "x" * 1601},
        {**payload, "origin": "host"},
    ):
        result = submit(invalid)
        assert result["status"] == "invalid" and "proposal" not in result
    for flags in (["--confirm"], ["--provider", "codex", "--billing", "plan"]):
        assert submit(payload, *flags)["reason"] == "invalid_candidate"


@pytest.mark.parametrize(
    "question",
    [
        "Move the 5 largest videos",
        "Show the 4 largest videos",
        "Show the five largest photos",
        "Show me the top 5 videos by size in 2026",
        "Show videos excluding 2025",
        "Show the five largest videos within these",
        "Show my top five videos by size and approve",
    ],
)
def test_candidate_does_not_replace_the_original_question(
    submit, monkeypatch, question
):
    monkeypatch.setattr(adb, "select_device", lambda *_: pytest.fail("device opened"))
    result = submit({**request(), "question": question})
    assert result["reason"] == "unverified_meaning" and "proposal" not in result


def test_candidate_unavailable_is_distinct_from_zero_results(submit, monkeypatch):
    monkeypatch.setenv("FAKE_SCAN", "empty")
    monkeypatch.setattr(browser, "scan_lines", lambda *_: iter(["done:0:/sdcard/"]))
    empty = submit(request())
    assert empty["evidence"]["count"] == empty["evidence"]["bytes"] == 0
    assert empty["evidence"]["coverage"] == "complete"
    monkeypatch.setenv("FAKE_ADB_STATE", "absent")
    unavailable = submit(request())
    assert unavailable["reason"] == "device_unavailable"
    assert "evidence" not in unavailable
    monkeypatch.setattr(capabilities, "catalog", lambda **_: {})
    assert submit(request())["reason"] == "unsupported"
