"""One local answer at a time, against a synthetic phone and no provider."""

import pytest
from mobopt.assistant import codex
from test_proposals import ask


@pytest.fixture
def turn(monkeypatch, capsys):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unexpected sharing"))

    def send(question, pending=None, **state):
        if pending:
            state["previous_question"] = pending["previous_question"]
        result = ask(
            monkeypatch, capsys, question, provider="codex", confirm=True, **state
        )
        assert "shared" not in result
        return result

    return send


@pytest.mark.parametrize(
    "original, choices, year, locale",
    [
        (
            "Mi porti sul computer le foto di novembre?",
            ["Copia", "Sposta"],
            "Di quale anno?",
            "it",
        ),
        (
            "Bring November photos to the computer",
            ["Copy", "Move"],
            "Which year?",
            "en",
        ),
    ],
)
def test_transfer_choice_preserves_subject_and_destination(
    turn, original, choices, year, locale
):
    action = turn(original)
    assert action["missing"] == "action" and "proposal" not in action
    assert [item["label"] for item in action["choices"]] == choices
    pending = turn(action["choices"][0]["reply"], action)
    assert pending["missing"] == "year" and pending["answer"] == year
    assert "proposal" not in pending
    pending = turn("No, sposta", pending)
    assert pending["answer"] == year
    result = turn("2020", pending)
    assert result["response_language"] == locale
    proposal = result["proposal"]
    assert (
        proposal["operation"] == "move" and proposal["destination_alias"] == "computer"
    )
    assert proposal["criteria"]["category"] == "photo"
    assert proposal["criteria"]["date_from"] == "2020-11-01"
    assert proposal["criteria"]["date_to"] == "2020-11-30"


def test_repeated_questions_keep_rank_date_and_exclusion(turn):
    pending = turn("Copy the largest videos from November excluding March to the PC")
    assert pending["missing"] == "limit"
    year = turn("three", pending)
    assert year["missing"] == "year"
    assert turn("99", year)["missing"] == "year"
    reply = year["choices"][0]["reply"]
    proposal = turn(reply, year)["proposal"]
    assert proposal["operation"] == "copy"
    assert proposal["destination_alias"] == "PC"
    criteria = proposal["criteria"]
    assert criteria["largest"] == 3 and criteria["exclude_month"] == 3
    assert criteria["date_from"] == f"{reply}-11-01"
    assert criteria["date_to"] == f"{reply}-11-30"


def test_correction_replaces_only_a_known_field_and_rechecks_conflicts(turn):
    query = "Show the five largest videos from February 2024 except March"
    criteria = turn(query)["proposal"]["criteria"]
    result = turn("Actually, 2025", criteria=criteria)["proposal"]
    assert result["criteria"] == dict(
        criteria, date_from="2025-02-01", date_to="2025-02-28"
    )
    assert turn("Anzi, tre", criteria=criteria)["proposal"]["criteria"] == dict(
        criteria, largest=3
    )
    assert turn("No, foto", criteria=criteria)["proposal"]["criteria"] == dict(
        criteria, category="photo"
    )
    conflict = turn("Actually, March", criteria=criteria)
    assert conflict["reason"] == "incompatible" and "proposal" not in conflict


def test_new_search_is_independent_and_invalid_reply_cannot_authorize(turn):
    pending = turn("Transfer photos from November to the PC")
    assert "proposal" not in turn("Yes, confirm", pending)
    result = turn("Show videos", pending)
    assert "previous_question" not in result
    assert result["proposal"]["action"] == "show"
    assert result["proposal"]["criteria"]["category"] == "video"
    assert result["proposal"]["criteria"]["date_from"] is None


@pytest.mark.parametrize("word", ["Spostali", "Eliminali"])
def test_reference_choices_and_unavailable_phone_use_question_language(turn, word):
    result = turn(word, selection_count=1, visible_count=2)
    assert result["response_language"] == "it"
    assert result["choices"][0]["label"] == "Visibili (2)"
    offline = turn(word, connected=False)
    assert offline["reason"] == "device_unavailable"
    assert "Collega" in offline["answer"]


def test_pending_correction_keeps_later_answers_and_never_rewrites_exclusions(turn):
    pending = turn("Copia le tre foto più grandi di novembre tranne marzo sul PC")
    for value in ("No, dicembre", "Anzi, quattro", "No, immagini"):
        pending = turn(value, pending)
        assert pending["missing"] == "year" and "proposal" not in pending
    result = turn("2026", pending)["proposal"]
    assert result["operation"] == "copy" and result["destination_alias"] == "PC"
    criteria = result["criteria"]
    assert criteria["largest"] == 4 and criteria["exclude_month"] == 3
    assert criteria["category"] == "image" and criteria["date_from"] == "2026-12-01"
