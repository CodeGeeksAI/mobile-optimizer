"""One reviewed package on one simulated phone, including failed attempts."""

import json

import pytest

from fakes import app_outputs, inventory_phone
from mobopt import activity, cli, runlog
from mobopt.android import apps
from mobopt.errors import OptimizerError

PACKAGE = "com.example.chat"
FACTORY = "com.samsung.android.app.tips"
COMMAND = f"pm uninstall --user 0 --versionCode 41 {PACKAGE}"


def preview(phone, package=PACKAGE):
    result = apps.uninstall(phone, package, False)
    assert result.data["outcome"] == "preview"
    assert result.data["user"] == 0
    assert result.data["package"] == package
    assert not phone.sent("pm uninstall")
    assert runlog.read_journal() == []
    return result.data["review"]


def test_cli_one_review_one_verified_result(monkeypatch, capsys):
    phone = inventory_phone()
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    args = ["--json", "apps", "uninstall", PACKAGE]
    assert cli.main([*args, "--confirm"]) == 2
    assert cli.main(args) == 0
    assert not phone.sent("pm uninstall")
    data = json.loads(capsys.readouterr().out)["data"]
    assert data["name"] == "Messenger"
    assert data["version_code"] == "41"
    assert data["preinstalled"] is False
    approval = [*args, "--review", data["review"], "--confirm"]
    assert cli.main(approval) == 0
    assert json.loads(capsys.readouterr().out)["data"]["outcome"] == "removed"
    assert cli.main(approval) == 2
    assert cli.main([*args, "--confirm"]) == 2
    assert phone.sent("pm uninstall") == [COMMAND]
    [entry] = runlog.read_journal(phone.serial)
    assert not entry["recovery"] and entry["undo"] is None
    assert entry["app"]["user"] == 0 and entry["app"]["package"] == PACKAGE


@pytest.mark.parametrize(
    ("command", "response"),
    [
        ("am get-current-user", "10"),
        ("settings get secure", f"{PACKAGE}/.Keyboard"),
        ("cmd package resolve-activity", f"{PACKAGE}/.Launcher"),
        ("cmd package resolve-activity", "No activity found"),
        ("pm list packages -3 -i --user 0", "package:com.example.other installer=null"),
        (f"pm path --user 0 {PACKAGE}", "package:/data/app/changed/base.apk"),
        (f"dumpsys package {PACKAGE}", None),
    ],
)
def test_app_changes_are_rechecked_before_writing(command, response):
    phone = inventory_phone()
    token = preview(phone)
    phone.outputs[command] = response or phone.outputs[command].replace(
        "versionCode=41", "versionCode=42"
    )
    with pytest.raises(OptimizerError):
        apps.uninstall(phone, PACKAGE, True, review=token)
    assert not phone.sent("pm uninstall") and runlog.read_journal() == []


def test_review_does_not_follow_another_phone_or_package():
    phone = inventory_phone()
    token = preview(phone)
    phone.serial = "FAKE456"
    with pytest.raises(OptimizerError, match="review"):
        apps.uninstall(phone, PACKAGE, True, review=token)
    token = preview(phone)
    phone.outputs.update(app_outputs("com.example.news"))
    with pytest.raises(OptimizerError, match="review"):
        apps.uninstall(phone, "com.example.news", True, review=token)
    assert not phone.sent("pm uninstall")


@pytest.mark.parametrize("available", [True, False])
def test_factory_removal_recovery_is_access_only(available):
    phone = inventory_phone()
    phone.outputs.update(app_outputs(FACTORY, "null"))
    phone.outputs["pm uninstall"] = "Success"
    if not available:
        phone.outputs["pm list packages -s -u --user 0"] = "package:android"
    result = apps.uninstall(phone, FACTORY, False)
    assert result.data["name"] == "Samsung Tips"
    assert result.data["status"] == "untested"
    assert "untested" in " ".join(result.notes)
    assert not phone.sent("pm uninstall")
    apps.uninstall(phone, FACTORY, True, review=result.data["review"])
    [entry] = runlog.read_journal()
    assert entry["action"] == "uninstall-profile"
    assert entry["app"]["preinstalled"] is True
    assert bool(entry["undo"]) is available
    [row] = activity.report(phone.serial).data["entries"]
    assert row["detail"] == FACTORY
    assert row["recovery"] is available
    assert row["status"] == "complete"


def test_vendor_evidence_cannot_override_new_protection():
    phone = inventory_phone()
    phone.outputs.update(app_outputs(FACTORY))
    token = preview(phone, FACTORY)
    phone.outputs["settings get secure"] = f"{FACTORY}/.Input"
    with pytest.raises(OptimizerError, match="keyboard"):
        apps.uninstall(phone, FACTORY, True, review=token)
    assert not phone.sent("pm uninstall")


@pytest.mark.parametrize(
    ("reply", "packages", "outcome", "status"),
    [
        ("Failure [BLOCKED]", "", "refused", "failed"),
        ("Success", "", "uncertain", "unknown"),
        ("Success", f"package:android\npackage:{PACKAGE}", "uncertain", "unknown"),
    ],
)
def test_record_refusal_or_inconclusive_verification(reply, packages, outcome, status):
    phone = inventory_phone()
    token = preview(phone)
    phone.outputs[COMMAND] = reply
    phone.outputs["pm list packages --user 0"] = packages
    assert apps.uninstall(phone, PACKAGE, True, review=token).data["outcome"] == outcome
    [row] = activity.report(phone.serial).data["entries"]
    assert row["status"] == status and row["outcome"] == outcome
    assert not row["recovery"]
    assert PACKAGE not in str(activity.report(phone.serial, summary_only=True))
