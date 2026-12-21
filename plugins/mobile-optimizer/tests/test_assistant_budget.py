"""No accounts, network, phone, timing sleeps or operator data."""

import json
from contextlib import contextmanager

import pytest
from mobopt.assistant import budget, claude, codex, signin
from mobopt.assistant.budget import Budget, BudgetLimit
from test_assistant import DATA, invoke, sse
from test_proposals import ask


def test_small_limit_preserves_storage_evidence_without_disclosure(monkeypatch, capsys):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unfunded call"))
    result = invoke(
        monkeypatch, capsys, "explain", "api", {**DATA, "token_limit": 42}, "--confirm"
    )
    assert result["limit_reason"] == "tokens"
    assert result["budget"] == Budget(token_limit=42).state()
    assert "Liberi 50 B" in result["partial"] and "shared" not in result


@pytest.mark.parametrize("provider", ["codex", "claude"])
def test_reserve_context_and_bound_truncated_api_attempt(monkeypatch, capsys, provider):
    @contextmanager
    def stream(host, path, *, headers, body):
        data = json.loads(body)
        prompt = (data.get("messages") or data["input"])[0]["content"]
        allowance = data.get("max_output_tokens") or data["max_tokens"]
        assert 16 <= allowance < 1024
        assert allowance + len(prompt.encode()) + 64 == 1000
        if provider == "codex":
            yield sse(
                {
                    "type": "response.incomplete",
                    "response": {"incomplete_details": {"reason": "max_output_tokens"}},
                }
            )
        else:
            yield sse(
                {"type": "message_delta", "delta": {"stop_reason": "max_tokens"}},
                {"type": "message_stop"},
            )

    monkeypatch.setattr({"codex": codex, "claude": claude}[provider], "request", stream)
    result = invoke(
        monkeypatch,
        capsys,
        "explain",
        "api",
        {**DATA, "token_limit": 1000},
        "--confirm",
        provider=provider,
    )
    assert result["limit_reason"] == "tokens" and "answer" not in result
    assert result["budget"]["tokens"] == 1000
    assert result["usage"]["total_tokens"] is None


def test_plan_keeps_request_shape_and_stops_a_long_stream(monkeypatch, capsys):
    @contextmanager
    def stream(host, path, *, headers, body):
        assert set(json.loads(body)) == {"model", "store", "stream", "input"}
        yield sse(
            {"type": "response.output_text.delta", "delta": "è" * 520},
            {"type": "error"},
        )

    monkeypatch.setattr(codex, "request", stream)
    monkeypatch.setattr(signin, "access_token", lambda: "simulated")
    result = invoke(
        monkeypatch, capsys, "explain", "plan", {**DATA, "model": "demo"}, "--confirm"
    )
    assert result["billing"] == "plan" and result["limit_reason"] == "tokens"
    assert (
        1024 < result["budget"]["tokens"] < 10000
        and result["usage"]["total_tokens"] is None
    )


def test_correction_requires_fresh_consent_and_cannot_repeat(monkeypatch, capsys):
    prompts = []

    def invalid(prompt, *args):
        prompts.append(prompt)
        return {
            "answer": '{"command":"never disclose this text"}',
            "usage": {"input_tokens": 15, "output_tokens": 8},
        }

    monkeypatch.setattr(codex, "explain", invalid)
    question = "Show videos excluding July sorted by size, first five"

    def send(**kwargs):
        return ask(
            monkeypatch, capsys, question, provider="codex", confirm=True, **kwargs
        )

    review = send()
    assert review["status"] == "preview"
    first = send(consent=review["disclosure_id"])
    assert first["budget"]["correcting"] and first["budget"]["tokens"] == 23
    retry = send(consent=review["disclosure_id"], budget=first["budget"])
    assert retry["status"] == "preview" and len(prompts) == 1
    second = send(consent=retry["disclosure_id"], budget=first["budget"])
    assert second["limit_reason"] == "correction"
    assert second["budget"]["tokens"] == 46 and second["budget"]["calls"] == 2
    assert "never disclose" not in prompts[1] and prompts[0] != prompts[1]
    review = send(budget=second["budget"])
    stopped = send(consent=review["disclosure_id"], budget=second["budget"])
    assert stopped["limit_reason"] == "correction" and len(prompts) == 2


def test_network_failures_charge_each_attempt_and_never_loop(monkeypatch, capsys):
    calls = []

    def interrupted(*args):
        calls.append(args[1])
        raise OSError("private diagnostic")

    monkeypatch.setattr(codex, "explain", interrupted)
    state = None
    for attempt in range(1, 5):
        result = invoke(
            monkeypatch,
            capsys,
            "explain",
            "api",
            {**DATA, "budget": state},
            "--confirm",
        )
        state = result["budget"]
        assert state["token_limit"] == 10000
        assert state["calls"] == min(attempt, 3) == len(calls)
        assert state["tokens"] >= state["calls"] * 1024
        assert result["limit_reason"] == ("calls" if attempt >= 3 else None)
        assert "private diagnostic" not in repr(result)
    assert calls == ["api"] * 3


def test_only_provider_wait_counts_and_late_answers_are_discarded(monkeypatch, capsys):
    clock = iter([1, 21, 1000, 1040])
    monkeypatch.setattr(budget, "monotonic", lambda: next(clock))
    deadlines = []

    def script(send, output, seconds):
        deadlines.append(seconds)
        if len(deadlines) == 1:
            raise OSError
        return {"answer": "{}", "usage": {"total_tokens": 42}}

    monkeypatch.setattr(budget, "bounded_call", script)
    first = invoke(monkeypatch, capsys, "explain", "api", DATA, "--confirm")
    assert first["budget"]["wait_ms"] == 20000
    second = invoke(
        monkeypatch,
        capsys,
        "explain",
        "api",
        {**DATA, "budget": first["budget"]},
        "--confirm",
    )
    assert deadlines == [60, 40]
    assert second["limit_reason"] == "wait" and "answer" not in second
    assert second["budget"]["tokens"] == first["budget"]["tokens"] + 42
    assert second["budget"]["wait_ms"] == 60000


def test_a_scan_is_one_consultation_and_a_new_budget_is_explicit():
    work = Budget()
    for _ in range(10):
        work.consult()
    with pytest.raises(BudgetLimit, match="consultations"):
        work.consult()
    assert work.state() == Budget(consultations=10).state()
    renewed = Budget()
    renewed.consult()
    assert renewed.consultations == 1


def test_rejected_response_retains_measured_usage(monkeypatch, capsys):
    monkeypatch.setattr(
        codex, "explain", lambda *_: {"answer": "", "usage": {"total_tokens": 46}}
    )
    result = invoke(monkeypatch, capsys, "explain", "api", DATA, "--confirm")
    assert result["status"] == "rejected"
    assert result["budget"]["tokens"] == result["usage"]["total_tokens"] == 46
    assert result["budget"]["calls"] == 1
