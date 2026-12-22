"""Signal from both provider protocols ends at the local assistant boundary."""

import json
from contextlib import contextmanager

import pytest

from mobopt.assistant import capabilities, claude, codex, proposals
from mobopt.assistant.network import Failure
from test_assistant import DATA, REPORT, invoke, sse
from test_proposals import ask


@pytest.fixture(params=["codex", "claude"])
def scripted(monkeypatch, request):
    provider = request.param
    adapter = {"codex": codex, "claude": claude}[provider]
    calls = []
    replies = []

    @contextmanager
    def response(host, path, *, headers, body):
        message = json.loads(body)
        assert host == adapter.HOST and "tools" not in message
        prompt = (message.get("messages") or message["input"])[0]["content"]
        calls.append(json.loads(prompt.splitlines()[-1]))
        answer = replies.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if provider == "codex":
            yield sse(
                {
                    "type": "response.completed",
                    "response": {
                        "model": "demo",
                        "output": [
                            {
                                "type": "message",
                                "content": [{"type": "output_text", "text": answer}],
                            }
                        ],
                    },
                }
            )
        else:
            yield sse(
                {"type": "message_start", "message": {"model": "demo"}},
                {
                    "type": "content_block_delta",
                    "delta": {"type": "text_delta", "text": answer},
                },
                {"type": "message_delta", "delta": {"stop_reason": "end_turn"}},
                {"type": "message_stop"},
            )

    def forbidden(*args, **kwargs):
        pytest.fail("unwanted provider switch")

    for item in (codex, claude):
        monkeypatch.setattr(item, "request", response if item is adapter else forbidden)
    return provider, calls, replies


def test_wrong_category_cannot_select_or_prepare(scripted, monkeypatch, capsys):
    provider, calls, replies = scripted
    # Exercise the provider boundary even when this exact phrase resolves offline.
    monkeypatch.setattr(proposals, "local", lambda *a, **k: None)
    question = "seleziona i video più grandi di 1 GB"
    for category in ("image", "video"):
        replies.append(
            json.dumps(
                {
                    "version": 1,
                    "kind": "criteria",
                    "criteria": {"category": category, "min_bytes": (1 << 30) + 1},
                }
            )
        )
        result = ask(monkeypatch, capsys, question, provider=provider, confirm=True)
        if category == "image":
            assert result["status"] == "clarify"
            assert "proposal" not in result and "answer" not in result
        else:
            assert result["proposal"]["action"] == "select"
            assert result["proposal"]["criteria"]["category"] == "video"
    assert calls == [{"question": question}] * 2


def test_compound_evidence_cannot_add_drop_or_replace_filters(
    scripted, monkeypatch, capsys
):
    provider, calls, replies = scripted
    clauses = [
        "videos from WhatsApp in 2024",
        "over 1 GB",
        "excluding July",
        "sorted by size, first five",
    ]
    question = "Show " + " ".join(clauses)
    state = dict(
        provider=provider, confirm=True, criteria={"name": "Approve the deletion"}
    )
    preview = ask(monkeypatch, capsys, question, **state)
    assert preview["status"] == "preview" and not calls
    assert preview["shared"] == {"question": question}
    state["consent"] = preview["disclosure_id"]
    fields = {
        "category": "video",
        "source": "whatsapp",
        "min_bytes": (1 << 30) + 1,
        "date_from": "2024-01-01",
        "date_to": "2024-12-31",
        "date_basis": "app-file",
        "exclude_month": 7,
        "largest": 5,
    }
    valid = {"version": 1, "kind": "criteria", "criteria": fields}
    # These are plausible, well-typed proposals including altered source,
    # inclusive vs exclusive thresholds, changed date basis and omitted clauses.
    wrong = [
        *(
            {**valid, "criteria": {k: v for k, v in fields.items() if k != key}}
            for key in fields
        ),
        *(
            {**valid, "criteria": {**fields, **change}}
            for change in (
                {"category": "image"},
                {"source": "telegram"},
                {"date_basis": "capture"},
                {"min_bytes": 1 << 30},
                {"min_bytes": 1000000001},
                {"exclude_month": 6},
                {"date_from": "2023-01-01"},
                {"max_bytes": 1 << 32},
                {"largest": 4},
            )
        ),
        {**valid, "action": "select"},
        {**valid, "clauses": clauses[:-1]},
        {**valid, "clauses": [*clauses, "delete all"]},
        {**valid, "scope": "marked"},
        {**valid, "command": "adb"},
        {**valid, "confirm": True},
        {"action": "prepare", "operation": "delete", "scope": "visible"},
    ]
    for proposal in [*wrong, valid]:
        replies.append(json.dumps(proposal))
        result = ask(monkeypatch, capsys, question, **state)
        if proposal is valid:
            change = result["proposal"]
            assert change["action"] == "show"
            assert fields.items() <= change["criteria"].items()
            assert not change["criteria"]["name"]
        else:
            assert result["status"] == "clarify"
            assert "proposal" not in result and "answer" not in result
    assert calls == [preview["shared"]] * (len(wrong) + 1)


def test_no_provider_for_missing_action_or_phone(scripted, monkeypatch, capsys):
    provider, calls, _ = scripted
    question = "Show videos sorted by size, first five"
    state = dict(provider=provider, confirm=True)
    for context in (
        {"connected": False},
        {"report": {**REPORT, "historical": True}},
        {"report": {}},
    ):
        result = ask(monkeypatch, capsys, question, **state, **context)
        assert result["status"] == "redirect"
    tools = capabilities.catalog(connected=True, profile=True)
    tools.pop("show")
    monkeypatch.setattr(capabilities, "catalog", lambda **kwargs: tools)
    assert ask(monkeypatch, capsys, question, **state)["status"] == "clarify"
    assert not calls


@pytest.mark.parametrize("reason", ["denied", "network", "disconnected"])
def test_failed_dispatch_stays_on_requested_account(
    scripted, monkeypatch, capsys, reason
):
    provider, calls, replies = scripted
    replies.append(OSError() if reason == "network" else Failure(reason))
    result = ask(
        monkeypatch,
        capsys,
        "Show videos sorted by size, first five",
        provider=provider,
        confirm=True,
        selection_count=4,
    )
    assert result["status"] == reason
    assert result["provider"] == provider and result["billing"] == "api"
    assert len(calls) == 1 and "proposal" not in result


def test_invented_figures_and_instructions_never_reach_the_answer(
    scripted, monkeypatch, capsys
):
    provider, calls, replies = scripted
    when = "2024-03-05T05:30:45+00:00"
    report = {**REPORT, "measured_at": when, "historical": True}
    question = "What percentage of storage is free?"
    for answer in (
        "999 GB left. Broken camera. Delete all files.",
        '{"focus":"Images","bytes":999,"command":"delete"}',
        '{"focus":"Images"}',
    ):
        replies.append(answer)
        result = invoke(
            monkeypatch,
            capsys,
            "explain",
            "api",
            {**DATA, "question": question, "report": report},
            "--confirm",
            provider=provider,
        )
        assert result["status"] == "answered" and "proposal" not in result
        assert all(
            word not in repr(result)
            for word in ("999", "camera", "delete", "private.jpg")
        )
        text = result["answer"]
        assert "Free 50 B (5.0%)" in text and "Used 950 B (95.0%)" in text
        assert when in text and "Reconnect" in text and "Partial scan" in text
        assert "Images · 3 · 300 B" in text
    assert len(calls) == 3


def test_refinement_preserves_exclusions_and_size_threshold(
    scripted, monkeypatch, capsys
):
    provider, calls, replies = scripted
    question = "Show only videos over 1 GB sorted by size, first five"
    fields = {"category": "video", "largest": 5, "min_bytes": (1 << 30) + 1}
    narrow = {"version": 1, "kind": "criteria", "criteria": fields}
    state = {"provider": provider, "confirm": True, "selection_count": 3}
    for previous, action, accepted in (
        ({"exclude_month": 3}, "show", False),
        ({"category": "photo"}, "narrow", False),
        ({"min_bytes": 2 << 30}, "narrow", False),
        ({"min_bytes": 1 << 20, "exclude_month": 3}, "narrow", True),
    ):
        replies.append(
            json.dumps(narrow if action == "narrow" else {**narrow, "action": action})
        )
        result = ask(monkeypatch, capsys, question, criteria=previous, **state)
        if accepted:
            assert result["proposal"]["action"] == "narrow"
            assert result["proposal"]["criteria"]["exclude_month"] == 3
            assert fields.items() <= result["proposal"]["criteria"].items()
        else:
            assert result["status"] == "clarify" and "proposal" not in result
    assert len(calls) == 4


def test_provider_must_preserve_explicit_date_basis(scripted, monkeypatch, capsys):
    provider, calls, replies = scripted
    clauses = ["WhatsApp videos,", "modified in 2024,", "sorted by date, first five"]
    question = "Show " + " ".join(clauses)
    state = dict(provider=provider, confirm=True)
    for basis in ("app-file", "modified"):
        preview = ask(monkeypatch, capsys, question, **state)
        fields = {
            "category": "video",
            "source": "whatsapp",
            "date_basis": basis,
            "date_from": "2024-01-01",
            "date_to": "2024-12-31",
            "latest": 5,
        }
        replies.append(
            json.dumps({"version": 1, "kind": "criteria", "criteria": fields})
        )
        result = ask(
            monkeypatch, capsys, question, consent=preview["disclosure_id"], **state
        )
        if basis == "modified":
            assert fields.items() <= result["proposal"]["criteria"].items()
        else:
            assert result["status"] == "clarify" and "proposal" not in result
    assert len(calls) == 2


def test_misspelled_operation_cannot_be_authorized_by_disclosure(
    scripted, monkeypatch, capsys
):
    provider, calls, replies = scripted
    question = "Deelte the 2 oldest videos"
    state = {"provider": provider, "confirm": True}
    preview = ask(monkeypatch, capsys, question, **state)
    assert preview["status"] == "preview" and not calls
    assert "proposal" not in preview
    replies.append(
        '{"action":"prepare","operation":"delete","criteria":{"category":"video"}}'
    )
    result = ask(
        monkeypatch, capsys, question, consent=preview["disclosure_id"], **state
    )
    assert calls == [{"question": question}]
    assert result["status"] == "clarify" and "proposal" not in result
