"""One local run across the five sections, with no approvals or network."""

import json

import pytest

from fakes import inventory_phone
from mobopt import analysis, cli, space_plan
from mobopt.android import cleanup
from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError
from test_reports import performance_phone


def phone_fixture():
    phone = inventory_phone()
    phone.outputs.update(performance_phone().outputs)
    phone.outputs["cat /proc/uptime"] = "2222.4 123"
    phone.outputs[cleanup.EMPTY_FOLDERS_COMMAND] = "\nfolders exit 0"
    phone.files["/sdcard/Download/PrivateFile.apk"] = b"abc"
    return phone


def test_analysis_one_scan_private_aggregate_and_no_changes(monkeypatch, capsys):
    phone = phone_fixture()
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    assert cli.main(["--json", "analyze"]) == 0
    raw = capsys.readouterr().out
    for private in (
        phone.serial,
        "PrivateFile",
        "/sdcard/",
        "Messenger",
        "com.",
        "by_memory",
    ):
        assert private not in raw
    data = json.loads(raw)["data"]
    checks = data["checks"]
    assert tuple(checks) == analysis.CHECKS
    assert checks["storage"]["files"] == 1
    assert checks["apps"]["count"] == 7
    assert checks["performance"]["cpu_percent"] == 10
    assert checks["health"]["temperature_c"]["value"] == 30.5
    plan = space_plan.load(phone.serial, data["space_plan_id"])
    assert plan["cleanup_id"] == checks["cleanup"]["plan_id"]
    assert len(phone.sent("find /sdcard/ -type f")) == 1
    assert len(phone.sent("dumpsys diskstats")) == 1
    assert len(phone.sent("pm list packages -3")) == 1
    assert phone.files == {"/sdcard/Download/PrivateFile.apk": b"abc"}
    assert not any(
        phone.sent(cmd)
        for cmd in ("pm clear", "pm uninstall", "rm ", "settings put", "pm trim")
    )


def test_analysis_denied_checks_still_publish_other_results(monkeypatch):
    phone = phone_fixture()
    phone.outputs["am get-current-user"] = "10"
    phone.outputs["dumpsys battery"] = ""

    def denied(*args):
        raise AdbError("Private path")

    monkeypatch.setattr(analysis, "scan_files", denied)
    events = {}
    report = analysis.run(phone, events.__setitem__)
    assert tuple(events) == analysis.CHECKS
    assert events["storage"] is events["apps"] is None
    assert events["cleanup"]["coverage"] == "unavailable"
    assert events["health"]["temperature_c"]["value"] is None
    assert events["performance"]["cpu_percent"] == 10
    assert "Private path" not in str(report)
    assert not phone.sent("find /sdcard/ -type f")


def test_analysis_lock_and_interrupt_release():
    args = cli.build_parser().parse_args(["analyze"])
    mutation = cli.build_parser().parse_args(
        ["apps", "uninstall", "com.example.chat", "--confirm"]
    )
    with (
        analysis.coordinate(mutation),
        pytest.raises(OptimizerError, match="active operation"),
        analysis.coordinate(args),
    ):
        pytest.fail()
    phone = phone_fixture()

    def stop(check, data):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt), analysis.coordinate(args):
        analysis.run(phone, stop)
    assert not phone.sent("find")
    with analysis.coordinate(mutation):
        pass


def test_analysis_priorities_same_in_cli_and_private_stream(monkeypatch, capsys):
    phone = phone_fixture()
    phone.outputs.update(
        {
            "df -k /data": "data 10000 10000 0 100% /data",
            "dumpsys battery": "  temperature: 461\n",
            cleanup.EMPTY_FOLDERS_COMMAND: "/sdcard/Empty\0\nfolders exit 0",
            "dumpsys diskstats": phone.outputs["dumpsys diskstats"].replace(
                "208377344", "617283940"
            ),
        }
    )
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    assert cli.main(["--json", "analyze"]) == 0
    report = json.loads(capsys.readouterr().out)
    ranked = report["data"]["findings"]
    assert [(item["kind"], item["check"], item["priority"]) for item in ranked] == [
        ("heat", "health", "attention"),
        ("low_space", "storage", "attention"),
        ("cache", "cleanup", "recommended"),
        ("idle_apps", "apps", "review"),
        ("empty_folders", "cleanup", "optional"),
    ]
    assert [item["value"] for item in ranked] == [46.1, 0, 1033076224, 1, 1]
    priorities = report["tables"][0]["rows"]
    assert len(priorities) == 3
    assert "stale" in priorities[-1][1]
    assert "rebuilding" in priorities[-1][2]
    monkeypatch.setattr(analysis.file_scan, "cancel_on_eof", lambda: None)
    events = {}
    monkeypatch.setattr(analysis.file_scan, "event", events.__setitem__)
    assert cli.main(["--json", "analyze", "--stream", "--cancel-on-eof"]) == 0
    assert events["final"]["findings"] == ranked
    assert not phone.removed_folders


def test_analysis_does_not_promote_weak_or_duplicate_evidence():
    from mobopt.findings import LARGE_BYTES, rank

    large = dict(status="installed", app_bytes=LARGE_BYTES, data_bytes=0, idle_days=60)
    reports = {
        "health": {"temperature_c": {"status": "unavailable", "value": None}},
        "performance": {
            "cpu_percent": 99,
            "total_ram_bytes": 1000,
            "available_ram_bytes": 90,
        },
        "apps": {
            "apps": [
                dict(large, idle_days=None),
                dict(large, status="protected"),
                dict(large, idle_days=59),
                dict(large, app_bytes=0, cache_bytes=LARGE_BYTES),
            ]
        },
        "cleanup": {
            "groups": [
                dict(id="app-caches", coverage="estimated", bytes=LARGE_BYTES - 1),
                dict(id="empty-folders", coverage="partial", count=4),
            ]
        },
    }
    assert rank(reports) == []
    reports["health"]["available_ram_bytes"] = {"value": 80}
    reports["performance"].update(
        hot=True, temperature_c=48, low_storage=True, free_bytes=100
    )
    assert [item["kind"] for item in rank(reports)] == [
        "heat",
        "low_space",
        "low_memory",
    ]
    assert all(item["check"] == "performance" for item in rank(reports))
