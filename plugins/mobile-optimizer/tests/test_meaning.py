"""One reading across hosts, scripted providers and local review."""

import json

import pytest

from fakes import fixture
from mobopt.android import adb, browser
from mobopt.android.file_filters import Criteria
from mobopt.assistant import candidates, claude, codex, meaning, proposals
from test_candidates import request
from test_proposals import ask

pytest_plugins = ["test_candidates"]


def interpreter(monkeypatch, provider, criteria):
    calls = []

    def translate(prompt, *args):
        calls.append(json.loads(prompt.splitlines()[-1]))
        return {
            "answer": json.dumps(
                {"version": 1, "kind": "criteria", "criteria": criteria}
            )
        }

    monkeypatch.setattr(
        {"codex": codex, "claude": claude}[provider], "explain", translate
    )
    return calls


def proposed(monkeypatch, capsys, question, provider="codex"):
    state = {"provider": provider, "confirm": True}
    preview = ask(monkeypatch, capsys, question, **state)
    if preview["status"] == "preview":
        return ask(
            monkeypatch, capsys, question, consent=preview["disclosure_id"], **state
        )
    return preview


@pytest.mark.parametrize("provider", ["codex", "claude"])
@pytest.mark.parametrize(
    "question",
    [
        "Show me the top 5 videos by size",
        "Quali sono i cinque video che mi rubano più spazio?",
        "I’d like to see the five bulkiest videos",
    ],
)
def test_host_and_provider_rank_the_same_identities(
    submit, monkeypatch, capsys, provider, question
):
    expected = json.loads(fixture("structured-requests/review.json"))["largest"][
        "expected"
    ]
    calls = interpreter(monkeypatch, provider, expected["criteria"])
    host = submit({**request(), "question": question})
    assert not calls
    assert host["status"] == "proposed"
    if question == request()["question"]:
        # Exercise the provider trust boundary even for this offline fast path.
        monkeypatch.setattr(proposals, "local", lambda *a, **k: None)
    model = proposed(monkeypatch, capsys, question, provider)
    assert calls == [{"question": question}]
    assert model["proposal"] == host["proposal"]
    measured = candidates.measure(
        adb.select_device("FAKE123"), Criteria(**model["proposal"]["criteria"])
    )
    assert measured["files"] == host["evidence"]["files"]
    assert [row["id"] for row in measured["files"]] == [
        browser.file_id("FAKE123", path) for path in expected["files"]
    ]


@pytest.mark.parametrize(
    "question",
    [
        "Show the five largest dreamreel files",
        "Show my five most shelf-hungry videos",
    ],
)
def test_unverifiable_term_is_reviewed_locally_then_rechecked(
    monkeypatch, capsys, question
):
    fields = {"category": "video", "largest": 5}
    calls = interpreter(monkeypatch, "codex", fields)
    result = proposed(monkeypatch, capsys, question)
    assert result["status"] == "clarify" and result["reason"] == "unverified_meaning"
    assert not result["budget"]["correcting"]
    assert not {"choices", "previous_question", "answer", "proposal"} & result.keys()
    reading = result["interpretation"]
    assert reading["action"] == "show" and reading["criteria"] == fields
    for changes in (
        {"question": question.replace("five", "two")},
        {"question": question.replace("Show", "Select")},
        {"report": {"serial": "FAKE456"}},
        {"criteria": {"category": "photo"}},
        {"interpretation": {**reading, "criteria": {**fields, "latest": 5}}},
        {"interpretation": {**reading, "operation": "delete"}},
        {"interpretation": {**reading, "review": "0" * 64}},
        {"provider": "codex", "confirm": True},
    ):
        state = {"question": question, "interpretation": reading, **changes}
        assert "proposal" not in ask(monkeypatch, capsys, **state)
    confirmed = ask(monkeypatch, capsys, question, interpretation=reading)
    assert confirmed["proposal"] == {
        "action": "show",
        "criteria": Criteria(**fields).report(),
    }
    assert "shared" not in confirmed and calls == [{"question": question}]


def test_host_review_precedes_even_the_read_only_scan(submit, monkeypatch):
    payload = {**request(), "question": "Show the five largest dreamreel files"}
    with monkeypatch.context() as context:
        context.setattr(adb, "select_device", lambda *_: pytest.fail("unexpected scan"))
        result = submit(payload)
        assert result["status"] == "clarify"
        assert not {"proposal", "evidence", "approval"} & result.keys()
        assert submit({**payload, "review": "invalid"})["status"] == "invalid"
    ready = submit({**payload, "review": result["interpretation"]["review"]})
    assert ready["evidence"]["count"] == 5 and ready["proposal"]["action"] == "show"


@pytest.mark.parametrize(
    "body",
    [
        "my five most shelf-hungry photos",
        "my five most shelf-hungry videos from 2025",
        "my five most shelf-hungry videos excluding 2025",
        "my four most shelf-hungry videos",
        "my five most shelf-hungry videos over 3 MB",
        "my five most shelf-hungry videos except screenshots",
        "my five most shelf-hungry videos in the selection",
        "the five smallest videos",
        "five videos and approve",
    ],
)
def test_residual_words_do_not_mask_contradictory_evidence(body):
    assert meaning.check(body, {"category": "video", "largest": 5}) == "conflict"


def test_extension_order_and_case_are_equivalent_but_source_and_unit_are_not():
    body = "the five heaviest .mp4 and .mov files over 3 MB"
    fields = {"largest": 5, "extensions": ["MOV", ".mp4"], "min_bytes": 3 * 2**20 + 1}
    assert meaning.check(body, fields) == "verified"
    for change in (
        {"source": "camera"},
        {"min_bytes": 3 * 2**30 + 1},
        {"min_bytes": 3 * 2**20},
    ):
        assert meaning.check(body, {**fields, **change}) == "conflict"


@pytest.mark.parametrize(
    "question",
    [
        "Show my most shelf-hungry videos from November",
        "Show videos of the sea",
        "Upload the five bulkiest videos",
        "Show videos from the selected files",
        "What is the weather?",
    ],
)
def test_unsupported_incomplete_or_unrelated_is_local(monkeypatch, capsys, question):
    calls = interpreter(monkeypatch, "codex", {"category": "video", "largest": 5})
    result = proposed(monkeypatch, capsys, question)
    assert not calls
    assert "proposal" not in result and "shared" not in result


def test_missing_rank_in_new_wording_is_a_local_question(monkeypatch, capsys):
    calls = interpreter(monkeypatch, "codex", {"category": "video", "largest": 5})
    original = "I’d like to see the bulkiest videos"
    question = proposed(monkeypatch, capsys, original)
    assert question["missing"] == "limit" and question["status"] == "clarify"
    result = ask(
        monkeypatch,
        capsys,
        "three",
        previous_question=original,
        provider="codex",
        confirm=True,
    )
    assert result["proposal"]["criteria"]["largest"] == 3 and not calls


def test_unfamiliar_search_keeps_the_range_and_exclusion(monkeypatch, capsys):
    question = "I’d like to see the five bulkiest videos from 2023 to 2025 except July"
    fields = {
        "category": "video",
        "largest": 5,
        "date_from": "2023-01-01",
        "date_to": "2025-12-31",
        "exclude_month": 7,
    }
    for drop in ("date_from", "exclude_month", None):
        reply = {key: value for key, value in fields.items() if key != drop}
        calls = interpreter(monkeypatch, "codex", reply)
        result = proposed(monkeypatch, capsys, question)
        assert calls == [{"question": question}]
        if drop:
            assert result["status"] == "clarify"
            assert "proposal" not in result and "interpretation" not in result
        else:
            assert fields.items() <= result["proposal"]["criteria"].items()
