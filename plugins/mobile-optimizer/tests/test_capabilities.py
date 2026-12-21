"""Public local help and scope checks, including saved workspaces."""

import io
import json
import sys

import pytest

from mobopt import cli
from mobopt.assistant import claude, codex


@pytest.fixture
def ask(monkeypatch, capsys, optimizer_home):
    def forbidden(*args, **kwargs):
        pytest.fail("help and redirects must not contact a provider or adb")

    monkeypatch.setattr(cli, "select_device", forbidden)
    for adapter in (claude, codex):
        monkeypatch.setattr(adapter, "explain", forbidden)

    def invoke(question, *args, **payload):
        data = {"question": question, **payload}
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data)))
        assert cli.main(["--json", *args]) == 0
        return json.loads(capsys.readouterr().out)["data"]

    return invoke


def test_installed_tools_follow_phone_state(ask):
    question = "Cosa puoi fare con questo telefono?"
    live = ask(question, "--serial", "TEST", "conversations", "ask", "--connected")
    assert live["status"] == "help"
    assert "Posso cercare" in live["answer"]
    tools = live["capabilities"]
    assert tools["files"]["available"]
    assert tools["files"]["permissions"] == ["adb_read"]
    assert tools["slowness"]["views"] == ["diagnostic"]
    assert "exclude_photos" in tools["reclaim"]["inputs"]
    assert not tools["reclaim"]["side_effects"]
    assert tools["show"]["views"] == ["list", "grid"]
    assert "criteria" in tools["show"]["inputs"]
    assert "draft" in tools["prepare"]["outputs"]
    assert "draft_only" in tools["prepare"]["side_effects"]
    assert "history" in tools
    assert "battery" not in tools
    assert (
        tools
        == ask(question, "assistant", "propose", report={"serial": "TEST"})[
            "capabilities"
        ]
    )
    saved = ask("What can you do?", "--serial", "TEST", "conversations", "ask")
    assert "saved measurements" in saved["answer"]
    assert "USB debugging" in saved["answer"]
    assert saved["capabilities"]["history"]["available"]
    assert not saved["capabilities"]["files"]["available"]
    assert not saved["capabilities"]["slowness"]["available"]
    assert not saved["capabilities"]["reclaim"]["available"]
    assert saved["capabilities"]["storage"]["missing"] == ["authorized_android"]
    assert (
        saved["capabilities"]
        == ask(
            question,
            "assistant",
            "propose",
            report={"serial": "TEST", "historical": True},
        )["capabilities"]
    )
    disconnected = ask("help", "conversations", "ask")
    assert not any(t["available"] for t in disconnected["capabilities"].values())


@pytest.mark.parametrize("provider", ["codex", "claude"])
@pytest.mark.parametrize("step", ["explain", "propose"])
@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Explain the weather", "manage your phone"),
        ("Tell me about Venice", "manage your phone"),
        ("Spiegami la relatività", "gestire il telefono"),
        ("Spiegami lo spazio cosmico", "gestire il telefono"),
        ("What is the battery temperature?", "diagnostic is unavailable"),
        ("Controlla la batteria", "diagnosi non è disponibile"),
    ],
)
def test_no_general_chat_or_unmeasured_diagnosis(
    ask, provider, step, question, expected
):
    result = ask(
        question,
        "assistant",
        step,
        "--provider",
        provider,
        "--billing",
        "api",
        "--confirm",
        report={"serial": "TEST", "total_bytes": 100, "free_bytes": 50},
        api_key="fixture",
    )
    assert result["status"] == "redirect"
    assert expected in result["answer"]
    assert "proposal" not in result and "shared" not in result


def test_history_cannot_turn_other_topics_into_storage(ask):
    result = ask(
        "Free 20 GB without losing photos", "--serial", "TEST", "conversations", "ask"
    )
    assert (
        result["status"] == "redirect"
        and "Connect an Android phone" in result["answer"]
    )
    result = ask(
        "Tell me about outer space", "--serial", "TEST", "conversations", "ask"
    )
    assert result["status"] == "redirect"
    assert "manage your phone" in result["answer"]
    result = ask("Mostra i video", "--serial", "TEST", "conversations", "ask")
    assert "Collega" in result["answer"]
