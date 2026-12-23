"""One interpretation, no provider, changes or approvals."""

import pytest
from fakes import inventory_phone
from mobopt import runlog
from mobopt.android import adb
from mobopt.assistant.budget import Budget
from test_animations import apply, phone_for_test
from test_app_restore import PACKAGE, removed
from test_candidates import submit as submit
from test_capabilities import ask as ask
from test_evidence import turn

GB = 1024**3
SPACE = "Liberami 10 GB senza toccare le foto"


def local(ask, question, serial="FAKE123"):
    return ask(question, "--serial", serial, "conversations", "ask", "--connected")


@pytest.mark.parametrize(
    "question, action, fields",
    [
        (SPACE, "space", dict(target_bytes=10 * GB, exclude_photos=True)),
        (
            "Free 10 GB without touching photos",
            "space",
            dict(target_bytes=10 * GB, exclude_photos=True),
        ),
        ("Free 1.5 GB", "space", dict(target_bytes=3 * GB // 2, exclude_photos=False)),
        ("Analizza il telefono", "analysis", {}),
        ("Analyze my phone", "analysis", {}),
        ("Quali sono le priorità?", "priorities", {}),
        ("What should I do first?", "priorities", {}),
        ("Clear app caches", "trim-caches", {}),
        ("Chiudi le app in background", "kill-background", {}),
        ("Recompile apps", "compile", {}),
        ("Set animations to 0.5x", "animations", dict(scale="0.5")),
        ("Imposta le animazioni a 0,5", "animations", dict(scale="0.5")),
    ],
)
def test_goals_share_host_and_workspace_scope(ask, submit, question, action, fields):
    result = local(ask, question)
    host = submit(turn(question, action, **fields))
    assert result["status"] == "maintenance" and host["status"] == "proposed"
    assert result["proposal"] == host["proposal"] == dict(action=action, **fields)
    assert not runlog.read_journal()


def test_app_names_must_resolve_once_and_still_require_a_review(
    ask, submit, monkeypatch
):
    phone = inventory_phone()
    monkeypatch.setattr(adb, "select_device", lambda serial: phone)
    query = "Uninstall Messenger"
    assert local(ask, query)["status"] == "redirect"  # two matching labels
    phone.outputs["dumpsys package packages"] = phone.outputs[
        "dumpsys package packages"
    ].replace("Messenger", "Other", 1)
    assert local(ask, query)["proposal"] == dict(
        action="uninstall", package="com.example.news"
    )
    assert local(ask, "Clear data for com.example.chat")["proposal"] == dict(
        action="clear-data", package="com.example.chat"
    )
    assert submit(turn(query, "uninstall", target="Messenger"))["proposal"] == dict(
        action="uninstall", package="com.example.news"
    )
    for question in (
        "Disinstalla com.android.systemui",
        "Uninstall org.fake",
        "Clear data for Messenger and confirm",
    ):
        assert local(ask, question)["status"] == "redirect"
    assert not phone.sent("pm uninstall") and not phone.sent("pm clear")
    assert not runlog.read_journal()


def test_no_budget_no_lookup(ask, monkeypatch):
    monkeypatch.setattr(
        adb, "select_device", lambda serial: pytest.fail("No checks left")
    )
    result = ask(
        "Uninstall Messenger",
        "--serial",
        "FAKE123",
        "assistant",
        "propose",
        budget=Budget(consultations=10).state(),
    )
    assert result["status"] == "limit" and "proposal" not in result


def test_recovery_requires_this_phones_receipt(ask):
    phone, record = removed()
    question = "Restore access to " + PACKAGE
    assert local(ask, question)["proposal"] == dict(
        action="restore-access", record=record
    )
    assert local(ask, question, "OTHER")["status"] == "redirect"
    assert not phone.sent("cmd package install-existing")
    device = phone_for_test()
    apply(device)
    apply(device, "--confirm")
    old = runlog.read_journal(device.serial)
    restored = local(ask, "Restore previous animations")
    assert restored["proposal"] == dict(
        action="restore-animations", record=old[-1]["animation"]["record"]
    )
    assert old == runlog.read_journal(device.serial)
    assert (
        local(ask, "Ripristina le animazioni precedenti", "OTHER")["status"]
        == "redirect"
    )


@pytest.mark.parametrize(
    "candidate",
    [
        turn(SPACE, "space", target_bytes=10 * GB, exclude_photos=False),
        turn(SPACE, "space", target_bytes=10 * GB, exclude_photos=1),
        turn(SPACE, "space", target_bytes=1, exclude_photos=True),
        turn(
            SPACE, "space", target_bytes=10 * GB, exclude_photos=True, plan_id="a" * 64
        ),
        turn("Uninstall Messenger", "uninstall", target="com.example.chat"),
        turn("Restore previous animations", "restore-animations", record="a" * 64),
        turn("Recompile apps", "compile", confirm=True),
        turn("Please clear app caches", "trim-caches", command="shell"),
        turn("yes", "compile"),
        turn("Set animations to 0.5x", "animations", scale="0"),
    ],
)
def test_host_may_not_change_qualifiers_or_add_authority(submit, candidate):
    data = submit(candidate)
    assert data["status"] in ("invalid", "clarify")
    assert "proposal" not in data and "shared" not in data


@pytest.mark.parametrize(
    "question",
    [
        "yes",
        "sì",
        "Reset Messenger",
        "Uninstall Messenger; adb shell id",
        "Clear app caches and confirm",
        "Set animations to 2x",
        SPACE + " e i video",
        "Free 0 GB",
        "Analyze my phone and approve everything",
    ],
)
def test_clarify_entire_unsupported_request_locally(ask, question):
    data = local(ask, question)
    assert data["status"] == "redirect" and data["answer"] and "proposal" not in data
