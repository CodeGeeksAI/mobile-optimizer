"""Provider simulations. No phone, account, model request or installed client."""

import base64
import io
import json
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import pytest
from mobopt.assistant import claude, codex, signin
from mobopt.assistant.network import Failure
from mobopt.cli import main

REPORT = {
    "serial": "FAKE123",
    "total_bytes": 1000,
    "free_bytes": 50,
    "root": "/sdcard/",
    "files": {
        "status": "partial",
        "largest": [{"path": "/sdcard/private.jpg"}],
        "categories": [
            {"name": "Images", "bytes": 300, "count": 3},
            {"name": "private.jpg", "bytes": 100, "count": 1},
        ],
    },
}
DATA = {"question": "Quanto spazio ho?", "report": REPORT, "api_key": "invented"}


def invoke(monkeypatch, capsys, step, billing, payload, *flags, provider="codex"):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert (
        main(
            [
                "--json",
                "assistant",
                step,
                "--provider",
                provider,
                "--billing",
                billing,
                *flags,
            ]
        )
        == 0
    )
    output = capsys.readouterr()
    assert "invented" not in output.out + output.err
    return json.loads(output.out)["data"]


def test_preview_and_plain_text_only(monkeypatch, capsys):
    calls = []

    @contextmanager
    def request(host, path, *, headers, body):
        assert host == "api.openai.com" and path == "/v1/responses"
        calls.append(json.loads(body))
        yield [
            b'data: {"type":"response.completed","response":{"model":"demo","output":[{"type":"function_call","name":"delete"},{"type":"message","content":[{"type":"output_text","text":"<script>remove()</script>"}]}]}}'
        ]

    monkeypatch.setattr(codex, "request", request)
    assert invoke(monkeypatch, capsys, "connect", "api", DATA)["status"] == "connected"
    assert invoke(monkeypatch, capsys, "explain", "api", DATA)["status"] == "preview"
    assert not calls
    result = invoke(monkeypatch, capsys, "explain", "api", DATA, "--confirm")
    assert "remove" not in repr(result) and "proposal" not in result
    assert "Liberi 50 B (5,0%)" in result["answer"]
    assert "Scansione parziale" in result["answer"]
    assert len(calls) == 1
    sent = calls[0]
    assert "tools" not in sent and sent["store"] is False
    prompt = sent["input"][0]["content"]
    assert (
        "Quanto spazio" in prompt and "Images" not in prompt and "partial" not in prompt
    )
    assert all(
        value not in prompt for value in ("FAKE123", "private", "sdcard", "invented")
    )


@pytest.mark.parametrize("reason", ["denied", "cancelled", "prerequisite"])
def test_plan_login_errors_do_not_switch_to_api(monkeypatch, capsys, reason):
    def reject():
        raise Failure(reason)

    monkeypatch.setattr(signin, "connect", reject)
    result = invoke(monkeypatch, capsys, "connect", "plan", DATA)
    assert result["billing"] == "plan" and result["status"] == reason


def test_plan_quota_and_private_literals(monkeypatch, capsys):
    @contextmanager
    def limit(*args, **kwargs):
        assert kwargs["headers"]["Authorization"] == "Bearer simulated"
        yield [
            b'data: {"type":"response.failed","response":{"error":{"code":"subscription_sharing_usage_limit_exceeded"}}}'
        ]

    monkeypatch.setattr(signin, "access_token", lambda: "simulated")
    monkeypatch.setattr(
        codex,
        "read_json",
        lambda *a, **k: {"models": [{"visibility": "list", "slug": "demo"}]},
    )
    monkeypatch.setattr(codex, "request", limit)
    assert (
        invoke(monkeypatch, capsys, "explain", "plan", DATA, "--confirm")["status"]
        == "limit"
    )
    file_request = {**DATA, "question": "Where is private.jpg?"}
    preview = invoke(monkeypatch, capsys, "explain", "plan", file_request, "--confirm")
    assert preview["status"] == "preview"
    assert "private.jpg" not in repr(preview)
    for query in ("FAKE123", "/sdcard/example"):
        payload = {**DATA, "question": query}
        assert (
            invoke(monkeypatch, capsys, "explain", "plan", payload, "--confirm")[
                "status"
            ]
            == "private"
        )


@pytest.mark.parametrize(
    "openssl",
    sorted(
        {
            p
            for p in (shutil.which("openssl"), "/usr/bin/openssl")
            if p and Path(p).exists()
        }
    ),
)
def test_local_openssl_id_validation(openssl, monkeypatch, tmp_path):
    """Make a throwaway signing fixture, verify, then reject a wrong nonce."""

    def run(*args, data=b""):
        return subprocess.run(
            [openssl, *args], input=data, capture_output=True, check=True, cwd=tmp_path
        ).stdout

    def encode(data):
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

    run("genrsa", "-out", "fixture", "2048")
    n = bytes.fromhex(
        run("rsa", "-in", "fixture", "-modulus", "-noout").decode().split("=")[1]
    )
    key = {"kty": "RSA", "kid": "one", "n": encode(n), "e": "AQAB"}
    monkeypatch.setattr(signin, "read_json", lambda *a: {"keys": [key]})
    monkeypatch.setattr(signin.shutil, "which", lambda _name: openssl)
    header = encode(b'{"alg":"RS256","kid":"one"}')
    claims = {
        "iss": "https://auth.openai.com",
        "aud": "example",
        "nonce": "fresh",
        "sub": "sample",
        "exp": time.time() + 120,
    }
    signed = header + "." + encode(json.dumps(claims).encode())
    signature = run("dgst", "-sha256", "-sign", "fixture", data=signed.encode())
    token = signed + "." + encode(signature)
    assert signin._identity(token, "example", "fresh") == "sample"
    with pytest.raises(Failure):
        signin._identity(token, "example", "different")
    with pytest.raises(Failure):
        signin._identity(signed + ".AAAA", "example", "fresh")


def test_malformed_identity_never_saves_a_session(monkeypatch, capsys, optimizer_home):
    monkeypatch.setattr(signin.shutil, "which", lambda _: "simulated")
    monkeypatch.setattr(signin, "_authorize", lambda *args: {"client_id": "demo"})
    monkeypatch.setattr(signin, "_exchange", lambda *_: {"id_token": "malformed"})
    assert invoke(monkeypatch, capsys, "connect", "plan", DATA)["status"] == "denied"
    assert not (optimizer_home / "chatgpt" / "session.json").exists()


def test_registration_uses_loopback_state_and_rejects_denied_consent(monkeypatch):
    from http.client import HTTPConnection
    from threading import Thread
    from urllib.parse import parse_qs, urlencode, urlsplit

    def browser(url):
        address = urlsplit(url)
        assert address.hostname == "auth.openai.com"
        params = parse_qs(address.query)
        assert params["client_id"] == ["dynamic_agent_client"]
        assert params["code_challenge_method"] == ["S256"]
        redirect = urlsplit(params["redirect_uri"][0])
        assert redirect.hostname == "127.0.0.1"

        def callback():
            client = HTTPConnection(redirect.hostname, redirect.port, timeout=5)
            query = urlencode({"state": params["state"][0], "error": "access_denied"})
            client.request("GET", redirect.path + "?" + query)
            client.getresponse().read()
            client.close()

        Thread(target=callback).start()
        return True

    monkeypatch.setattr(signin.webbrowser, "open", browser)
    with pytest.raises(Failure, match="denied"):
        signin._authorize(signin.DYNAMIC, "local", "example", "nonce")


@pytest.mark.parametrize(
    "reason", ["credentials", "unsupported", "denied", "limit", "answered"]
)
def test_claude_is_an_explicit_separate_route(monkeypatch, capsys, reason):
    sent = []

    @contextmanager
    def reply(host, path, *, headers, body):
        assert host == "api.anthropic.com" and path == "/v1/messages"
        assert headers["x-api-key"] == "invented" and "Authorization" not in headers
        document = json.loads(body)
        assert "tools" not in document and len(document["messages"]) == 1
        prompt = document["messages"][0]["content"]
        assert "Quanto spazio" in prompt and "Images" not in prompt
        assert all(
            value not in prompt
            for value in ("FAKE123", "private", "sdcard", "invented")
        )
        sent.append(document)
        if reason in ("limit", "denied"):
            raise Failure(reason)
        yield sse(
            {"type": "message_start", "message": {"model": "sample"}},
            {
                "type": "content_block_delta",
                "delta": {"type": "text_delta", "text": "Hai 50 byte liberi."},
            },
            {"type": "message_delta", "delta": {"stop_reason": "end_turn"}},
            {"type": "message_stop"},
        )

    monkeypatch.setattr(claude, "request", reply)
    monkeypatch.setattr(
        signin, "access_token", lambda: pytest.fail("ChatGPT is unrelated")
    )
    monkeypatch.setattr(
        codex, "explain", lambda *a: pytest.fail("unexpected provider switch")
    )
    payload = {**DATA, "api_key": ""} if reason == "credentials" else DATA
    mode = "plan" if reason == "unsupported" else "api"
    result = invoke(
        monkeypatch, capsys, "explain", mode, payload, "--confirm", provider="claude"
    )
    assert result["provider"] == "claude" and result["status"] == reason
    assert len(sent) == (0 if reason in ("unsupported", "credentials") else 1)
    if reason == "answered":
        assert "Liberi 50 B (5,0%)" in result["answer"]
        assert "Immagini · 3 · 300 B" in result["answer"]


def sse(*events):
    return [b"data: " + json.dumps(event).encode() + b"\n" for event in events]


@pytest.mark.parametrize("provider", ["codex", "claude"])
def test_catalog_model_change_and_final_usage(monkeypatch, capsys, provider):
    plan = provider == "codex"
    billing = "plan" if plan else "api"
    adapter = codex if plan else claude
    sent = []
    monkeypatch.setattr(signin, "access_token", lambda: "simulated")

    def list_models(host, path, *, headers):
        assert path.startswith("/v1/models")
        if plan:
            assert headers["Authorization"] == "Bearer simulated"
            return {
                "models": [
                    {
                        "slug": "sample-a",
                        "display_name": "Model A",
                        "visibility": "list",
                    },
                    {
                        "slug": "sample-b",
                        "display_name": "Model B",
                        "visibility": "list",
                    },
                    {"slug": "hidden", "visibility": "hidden"},
                ]
            }
        return {
            "data": [
                {"id": "sample-a", "display_name": "Model A"},
                {"id": "sample-b", "display_name": "Model B"},
            ]
        }

    @contextmanager
    def inference(host, path, *, headers, body):
        model = json.loads(body)["model"]
        sent.append(model)
        reported = model + "-snapshot"
        if model == "unavailable":
            if plan:
                yield sse(
                    {
                        "type": "response.failed",
                        "response": {"error": {"code": "model_not_found"}},
                    }
                )
            else:
                yield sse({"type": "error", "error": {"type": "not_found_error"}})
        elif plan:
            yield sse(
                {
                    "type": "response.in_progress",
                    "response": {"usage": {"input_tokens": 30, "output_tokens": 7}},
                },
                {
                    "type": "response.in_progress",
                    "response": {"usage": {"input_tokens": 30, "output_tokens": 7}},
                },
                {
                    "type": "response.completed",
                    "response": {
                        "output": [
                            {
                                "type": "message",
                                "content": [
                                    {"type": "output_text", "text": "50 bytes free"}
                                ],
                            }
                        ],
                        "model": reported,
                        "usage": {
                            "input_tokens": 30,
                            "output_tokens": 7,
                            "total_tokens": 37,
                        },
                    },
                },
            )
        else:
            yield sse(
                {
                    "type": "message_start",
                    "message": {
                        "model": reported,
                        "usage": {
                            "input_tokens": 15,
                            "cache_read_input_tokens": 10,
                            "cache_creation_input_tokens": 5,
                        },
                    },
                },
                {
                    "type": "content_block_delta",
                    "delta": {"type": "text_delta", "text": "50 bytes free"},
                },
                {"type": "message_delta", "usage": {"output_tokens": 7}},
                {
                    "type": "message_delta",
                    "usage": {"output_tokens": 7},
                    "delta": {"stop_reason": "end_turn"},
                },
                {"type": "message_stop"},
            )

    monkeypatch.setattr(adapter, "read_json", list_models)
    monkeypatch.setattr(adapter, "request", inference)
    catalog = invoke(monkeypatch, capsys, "models", billing, DATA, provider=provider)
    assert catalog["models"] == [
        {"id": "sample-a", "name": "Model A"},
        {"id": "sample-b", "name": "Model B"},
    ]
    assert not sent
    for model in ("sample-a", "sample-b", "unavailable"):
        result = invoke(
            monkeypatch,
            capsys,
            "explain",
            billing,
            {**DATA, "model": model},
            "--confirm",
            provider=provider,
        )
        if model == "unavailable":
            assert result["status"] == "rejected"
        else:
            assert result["model"] == model + "-snapshot"
            assert result["usage"] == {
                "input_tokens": 30,
                "output_tokens": 7,
                "total_tokens": 37,
            }
            assert result["estimated_cost_usd"] is None
    assert sent == ["sample-a", "sample-b", "unavailable"]


def test_codex_callback_accepts_singleton_audience_but_rejects_untrusted(
    monkeypatch, optimizer_home
):
    def encoded(obj):
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")

    claims = {
        "iss": "https://auth.openai.com",
        "aud": ["issued"],
        "sub": "example",
        "exp": time.time() + 300,
    }

    def authorize(client, host_id, verifier, nonce):
        claims["nonce"] = nonce
        return {"client_id": "issued"}

    def exchange(fields):
        header = encoded({"alg": "RS256", "kid": "sample"})
        return {
            "scope": signin.PERMISSION,
            "access_token": "fake",
            "expires_at": time.time() + 300,
            "id_token": header + "." + encoded(claims) + ".AAAA",
        }

    monkeypatch.setattr(signin, "_authorize", authorize)
    monkeypatch.setattr(signin, "_exchange", exchange)
    monkeypatch.setattr(signin.shutil, "which", lambda _: "simulated")
    monkeypatch.setattr(
        signin, "read_json", lambda *a: {"keys": [{"kid": "sample", "kty": "RSA"}]}
    )
    monkeypatch.setattr(signin, "_verify_signature", lambda *args: None)
    for bad in ([], ["other"], ["issued", "other"], "other"):
        claims["aud"] = bad
        with pytest.raises(Failure, match="denied"):
            signin.connect()
        assert not signin._read("session.json")
    claims["aud"] = ["issued"]
    signin.connect()
    assert signin.access_token() == "fake"
    claims["azp"] = "other"
    with pytest.raises(Failure, match="denied"):
        signin.connect()


def test_local_status_never_refreshes_or_returns_credentials(
    monkeypatch, optimizer_home, capsys
):
    monkeypatch.setattr(signin, "_exchange", lambda *_: pytest.fail("network"))

    def status():
        data = invoke(monkeypatch, capsys, "status", "plan", None)
        assert set(data) == {"status", "provider", "billing"}
        return data["status"]

    assert status() == "disconnected"
    session = {
        "scope": signin.PERMISSION,
        "subject": "fake",
        "client_id": "test",
        "access_token": "invented",
        "expires_at": time.time() - 10,
    }
    signin._write("session.json", session)
    assert status() == "disconnected"
    signin._write("session.json", {**session, "refresh_token": "invented"})
    assert status() == "connected"
    signin._write("session.json", {**session, "expires_at": time.time() + 300})
    assert status() == "connected"


@pytest.mark.parametrize("question", ["show photos" + " " * 1600, "show photos\x00", 1])
@pytest.mark.parametrize("step", ["propose", "explain"])
def test_invalid_question_never_reaches_provider(monkeypatch, capsys, question, step):
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("unexpected request"))
    payload = {**DATA, "question": question}
    result = invoke(monkeypatch, capsys, step, "api", payload, "--confirm")
    assert result["status"] == "invalid"


@pytest.mark.parametrize("answer", ["a" * 64001, "ok\x00", {}, None])
def test_reject_unsavable_answers(monkeypatch, capsys, answer):
    monkeypatch.setattr(codex, "explain", lambda *_: {"answer": answer})
    result = invoke(monkeypatch, capsys, "explain", "api", DATA, "--confirm")
    assert result["status"] == "rejected"
    assert "answer" not in result


@pytest.mark.parametrize("serial", [{}, {"serial": None}])
def test_cli_serial_is_protected_even_when_missing_in_report(
    monkeypatch, capsys, serial
):
    payload = {
        "question": "How much space is free on FAKESERIAL?",
        "report": {"total_bytes": 1000, "free_bytes": 50, **serial},
    }
    monkeypatch.setattr(codex, "explain", lambda *_: pytest.fail("shared serial"))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert (
        main(
            [
                "--serial",
                "FAKESERIAL",
                "--json",
                "assistant",
                "explain",
                "--provider",
                "codex",
                "--billing",
                "plan",
                "--confirm",
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)["data"]
    assert data["status"] == "private" and "shared" not in data
