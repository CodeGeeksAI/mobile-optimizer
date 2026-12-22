"""One local interpretation across the desktop resolver and host candidates."""

from datetime import date, datetime, timezone

import pytest
from mobopt import diagnostic_history
from mobopt.assistant import capabilities, codex, maintenance
from test_assistant import DATA, invoke
from test_candidates import submit as submit
from test_capabilities import ask as ask
from test_evidence import turn


@pytest.mark.parametrize(
    "question, action, fields",
    [
        ("Quali app non uso da sei mesi?", "apps", dict(filter="unused", months=6)),
        (
            "Which apps haven’t I used in six months?",
            "apps",
            dict(filter="unused", months=6),
        ),
        ("Show unused apps for 61 days", "apps", dict(filter="unused", days=61)),
        ("Mostra le app preinstallate", "apps", dict(filter="preinstalled")),
        ("Apri le miniature", "cleanup", dict(group="thumbnail-cache")),
        ("Show temporary files", "cleanup", dict(group="temp-files")),
        ("Open performance", "performance", {}),
        ("What is the battery temperature?", "health", dict(indicator="temperature_c")),
        ("Controlla la batteria", "health", dict(indicator="battery_condition")),
        ("Diagnostic history for the last 7 days", "diagnostics", dict(days=7)),
    ],
)
def test_views_match_host_and_manual_controls(ask, submit, question, action, fields):
    local = ask(question, "--serial", "TEST", "conversations", "ask", "--connected")
    assert local["status"] == "maintenance"
    if "months" in fields:
        assert local["proposal"]["days"] == maintenance.age_days(6, date.today())
    else:
        assert local["proposal"] == {"action": action, **fields}
    for result in (
        submit(turn(question, action, **fields)),
        ask(
            question,
            "assistant",
            "propose",
            "--provider",
            "codex",
            "--billing",
            "api",
            "--confirm",
            report={"serial": "TEST"},
        ),
    ):
        assert result["status"] == "proposed"
        assert result["proposal"] == local["proposal"]
        assert "shared" not in result and "approval" not in result


def test_calendar_threshold():
    assert maintenance.age_days(6, date(2024, 8, 31)) == 184
    assert maintenance.age_days(1, date(2023, 3, 31)) == 31


def test_saved_diagnostics_are_offline_and_scoped(ask, submit):
    stamp = datetime.now(timezone.utc).isoformat()
    day = date.today().isoformat()
    assert diagnostic_history.save(
        "FAKE123", "performance", dict(measured_at=stamp, cpu_percent=0)
    )
    question = f"What was the CPU usage on {day}?"
    data = ask(question, "--serial", "FAKE123", "conversations", "ask")
    assert data["status"] == "maintenance"
    assert stamp in data["answer"] and "0%" in data["answer"]
    assert data["proposal"] == dict(action="diagnostics", date_from=day, date_to=day)
    host = submit(
        turn(question, "diagnostics", date_from=day, date_to=day, metric="cpu_percent")
    )
    assert host["answer"] == data["answer"]
    other = ask(question, "--serial", "TEST", "conversations", "ask")
    assert "No saved reading" in other["answer"]
    assert (
        ask("Open health", "--serial", "TEST", "conversations", "ask")["reason"]
        == "device_unavailable"
    )
    help = ask("Help", "--serial", "TEST", "conversations", "ask")
    assert (
        help["capabilities"]["diagnostics"]["available"]
        and not help["capabilities"]["apps"]["available"]
    )


@pytest.mark.parametrize(
    "candidate",
    [
        turn("Unused apps for 6 months", "apps", filter="unused", days=60),
        turn(
            "Unused apps for 6 months except games", "apps", filter="unused", months=6
        ),
        turn("Unused apps for 1 month", "apps", filter="unused", months=True),
        turn("Open cleanup", "cleanup", group="gallery-bin"),
        turn("Open cleanup", "cleanup", confirm=True),
        turn("Open health", "health", serial="OTHER"),
        turn("Open diagnostic history", "diagnostics", days=7),
        turn("Show performance", "performance", command="execute"),
        turn("Show performance", "execute"),
    ],
)
def test_unverified_views_fail_closed(submit, candidate):
    data = submit(candidate)
    assert data["status"] in {"invalid", "clarify"}
    assert "proposal" not in data and "shared" not in data


def test_ambiguous_request_stays_local(ask, monkeypatch):
    for question in (
        "Show that app",
        "Check process org.example",
        "Mostra app private escluse le foto",
    ):
        data = ask(
            question,
            "assistant",
            "propose",
            "--provider",
            "claude",
            "--billing",
            "api",
            "--confirm",
            report={"serial": "TEST"},
        )
        assert (
            data["status"] == "clarify"
            and "shared" not in data
            and "proposal" not in data
        )
    monkeypatch.setattr(capabilities, "catalog", lambda **_: {})
    assert (
        ask("Open apps", "--serial", "TEST", "assistant", "propose")["reason"]
        == "unsupported"
    )


def test_explanation_refusal_and_failure_preserve_local_result(monkeypatch, capsys):
    report = dict(
        DATA["report"],
        usage_history=["secret"],
        processes=["private"],
        apps=["org.example"],
    )
    sent = []

    def unavailable(prompt, *args):
        sent.append(prompt)
        raise TimeoutError

    monkeypatch.setattr(codex, "explain", unavailable)
    payload = dict(DATA, report=report)
    preview = invoke(monkeypatch, capsys, "explain", "api", payload)
    assert preview["shared"] == {
        "question": DATA["question"],
        "free_bytes": 50,
        "total_bytes": 1000,
    }
    assert not sent
    local = invoke(
        monkeypatch, capsys, "propose", "api", dict(payload, question="Open apps")
    )
    assert local["proposal"]["action"] == "apps" and not sent
    failure = invoke(
        monkeypatch,
        capsys,
        "explain",
        "api",
        dict(payload, consent=preview["disclosure_id"]),
        "--confirm",
    )
    assert failure["status"] == "network" and "50 B" in failure["partial"]
    assert len(sent) == 1 and not any(
        word in sent[0] for word in ("secret", "private", "org.example", "FAKE123")
    )
    assert "proposal" not in failure
