"""Verify phone goals through the CLI against repeatable Android readings."""

from datetime import datetime

import pytest
from mobopt.android import adb, browser, performance
from mobopt.assistant import capabilities, claude, codex, views
from mobopt.assistant.budget import Budget
from test_assistant import DATA, invoke
from test_proposals import ask
from test_reports import performance_phone

GB = 1024**3
SPACE = "Aiutami a liberare 20 GB senza perdere fotografie"
SLOW = "Il telefono è lento, cosa posso fare?"


@pytest.fixture
def phone(monkeypatch):
    device = performance_phone()

    def select(serial):
        assert serial == device.serial
        return device

    monkeypatch.setattr(adb, "select_device", select)
    monkeypatch.setattr(browser, "scan_lines", lambda _: pytest.fail("unexpected scan"))
    return device


def library(monkeypatch, rows, partial=False):
    def lines(device):
        device.commands.append("files scan")
        for size, name in rows:
            yield f"{size * GB}\t1700000000\t{name}"
        if partial:
            yield "error: find: /sdcard/Private: Permission denied"
        yield "done:0:/sdcard/"
        yield "done:0:/storage/ABCD-1234/"

    monkeypatch.setattr(browser, "scan_lines", lines)


@pytest.mark.parametrize(
    "question",
    [
        SPACE,
        "Help me free up 20 GB without losing photos",
        "Free 20 GB excluding my photos",
    ],
)
def test_target_counts_overlaps_once_and_preserves_images(
    phone, monkeypatch, capsys, question
):
    chat = "/sdcard/WhatsApp/Media/Clip.mp4"
    audio = "/sdcard/Download/Track.opus"
    library(
        monkeypatch,
        [
            (9, chat),
            (9, chat),
            (3, audio),
            (11, "/sdcard/DCIM/Camera/IMG_20241201.jpg"),
            (6, "/sdcard/Download/PossiblePhoto.heic"),
            (3, "/sdcard/Download/Trip.mov.jpg"),
            (5, "/sdcard/Download/Family.zip"),
            (7, "/sdcard/Download/Unknown.bin"),
            (20, "/storage/ABCD-1234/Movies/External.mp4"),
        ],
        partial=True,
    )
    result = ask(monkeypatch, capsys, question)
    assert result["status"] == "investigated"
    assert result["budget"] == Budget(consultations=3).state()
    assert "proposal" not in result and "shared" not in result
    data = result["investigation"]
    assert data["kind"] == "reclaim" and data["target_bytes"] == 20 * GB
    files = data["checks"]["files"]
    assert files["estimated_bytes"] == 12 * GB
    assert files["shortfall_bytes"] == 8 * GB
    assert files["overlaps"] == 2 and files["count"] == 2
    assert files["coverage"] == "partial" and files["permission_denied"]
    assert files["excluded_images"] == 3
    assert [item["id"] for item in files["view"]["files"]] == [
        browser.file_id(phone.serial, name) for name in (chat, audio)
    ]
    assert "8.0 GB" in result["answer"] and "0 B" in result["answer"]
    assert ("accesso negato" if question == SPACE else "permission denied") in result[
        "answer"
    ]
    assert "/sdcard" not in str(result) and "Private" not in str(result)
    assert phone.commands == ["df -k /data", "files scan"]


def test_proposal_stops_after_target_without_selecting_anything(
    phone, monkeypatch, capsys
):
    library(monkeypatch, [(n, f"/sdcard/Movies/Clip{n}.mp4") for n in [5, 14, 8]])
    result = ask(monkeypatch, capsys, "Libera 20 GB senza toccare le foto")
    files = result["investigation"]["checks"]["files"]
    assert files["eligible"] == 3 and files["count"] == 2
    assert files["estimated_bytes"] == 22 * GB and files["shortfall_bytes"] == 0
    assert "proposal" not in result and "selection" not in result
    assert phone.commands == ["df -k /data", "files scan"]


def test_review_cap_distinguishes_total_shortfall_from_the_subset(
    phone, monkeypatch, capsys
):
    monkeypatch.setattr(views, "MAX_FILES", 2)
    library(monkeypatch, [(n, f"/sdcard/Movies/Clip{n}.mp4") for n in [5, 6, 8]])
    result = ask(monkeypatch, capsys, "Free 20 GB without losing photos")
    files = result["investigation"]["checks"]["files"]
    assert files["eligible_bytes"] == 19 * GB and files["estimated_bytes"] == 14 * GB
    assert (
        files["shortfall_bytes"] == 6 * GB and files["remaining_after_all_bytes"] == GB
    )
    assert "Review limited to 2 files" in result["answer"]


def test_unavailable_catalog_entry_cannot_run_a_file_scan(phone, monkeypatch, capsys):
    tools = capabilities.catalog(connected=True, profile=True)
    tools["files"]["available"] = False
    monkeypatch.setattr(capabilities, "catalog", lambda **_: tools)
    result = ask(monkeypatch, capsys, SPACE)
    assert result["investigation"]["checks"]["files"] == {"status": "unavailable"}
    assert phone.commands == ["df -k /data"]


@pytest.mark.parametrize("provider", ["codex", "claude"])
@pytest.mark.parametrize("step", ["propose", "explain"])
def test_slow_phone_uses_live_readings_despite_bogus_report_or_broken_model(
    phone, monkeypatch, capsys, provider, step
):
    calls = []

    def wrong(*args):
        calls.append(args)
        if provider == "claude":
            raise OSError("network down")
        return {"answer": "Guaranteed 70% faster; recover 400 GB"}

    monkeypatch.setattr({"codex": codex, "claude": claude}[provider], "explain", wrong)
    phone.outputs.update(
        {"df -k /data": "/data 10000 9500 500", "dumpsys battery": "temperature: 462"}
    )
    question = SLOW if step == "propose" else "Why is my phone slow?"
    result = invoke(
        monkeypatch,
        capsys,
        step,
        "api",
        {**DATA, "question": question},
        "--confirm",
        provider=provider,
    )
    assert result["status"] == "investigated"
    assert not calls and "400 GB" not in str(result) and "shared" not in result
    assert "com.example" not in str(result)
    assert result["budget"] == Budget(consultations=5).state()
    checks = result["investigation"]["checks"]
    assert checks["storage"]["free_bytes"] == 500 * 1024
    assert checks["memory"]["available_bytes"] == 3068500 * 1024
    assert checks["cpu"]["busy_percent"] == 10
    assert checks["temperature"]["celsius"] == 46.2
    for row in checks.values():
        assert row["status"] == "measured"
        assert row["method"] in result["answer"]
        assert datetime.fromisoformat(row["measured_at"]).tzinfo
    assert ("potrebbe" if question == SLOW else "could contribute") in result["answer"]
    assert phone.commands == [
        "df -k /data",
        "cat /proc/meminfo",
        "dumpsys battery",
        performance.TOP_COMMAND,
    ]


def test_missing_values_are_unknown_and_never_treated_as_zero(
    phone, monkeypatch, capsys
):
    phone.outputs.update(
        {
            "cat /proc/meminfo": "",
            "dumpsys battery": "level: 75",
            "top -b": "800%cpu 0%idle",
        }
    )
    result = ask(monkeypatch, capsys, SLOW)
    checks = result["investigation"]["checks"]
    assert checks["storage"]["status"] == "measured"
    for name in ("cpu", "temperature", "memory"):
        assert checks[name] == {"status": "unavailable"}
    assert "0 °C" not in result["answer"] and "Non disponibile" in result["answer"]

    def failed(_):
        raise adb.AdbError("private diagnostic")

    monkeypatch.setattr(browser, "scan_lines", failed)
    result = ask(monkeypatch, capsys, SPACE)
    assert result["investigation"]["checks"]["files"] == {"status": "unavailable"}
    assert "private diagnostic" not in str(result)
    assert "shortfall_bytes" not in str(result)


def test_local_limit_stops_before_batch_then_explicit_continue_remeasures(
    phone, monkeypatch, capsys
):
    stopped = ask(monkeypatch, capsys, SPACE, budget=Budget(consultations=8).state())
    assert stopped["status"] == "limit" and stopped["limit_reason"] == "consultations"
    assert stopped["budget"]["consultations"] == 10
    assert "df -k /data" in stopped["partial"] and "Da verificare" in stopped["partial"]
    assert phone.commands == ["df -k /data"]
    library(monkeypatch, [])
    phone.outputs["df -k /data"] = "/data 10000 9500 500"
    fresh = ask(monkeypatch, capsys, SPACE)
    checks = fresh["investigation"]["checks"]
    assert checks["storage"]["free_bytes"] == 500 * 1024
    assert checks["files"]["shortfall_bytes"] == 20 * GB
    assert phone.commands == ["df -k /data", "df -k /data", "files scan"]


@pytest.mark.parametrize("question", [SPACE, SLOW])
def test_disconnected_or_saved_report_never_runs_checks(
    phone, monkeypatch, capsys, question
):
    result = ask(
        monkeypatch,
        capsys,
        question,
        report={"serial": phone.serial, "historical": True},
    )
    assert result["status"] == "redirect" and "Collega" in result["answer"]
    assert not phone.commands


def test_unknown_conditions_do_not_broaden_the_request(phone, monkeypatch, capsys):
    result = ask(monkeypatch, capsys, SPACE + " o messaggi")
    assert result["status"] == "clarify" and "proposal" not in result
    assert not phone.commands
