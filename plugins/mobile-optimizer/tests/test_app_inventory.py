"""One fictional inventory shared with the bridge and desktop tests."""

import json

import pytest

from fakes import inventory_phone
from mobopt import cli
from mobopt.android import apps
from mobopt.errors import OptimizerError
from mobopt.render import to_markdown


def test_all_apps_and_exact_unused_cutoff(monkeypatch, capsys):
    phone = inventory_phone()
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    assert cli.main(["--json", "apps", "list"]) == 0
    data = json.loads(capsys.readouterr().out)["data"]
    assert data["serial"] == phone.serial
    by_id = {r["package"]: r for r in data["apps"]}
    assert len(by_id) == 7
    chat, news = by_id["com.example.chat"], by_id["com.example.news"]
    assert chat["name"] == news["name"] == "Messenger"
    assert chat["idle_days"] == 60 and news["idle_days"] is None
    assert news["cache_bytes"] == 0
    old = by_id["com.example.old"]
    assert old["name"] is None and old["idle_days"] == 59 and old["cache_bytes"] is None
    assert by_id["com.android.systemui"]["protection"] == "essential"
    assert by_id["com.samsung.android.app.tips"]["status"] == "untested"
    assert by_id["de.axelspringer.yana.zeropage"]["status"] == "tested"
    assert by_id["com.sec.android.easyMover"]["status"] == "unclassified"
    assert phone.sent("settings get secure") == [
        "settings get secure default_input_method"
    ]
    assert phone.sent("cmd package") == [apps.HOME_ACTIVITY_COMMAND]
    assert cli.main(["--json", "apps", "list", "--unused-days", "60"]) == 0
    filtered = json.loads(capsys.readouterr().out)
    assert [row[0] for row in filtered["tables"][0]["rows"]] == ["com.example.chat"]
    assert [row[0] for row in filtered["tables"][2]["rows"]] == [
        "de.axelspringer.yana.zeropage",
        "com.sec.android.easyMover",
    ]
    assert not phone.sent("pm uninstall") and not phone.sent("pm clear")


def test_host_summary_has_no_identifiers_or_usage_records(monkeypatch, capsys):
    phone = inventory_phone()
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    assert cli.main(["--json", "apps", "list", "--unused-days", "60", "--summary"]) == 0
    raw = capsys.readouterr().out
    assert json.loads(raw)["data"] == {
        "matching": 1,
        "unknown_usage": 1,
        "measured": 1,
        "estimated_bytes": 208377344 + 17715200 + 45056,
        "preinstalled": 4,
        "protected": 1,
    }
    text = raw + to_markdown(apps.list_apps(phone, 60, summary=True))
    for private in (phone.serial, "Messenger", "com.", "2026-", "upday", "last_used"):
        assert private not in text


def test_vendor_evidence_yields_to_live_protection_and_invalid_readings():
    phone = inventory_phone()
    phone.outputs["settings get secure"] = "de.axelspringer.yana.zeropage/.Input"
    phone.outputs["cmd package resolve-activity"] = "com.samsung.android.app.tips/.Home"
    phone.outputs["dumpsys diskstats"] = "unavailable"
    phone.outputs["dumpsys usagestats"] = (
        'package=com.example.chat time=1 lastTimeUsed="bad"'
    )
    report = apps.list_apps(phone, 0)
    by_id = {r["package"]: r for r in report.data["apps"]}
    for package, reason in [
        ("de.axelspringer.yana.zeropage", "keyboard"),
        ("com.samsung.android.app.tips", "home"),
    ]:
        row = by_id[package]
        assert row["status"] == "protected" and row["protection"] == reason
        assert row["note"] is None
    assert all(
        r["idle_days"] is None and r["total_bytes"] is None for r in by_id.values()
    )
    assert apps.list_apps(phone, 60).tables[0].rows == []
    phone.outputs["am get-current-user"] = "10"
    with pytest.raises(OptimizerError, match="primary"):
        apps.list_apps(phone)


def test_invalid_component_preserves_other_estimates_and_excludes_partial_totals():
    phone = inventory_phone()
    phone.outputs["dumpsys diskstats"] = (
        'Package Names: ["com.example.chat","com.sec.android.easyMover"]\n'
        "App Sizes: [40,20]\nApp Data Sizes: [0,5]\nCache Sizes: [-1,null]\n"
    )
    report = apps.list_apps(phone)
    by_id = {r["package"]: r for r in report.data["apps"]}
    chat = by_id["com.example.chat"]
    assert chat["app_bytes"] == 40 and chat["data_bytes"] == 0
    assert chat["cache_bytes"] is None and chat["total_bytes"] is None
    assert report.tables[2].rows == []
    assert apps.list_apps(phone, 60, summary=True).data["estimated_bytes"] is None
