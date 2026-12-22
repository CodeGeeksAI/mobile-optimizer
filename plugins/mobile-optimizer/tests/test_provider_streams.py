"""A single, scripted inference on each billing path. No accounts or devices."""

import json
from contextlib import contextmanager

import pytest

from mobopt.assistant import candidates, claude, codex, signin
from mobopt.assistant.network import Failure
from test_assistant import DATA, invoke, sse

QUESTION = "Show videos sorted by size, first five"
FIELDS = {"category": "video", "largest": 5}
ROUTES = [
    ("codex", "plan", codex.API_DEFAULT),
    ("codex", "api", codex.API_DEFAULT),
    ("claude", "api", claude.API_DEFAULT),
]


def stream(provider, reply):
    measured = {"input_tokens": 25, "output_tokens": 7}
    if provider == "codex":
        yield from sse(
            {
                "type": "response.in_progress",
                "response": {"model": "demo", "usage": measured},
            }
        )
    else:
        yield from sse(
            {"type": "message_start", "message": {"model": "demo", "usage": measured}}
        )
    if reply == "disconnect":
        return
    if reply == "malformed":
        yield b'data: {"type":"failed","type":"duplicate"}\n'
        return
    if reply == "timeout":
        raise TimeoutError("provider text")
    if provider == "codex":
        if reply in {"rate_limit", "model_unavailable"}:
            code = "rate_limit_exceeded" if reply == "rate_limit" else "model_not_found"
            yield from sse({"type": "error", "code": code})
        elif reply == "truncated":
            yield from sse(
                {
                    "type": "response.incomplete",
                    "response": {"incomplete_details": {"reason": "max_output_tokens"}},
                }
            )
        else:
            part = (
                {"type": "refusal"}
                if reply == "refusal"
                else {"type": "output_text", "text": reply}
            )
            yield from sse(
                {
                    "type": "response.completed",
                    "response": {"output": [{"type": "message", "content": [part]}]},
                }
            )
    elif reply in {"rate_limit", "model_unavailable"}:
        code = "rate_limit_error" if reply == "rate_limit" else "not_found_error"
        yield from sse({"type": "error", "error": {"type": code}})
    else:
        stop = {"refusal": "refusal", "truncated": "max_tokens"}.get(reply, "end_turn")
        yield from sse(
            {
                "type": "content_block_delta",
                "delta": {"type": "text_delta", "text": reply},
            },
            {"type": "message_delta", "delta": {"stop_reason": stop}},
            {"type": "message_stop"},
        )


def attempt(monkeypatch, capsys, provider, billing, model, reply):
    adapter = {"codex": codex, "claude": claude}[provider]
    sent = []

    @contextmanager
    def request(host, path, *, headers, body):
        assert host == adapter.HOST
        if provider == "codex":
            assert headers["Authorization"] == (
                "Bearer plan" if billing == "plan" else "Bearer invented"
            )
        else:
            assert billing == "api" and headers["x-api-key"] == "invented"
        sent.append(json.loads(body))
        yield stream(provider, reply)

    monkeypatch.setattr(signin, "access_token", lambda: "plan")
    monkeypatch.setattr(adapter, "request", request)
    result = invoke(
        monkeypatch,
        capsys,
        "propose",
        billing,
        {**DATA, "question": QUESTION, "model": model},
        "--confirm",
        provider=provider,
    )
    assert len(sent) == 1 and sent[0]["model"] == model
    assert result["billing"] == billing and result["provider"] == provider
    assert result["budget"]["calls"] == 1 and result["budget"]["tokens"] == 32
    assert result["model"] == "demo" and result["requested_model"] == model
    assert result["recipient"] == adapter.HOST and result["shared"] == {
        "question": QUESTION
    }
    assert result["usage"]["total_tokens"] == 32
    return sent[0], result


@pytest.mark.parametrize(
    "provider,billing,model",
    ROUTES + [("codex", "api", "other"), ("claude", "api", "other")],
)
def test_native_schema_where_supported_and_same_closed_decoding_everywhere(
    provider, billing, model, monkeypatch, capsys
):
    valid = {"version": 1, "kind": "criteria", "criteria": FIELDS}
    wire, result = attempt(
        monkeypatch, capsys, provider, billing, model, json.dumps(valid)
    )
    assert FIELDS.items() <= result["proposal"]["criteria"].items()
    if billing == "plan" or model == "other":
        assert "text" not in wire and "output_config" not in wire
    else:
        config = (wire.get("text") or wire["output_config"])["format"]
        if provider == "codex":
            assert config["strict"] is True
        assert config["type"] == "json_schema"
        schema = config["schema"]
        assert set(schema["required"]) == set(valid)
        assert not schema["additionalProperties"]
        nested = schema["properties"]["criteria"]
        assert set(nested["required"]) == candidates.FILTERS
        assert not nested["additionalProperties"]
    for bad in (
        json.dumps({"action": "show", "criteria": FIELDS}),
        json.dumps({**valid, "version": True}),
        json.dumps({**valid, "criteria": {**FIELDS, "path": None}}),
        json.dumps(valid).replace('"largest": 5', '"largest": 9, "largest": 5'),
        "provider text",
    ):
        _, result = attempt(monkeypatch, capsys, provider, billing, model, bad)
        assert result["failure"] == "malformed"
        assert "proposal" not in result and "answer" not in result


@pytest.mark.parametrize("provider,billing,model", ROUTES)
@pytest.mark.parametrize(
    "failure",
    [
        "disconnect",
        "timeout",
        "malformed",
        "truncated",
        "refusal",
        "rate_limit",
        "model_unavailable",
    ],
)
def test_preserve_receipts_for_interrupted_streams(
    provider, billing, model, failure, monkeypatch, capsys
):
    _, result = attempt(monkeypatch, capsys, provider, billing, model, failure)
    assert result["failure"] == failure
    assert "proposal" not in result and "answer" not in result
    assert "provider text" not in repr(result)


def test_failed_plan_sign_in_is_not_a_model_call(monkeypatch, capsys):
    def offline():
        raise Failure("disconnected")

    monkeypatch.setattr(signin, "access_token", offline)
    result = invoke(monkeypatch, capsys, "explain", "plan", DATA, "--confirm")
    assert result["status"] == "disconnected"
    assert result["budget"]["calls"] == result["budget"]["tokens"] == 0
    assert "shared" not in result and "usage" not in result
