"""Questions submitted to the CLI. No real device, file or provider."""

import io
import json
import sys

import pytest
from mobopt.assistant import claude, codex
from mobopt.cli import main


def ask(monkeypatch, capsys, question, *, provider=None, confirm=False, **state):
    payload = {
        "question": question,
        "api_key": "invented",
        "report": {"serial": "FAKE123", "total_bytes": 1000, "free_bytes": 50},
        **state,
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    args = ["--json", "assistant", "propose"]
    if provider:
        args.extend(["--provider", provider, "--billing", "api"])
    if confirm:
        args.append("--confirm")
    assert main(args) == 0
    out = capsys.readouterr()
    assert "invented" not in out.out + out.err
    return json.loads(out.out)["data"]


@pytest.mark.parametrize(
    ("question", "expected", "exact"),
    [
        ("Show videos with Mare in the name", "show", False),
        ('Sposta tutti i video che hanno "mare" nel nome', "prepare", False),
        ("Sposta tutti i video con “Mare” nel nome", "prepare", False),
        ("Select videos named exactly Mare", "select", True),
        ("Sposta i video con nome esatto “Mare”", "prepare", True),
        ("Trova video chiamati esattamente Mare", "show", True),
    ],
)
def test_literal_stays_local(monkeypatch, capsys, question, expected, exact):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unwanted sharing"))
    result = ask(monkeypatch, capsys, question, provider="codex", confirm=True)
    assert "shared" not in result
    proposal = result["proposal"]
    assert proposal["action"] == expected
    assert proposal["criteria"]["name"].casefold() == "mare"
    assert proposal["criteria"]["exact_name"] is exact
    assert proposal["criteria"]["category"] == "video"
    if expected == "prepare":
        assert proposal["operation"] == "move"


def test_whatsapp_follow_up_and_undo(monkeypatch, capsys):
    def proposal(question, **state):
        return ask(monkeypatch, capsys, question, **state)["proposal"]

    show = proposal("Show everything from WhatsApp in 2026")
    assert show == proposal("Mostra tutto da WhatsApp nel 2026")
    assert show["action"] == "show"
    criteria = show["criteria"]
    assert criteria["source"] == "whatsapp"
    assert criteria["date_basis"] == "app-file"
    assert criteria["date_from"] == "2026-01-01"
    assert criteria["date_to"] == "2026-12-31"
    photos = proposal("Seleziona solo le foto", criteria=criteria)
    assert photos == proposal("Select only the photos", criteria=criteria)
    assert photos["criteria"] == {**criteria, "category": "image"}
    assert proposal("Move these to the NAS", selection_count=2) == {
        "action": "prepare",
        "operation": "move",
    }
    assert proposal("Annulla") == proposal("undo") == {"action": "undo"}
    assert proposal("Mostra lo spazio") == {"action": "navigate", "view": "storage"}
    assert proposal("Quanto spazio ho?") == {"action": "explain"}


def test_preparation_only(monkeypatch, capsys):
    question = "seleziona tutti gli screenshot e cancellali dal telefono?"
    proposal = ask(monkeypatch, capsys, question)["proposal"]
    assert (
        proposal
        == ask(monkeypatch, capsys, "Select all screenshots and delete them")[
            "proposal"
        ]
    )
    assert set(proposal) == {"action", "operation", "criteria"}
    assert proposal["action"] == "prepare" and proposal["operation"] == "delete"
    assert proposal["criteria"]["category"] == "screenshot"
    assert ask(monkeypatch, capsys, "Move those")["status"] == "clarify"


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Show videos showing the sea", "content"),
        ("Show photos of my dog", "content"),
        ("Seleziona i video in cui si vede il mare", "content"),
        ("Videos received on WhatsApp", "message"),
        ("Show me the usual", "clarify"),
        ("Delete or move the photos", "clarify"),
        ("Select photos with name", "clarify"),
        ("Exclude July", "clarify"),
    ],
)
def test_unsupported_keeps_view_private(monkeypatch, capsys, question, expected):
    monkeypatch.setattr(claude, "explain", lambda *_: pytest.fail("unwanted sharing"))
    result = ask(monkeypatch, capsys, question, provider="claude", confirm=True)
    assert result["status"] == expected
    assert "proposal" not in result and "shared" not in result


@pytest.mark.parametrize(
    "reply",
    [
        "not JSON",
        '{"action":"delete","criteria":{"category":"video"}}',
        '{"action":"select","criteria":{"category":"video"}}',
        '{"action":"show","confirm":true,"criteria":{"category":"video"}}',
        '{"action":"show","criteria":{"command":"adb"}}',
        '{"action":"show","criteria":{"category":"video","min_bytes":false}}',
        '{"action":"show","criteria":{"name":"sea"}}',
        '{"action":"show","criteria":{"exclude_month":13}}',
        '{"action":"show","criteria":{"date_from":"2026-02-31"}}',
        '{"action":"show","criteria":{"category":"video","category":"image"}}',
        '{"action":"show","criteria":{}}',
    ],
)
def test_untrusted_or_malformed_proposals(monkeypatch, capsys, reply):
    monkeypatch.setattr(codex, "explain", lambda *_: {"answer": reply, "usage": {}})
    result = ask(
        monkeypatch, capsys, "Show videos over 1 GB", provider="codex", confirm=True
    )
    assert result["status"] == "clarify"
    assert "proposal" not in result and "answer" not in result


def test_confirmed_metadata_proposal_minimizes_context(monkeypatch, capsys):
    shared = []

    def translate(prompt, *args):
        shared.append(json.loads(prompt.splitlines()[-1]))
        return {
            "answer": '{"action":"select","criteria":{"category":"video","min_bytes":1000000000}}',
            "model": "sample",
            "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
        }

    monkeypatch.setattr(claude, "explain", translate)
    question = "Select only the videos larger than 1 GB"
    state = {
        "provider": "claude",
        "criteria": {"name": "LocalSecret"},
        "selection_count": 5,
    }
    assert ask(monkeypatch, capsys, question, **state)["status"] == "preview"
    assert not shared
    result = ask(monkeypatch, capsys, question, **state, confirm=True)
    assert shared == [result["shared"]] == [{"question": question}]
    assert result["model"] == "sample" and result["usage"]["total_tokens"] == 15
    assert result["proposal"]["criteria"]["min_bytes"] == 1000000000
    assert result["proposal"]["criteria"]["name"] == "LocalSecret"


def test_goal_intersects_existing_filters_and_declines_unknown_constraints(
    monkeypatch, capsys
):
    question = "Recover 20 GB without touching photos or videos from 2024 onward"
    existing = {"date_to": "2021-08-31", "source": "camera", "min_bytes": 3 * 1024**3}
    result = ask(monkeypatch, capsys, question, criteria=existing)
    assert result["proposal"]["target_bytes"] == 20 * 1024**3
    criteria = result["proposal"]["criteria"]
    assert criteria["category"] == "video"
    assert all(criteria[k] == v for k, v in existing.items())
    assert (
        ask(monkeypatch, capsys, "Free 20 GB except my favorites")["status"]
        == "clarify"
    )
    assert ask(monkeypatch, capsys, "Free 20 GB and confirm")["status"] == "clarify"
    assert (
        ask(monkeypatch, capsys, "Exclude 2023", criteria={"exclude_year": 2022})[
            "status"
        ]
        == "clarify"
    )


@pytest.mark.parametrize(
    "question", ["mostrami i 5 video più grandi", "Show me the 5 largest videos"]
)
def test_largest_videos_stay_local_when_connected(monkeypatch, capsys, question):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unwanted sharing"))
    result = ask(monkeypatch, capsys, question, provider="codex", confirm=True)
    assert "shared" not in result
    assert result["proposal"]["action"] == "show"
    assert result["proposal"]["criteria"]["category"] == "video"
    assert result["proposal"]["criteria"]["largest"] == 5


@pytest.mark.parametrize("limit", [True, -1, 0, 10000, 1.5, "5", 5])
def test_largest_from_provider_is_bounded(monkeypatch, capsys, limit):
    def answer(*args):
        return {
            "answer": json.dumps(
                {"action": "show", "criteria": {"category": "video", "largest": limit}}
            )
        }

    monkeypatch.setattr(codex, "explain", answer)
    result = ask(
        monkeypatch,
        capsys,
        "show videos sorted by size, first five",
        provider="codex",
        confirm=True,
    )
    assert result["status"] == ("proposed" if limit == 5 else "clarify")


@pytest.mark.parametrize(
    "question",
    [
        "mostrami le ultime 5 foto",
        "le 5 foto più recenti",
        "show the latest 5 photos",
        "show me the 5 most recent photos",
    ],
)
def test_latest_replaces_previous_search_locally(monkeypatch, capsys, question):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unwanted sharing"))
    result = ask(
        monkeypatch,
        capsys,
        question,
        provider="codex",
        confirm=True,
        criteria={"category": "video", "largest": 5},
    )
    assert result["proposal"]["action"] == "show"
    criteria = result["proposal"]["criteria"]
    assert criteria["category"] == "image" and criteria["latest"] == 5
    assert "largest" not in criteria and "shared" not in result
