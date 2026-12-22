"""Restart with colliding profile names. No phone, provider or private data required."""

import io
import json
import sys
from datetime import date, datetime, timedelta, timezone

import pytest

from mobopt import cli, profiles, runlog, storage_history
from mobopt.render import Report
from test_proposals import ask as propose


@pytest.fixture
def call(monkeypatch, capsys):
    monkeypatch.setattr(cli, "select_device", lambda serial: pytest.fail("opened adb"))

    def invoke(phone, *args, data=None, fail=False):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data)))
        code = cli.main(["--json", "--serial", phone, "conversations", *args])
        output = capsys.readouterr()
        if fail:
            assert code == 2 and not output.out
            return
        assert code == 0, output.err
        return json.loads(output.out)["data"]

    return invoke


def test_history_is_text_only_per_phone_and_cannot_revive_erased_threads(
    call, optimizer_home
):
    a, b = "FAKE:A", "FAKE_A"
    for serial in (a, b):
        profiles.saved_profiles(seen=serial, rename=("Camera", serial))
    runlog.record(a, "move", "detail", None, outcome="moved")
    turn = dict(question="Move those", answer="Review a move")
    call(a, "append", data=turn)
    assert not (optimizer_home / "conversations").exists()
    for data in (
        {**turn, "api_key": "demo"},
        {**turn, "proposal": {}},
        {**turn, "approved": True},
        {**turn, "answer": 1},
    ):
        call(a, "append", "--confirm", data=data, fail=True)
    thread = call(a, "append", "--confirm", data=turn)["id"]
    assert call(b, "list")["conversations"] == []
    for step in ("open", "delete", "append"):
        confirm = [] if step == "open" else ["--confirm"]
        call(b, step, "--id", thread, *confirm, data=turn, fail=True)
    call(a, "history", "--history", "off", "--confirm")
    call(a, "append", "--confirm", data=turn, fail=True)
    assert not call(a, "list")["history"] and call(b, "list")["history"]
    assert call(a, "open", "--id", thread)["turns"][0]["answer"] == turn["answer"]
    call(a, "history", "--history", "on", "--confirm")
    result = call(a, "append", "--id", thread, "--confirm", data=turn)
    assert len(result["turns"]) == 2
    assert set(result["turns"][1]) == {"time", "question", "answer"}
    call(a, "delete", "--id", thread)
    assert call(a, "list")["conversations"][0]["count"] == 2
    call(a, "delete", "--id", thread, "--confirm")
    call(a, "append", "--id", thread, "--confirm", data=turn, fail=True)
    assert not call(a, "list")["conversations"]
    assert len(runlog.read_journal(a)) == 1
    assert all(row["name"] == "Camera" for row in profiles.saved_profiles())
    path = optimizer_home / "conversations" / "history.sqlite3"
    assert path.stat().st_mode & 0o077 == 0
    assert b"Move those" not in path.read_bytes()


def test_ask_locally_for_yesterday_and_saved_space(call, optimizer_home):
    a, b = "FAKE:A", "FAKE_A"
    today = date.today()
    yesterday = today - timedelta(days=1)
    path = runlog.run_directory(a) / runlog.JOURNAL_NAME
    path.write_text(
        "".join(
            json.dumps(
                dict(
                    time=f"{day} 08:15:00",
                    serial=serial,
                    action="move",
                    detail="private.pdf",
                    undo="private undo",
                    outcome="moved",
                    measured_change_bytes=value,
                )
            )
            + "\n"
            for day, serial, value in (
                (today, a, 55),
                (yesterday, a, 12),
                (yesterday, b, 999),
            )
        )
    )

    def ask(question):
        result = call(a, "ask", data={"question": question})
        assert all(secret not in str(result) for secret in (a, b, "private"))
        return result

    empty = ask("Cosa è successo il 2001-01-01?")
    assert (
        empty["answer"]
        == "2001-01-01 · Nessuna attività registrata per questo telefono."
    )

    result = ask("What changed yesterday?")
    assert result["summary"]["records"] == 1
    assert result["summary"]["measured_change_bytes"] == 12
    assert str(yesterday) in result["answer"]
    assert "Voci 2" in ask(f"Cosa è successo dal {yesterday} al {today}?")["answer"]
    assert "No saved measurement" in ask("How much space is free now?")["answer"]
    for serial, day, value in ((a, yesterday, 10), (a, today, 25), (b, yesterday, 80)):
        measured = (
            datetime.combine(day, datetime.min.time())
            .astimezone(timezone.utc)
            .isoformat()
        )
        storage_history.save(
            Report(
                "Test",
                data=dict(
                    serial=serial,
                    measured_at=measured,
                    free_bytes=value,
                    path="private.pdf",
                ),
            )
        )
    result = ask("Quanto spazio avevo ieri?")
    assert result["free_bytes"] == 10 and result["measured_at"] in result["answer"]
    assert "Ricollega" in result["answer"]
    current = ask("How much space is free now?")
    assert current["free_bytes"] == 25 and "Reconnect" in current["answer"]
    assert call(a, "ask", "--connected", data={"question": "Free 20 GB"})[
        "proposal"
    ] == dict(action="space", target_bytes=20 * 1024**3, exclude_photos=False)
    call(a, "ask", data={"question": "Activity 2024-02-31"}, fail=True)
    call(a, "ask", data={"question": "Activity", "serial": b}, fail=True)
    assert not (optimizer_home / "conversations").exists()


def test_revisit_by_reference_is_bounded_inert_and_scoped(call, optimizer_home):
    phone = "FAKE:A"
    turn = dict(question="Private exchange", answer="Private reply")
    ref = dict(id="a" * 64, modified=42, size=7)
    view = dict(criteria={"extensions": ["PDF"]}, files=[ref])

    for bad in (
        {**view, "confirm": True},
        {**view, "files": [{**ref, "path": "unused"}]},
        {**view, "files": [ref, ref]},
        {**view, "criteria": {"action": "move"}},
        {**view, "criteria": {"name": "/private/path"}},
    ):
        call(phone, "append", "--confirm", data={**turn, "view": bad}, fail=True)
    call(
        phone,
        "append",
        "--confirm",
        data={**turn, "question": "password: abc"},
        fail=True,
    )

    thread = call(phone, "append", "--confirm", data={**turn, "view": view})["id"]
    for number in range(2, 22):
        snapshot = (
            view if number == 2 else dict(criteria={"category": "video"}, files=[ref])
        )
        history = call(
            phone,
            "append",
            "--id",
            thread,
            "--confirm",
            data={**turn, "view": snapshot},
        )
        assert ref["id"] not in str(history)
    reopened = call(phone, "open", "--id", thread)
    assert len(reopened["turns"]) == 21
    assert "summary" not in reopened["turns"][0]
    assert sum("summary" in item for item in reopened["turns"]) == 20

    def ask(question):
        result = call(phone, "ask", "--id", thread, data={"question": question})
        assert "Private" not in str(result)
        return result

    assert "view" not in ask("Return to view 1")
    assert ask("Torna alla vista 2")["view"]["files"] == [ref]
    assert ask("Go back to the PDFs")["number"] == 2
    assert ask("Torna ai PDF di prima")["number"] == 2
    assert ask("previous results")["number"] == 20
    choices = ask("Torna ai video")
    assert choices["status"] == "answered" and choices["answer"].count("#") == 3
    assert ref["id"] not in str(choices) and len(json.dumps(choices)) < 2000
    call("FAKE_A", "ask", "--id", thread, data={"question": "Torna ai PDF"}, fail=True)
    call(phone, "delete", "--id", thread, "--confirm")
    call(phone, "ask", "--id", thread, data={"question": "Torna ai PDF"}, fail=True)
    assert (
        ref["id"].encode()
        not in (optimizer_home / "conversations" / "history.sqlite3").read_bytes()
    )


def test_temporary_lookup_does_not_open_history(call, optimizer_home):
    summary = dict(number=4, category="photo", count=9, extensions=[])
    query = dict(question="Torna alle foto", views=[summary])
    assert call("SAMPLE", "ask", data=query) == {"number": 4, "status": "revisit"}
    call("SAMPLE", "ask", data={**query, "views": [summary] * 21}, fail=True)
    assert not (optimizer_home / "conversations").exists()


@pytest.mark.parametrize(
    "question",
    ['Show PDFs named "activity.pdf"', 'Mostrami i PDF con "attività" nel nome'],
)
def test_filename_does_not_trigger_activity(call, question):
    result = call("FAKE123", "ask", "--connected", data={"question": question})
    assert result == {"status": "unhandled"}


@pytest.mark.parametrize(
    "question, action, criteria",
    [
        (
            "Quanto spazio occupano i video dal 2024-01-01 al 2024-01-02?",
            "total",
            {"category": "video", "date_from": "2024-01-01", "date_to": "2024-01-02"},
        ),
        (
            "How much space do the last 5 videos occupy?",
            "total",
            {"category": "video", "latest": 5},
        ),
        ("How much free space do I have today?", "explain", {}),
    ],
)
def test_current_results_leave_history(
    call, monkeypatch, capsys, question, action, criteria
):
    def unexpected(*args, **kwargs):
        pytest.fail("A file date or rank must not trigger a history lookup")

    monkeypatch.setattr(storage_history, "latest", unexpected)
    result = call("FAKE123", "ask", "--connected", data={"question": question})
    assert result["status"] == "unhandled"
    proposal = propose(monkeypatch, capsys, question)["proposal"]
    assert proposal["action"] == action
    assert criteria.items() <= proposal.get("criteria", {}).items()


@pytest.mark.parametrize(
    "question, message",
    [
        ("Quanto spazio libero avevo ieri?", "Nessuna misura salvata."),
        ("What changed yesterday?", "No activity recorded for this phone."),
    ],
)
def test_connected_history_uses_local_records(
    call, monkeypatch, capsys, question, message
):
    result = call("FAKE123", "ask", "--connected", data={"question": question})
    direct = propose(monkeypatch, capsys, question, provider="codex")
    assert result["status"] == direct["status"] == "answered"
    assert result["answer"] == direct["answer"]
    assert message in result["answer"]
    assert "Ricollega" not in result["answer"] and "Reconnect" not in result["answer"]
    assert "shared" not in direct and "proposal" not in direct
