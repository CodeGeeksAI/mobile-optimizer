"""One local, read-only sample for manual and slowness checks."""

import json
from datetime import datetime

import pytest

from fakes import fixture
from mobopt import cli
from mobopt.android import adb, performance
from mobopt.assistant import investigation
from mobopt.errors import OptimizerError
from test_reports import performance_phone


def test_performance_metrics_agree_with_local_questions_without_sharing_processes():
    phone = performance_phone()
    data = performance.report(phone).data
    assert datetime.fromisoformat(data["measured_at"]).tzinfo
    assert phone.commands.count(performance.TOP_COMMAND) == 1
    assert data["serial"] == phone.serial and data["top"] == 5
    assert len(data["by_memory"]) == 5 and data["by_memory"][0]["name"] == "system"
    assert data["by_cpu"][0]["core_percent"] == 73.9
    assert data["sample_seconds"] == 2 and data["cores"] == 8
    assert data["load"] == [1.2, 0.9, 0.7]
    assert data["swap_free_bytes"] == 867136 * 1024
    phone.commands.clear()
    assert data["available_ram_bytes"] == investigation.memory(phone)["available_bytes"]
    assert data["free_bytes"] == investigation.storage(phone)["free_bytes"]
    assert data["cpu_percent"] == investigation.cpu(phone)["busy_percent"] == 10
    assert data["temperature_c"] == investigation.temperature(phone)["celsius"] == 30.5
    assert not phone.sent("dumpsys meminfo")


@pytest.mark.parametrize(
    "bad_top",
    [
        fixture("top.txt").split("\n\n")[0],
        fixture("top.txt").replace("720%idle", "820%idle"),
        fixture("top.txt").replace("720%idle", "-80%idle"),
        fixture("top.txt").replace("800%cpu", "400%cpu", 1),
    ],
)
def test_performance_missing_sources_stay_unavailable(bad_top, monkeypatch):
    phone = performance_phone(
        **{
            "top -b": bad_top,
            "dumpsys battery": "level: 75",
            "cat /proc/loadavg": "nan 0.8 1.0",
            "settings get global": "bad\n",
        }
    )
    shell = phone.shell

    def denied(command, **kwargs):
        if command == "dumpsys meminfo":
            raise adb.AdbError("private message")
        return shell(command, **kwargs)

    monkeypatch.setattr(phone, "shell", denied)
    report = performance.report(phone)
    data = report.data
    assert data["available_ram_bytes"] > 0
    assert all(
        data[key] is None
        for key in ("cpu_percent", "temperature_c", "load", "by_memory", "by_cpu")
    )
    assert set(data["animations"].values()) == {None}
    assert "private message" not in str(report)
    with pytest.raises(OptimizerError):
        investigation.cpu(phone)
    with pytest.raises(ValueError):
        investigation.temperature(phone)


def test_performance_missing_second_process_list_preserves_totals():
    phone = performance_phone(
        **{
            "top -b": fixture("top.txt").rsplit("PID USER", 1)[0],
            "dumpsys battery": "temperature: 460",
            "df -k /data": "/data 10000 9500 500",
        }
    )
    data = performance.report(phone, 20).data
    assert data["hot"] and data["low_storage"]
    assert data["by_cpu"] is None and data["cpu_percent"] == 10
    assert phone.sent("top -b -n 2 -d 2 -m 21")
    with pytest.raises(OptimizerError):
        performance.report(phone, 0)


def test_performance_plugin_redacts_process_names_in_all_output(monkeypatch, capsys):
    phone = performance_phone()
    monkeypatch.setattr(cli, "select_device", lambda _: phone)
    assert (
        cli.main(
            ["--json", "performance", "report", "--redact-processes", "--top", "2"]
        )
        == 0
    )
    text = capsys.readouterr().out
    assert all(token not in text for token in ("com.", "u0_", phone.serial, "system"))
    data = json.loads(text)["data"]
    assert len(data["by_memory"]) == len(data["by_cpu"]) == 2
    assert data["by_cpu"][0]["name"] == "#1"
