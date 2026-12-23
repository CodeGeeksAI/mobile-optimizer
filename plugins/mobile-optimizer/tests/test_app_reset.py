"""Resets work only on the reviewed app and never promise space or recovery."""

import json

import pytest

from fakes import inventory_phone
from mobopt import activity, cli, runlog
from mobopt.android import apps
from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError

PACKAGE = "com.example.chat"
COMMAND = f"pm clear --user 0 {PACKAGE}"


def test_reset_cli_uses_one_review_and_records_android_response(monkeypatch, capsys):
    phone = inventory_phone()
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    args = ["--json", "apps", "clear-data", PACKAGE]
    assert cli.main([*args, "--confirm"]) == 2
    assert cli.main(args) == 0
    report = json.loads(capsys.readouterr().out)
    data = report["data"]
    assert data["user"] == 0 and data["serial"] == phone.serial
    assert data["package"] == PACKAGE and data["name"] == "Messenger"
    assert data["data_bytes"] == 17715200 and data["cache_bytes"] == 45056
    warning = " ".join(report["notes"])
    assert "stays installed" in warning and "cannot be undone" in warning
    assert "local accounts, settings, offline content" in warning
    assert not phone.sent("pm clear") and runlog.read_journal() == []
    approval = [*args, "--review", data["review"], "--confirm"]
    assert cli.main(approval) == 0
    assert json.loads(capsys.readouterr().out)["data"]["outcome"] == "cleared"
    assert cli.main(approval) == 2
    assert cli.main([*args, "--confirm"]) == 2
    assert phone.sent("pm clear") == [COMMAND]
    assert not phone.sent("pm uninstall") and not phone.sent("pm trim-caches")
    [entry] = activity.report(phone.serial).data["entries"]
    assert entry["action"] == "clear-data" and entry["detail"] == PACKAGE
    assert entry["status"] == "complete" and entry["recovery"] is False
    assert entry["measured_change_bytes"] is None
    assert PACKAGE not in str(activity.report(phone.serial, summary_only=True))


@pytest.mark.parametrize(
    ("command", "reply"),
    [
        ("am get-current-user", "10"),
        ("settings get secure", f"{PACKAGE}/.Input"),
        ("cmd package resolve-activity", f"{PACKAGE}/.Home"),
        ("pm list packages -3 -i --user 0", ""),
        (f"pm path --user 0 {PACKAGE}", "package:/data/app/changed/base.apk"),
        ("dumpsys diskstats", ""),
    ],
)
def test_reset_rechecks_target_protection_and_estimates(command, reply):
    phone = inventory_phone()
    token = apps.clear_data(phone, PACKAGE, False).data["review"]
    phone.outputs[command] = reply
    with pytest.raises(OptimizerError):
        apps.clear_data(phone, PACKAGE, True, review=token)
    assert not phone.sent("pm clear") and runlog.read_journal() == []


def test_reset_cannot_use_another_phone_or_uninstall_review():
    phone = inventory_phone()
    token = apps.uninstall(phone, PACKAGE, False).data["review"]
    with pytest.raises(OptimizerError, match="review"):
        apps.clear_data(phone, PACKAGE, True, review=token)
    token = apps.clear_data(phone, PACKAGE, False).data["review"]
    phone.serial = "FAKE456"
    with pytest.raises(OptimizerError, match="review"):
        apps.clear_data(phone, PACKAGE, True, review=token)
    assert not phone.sent("pm clear")


@pytest.mark.parametrize(
    ("response", "outcome", "status"),
    [
        ("Failed", "refused", "failed"),
        ("", "uncertain", "unknown"),
        (None, "uncertain", "unknown"),
    ],
)
def test_reset_unknown_sizes_and_unsuccessful_results(response, outcome, status):
    phone = inventory_phone()
    phone.outputs["dumpsys diskstats"] = "No data"
    report = apps.clear_data(phone, PACKAGE, False)
    assert report.data["data_bytes"] is None and report.data["cache_bytes"] is None
    shell = phone.shell

    def reply(command, **kwargs):
        if command == COMMAND:
            if response is None:
                raise AdbError("Disconnected")
            return response
        return shell(command, **kwargs)

    phone.shell = reply
    result = apps.clear_data(phone, PACKAGE, True, review=report.data["review"])
    assert result.data["outcome"] == outcome
    [entry] = activity.report(phone.serial).data["entries"]
    assert entry["status"] == status and entry["outcome"] == outcome
    assert entry["recovery"] is False
