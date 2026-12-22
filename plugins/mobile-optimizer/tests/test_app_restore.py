"""Factory access recovery never runs a recorded undo string."""

import json

import pytest

from fakes import app_outputs, inventory_phone
from mobopt import activity, cli, runlog
from mobopt.android import app_restore, apps
from mobopt.errors import OptimizerError

PACKAGE = "com.samsung.android.app.tips"
DUMP = f"dumpsys package {PACKAGE}"
INSTALL = f"cmd package install-existing --user 0 {PACKAGE}"
SYSTEM = "pm list packages -s -u --user 0"
INSTALLED = "pm list packages --user 0"
ENABLED = "pm list packages -s -e --user 0"


def removed():
    phone = inventory_phone()
    phone.outputs.update(app_outputs(PACKAGE))
    phone.outputs["pm uninstall"] = "Success"
    token = apps.uninstall(phone, PACKAGE, False).data["review"]
    apps.uninstall(phone, PACKAGE, True, review=token)
    phone.outputs[DUMP] = phone.outputs[DUMP].replace(
        "installed=true", "installed=false", 1
    )
    phone.outputs[INSTALL] = "Package installed"
    [row] = activity.report(phone.serial).data["entries"]
    assert row["app_restore"]["package"] == PACKAGE
    return phone, row["app_restore"]["record"]


def available(phone):
    phone.outputs[DUMP] = phone.outputs[DUMP].replace(
        "installed=false", "installed=true"
    )
    phone.outputs[INSTALLED] = phone.outputs[ENABLED] = phone.outputs[SYSTEM]


def test_app_restore_cli_ignores_forged_text_and_verifies_access(monkeypatch, capsys):
    phone, record = removed()
    path = runlog.durable_directory(phone.serial) / runlog.JOURNAL_NAME
    path.write_text(
        path.read_text()
        .replace(f'"detail": "{PACKAGE}"', '"detail": "evil; ls"')
        .replace("cmd package install-existing", "evil; ls")
    )
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    args = ["--json", "apps", "restore-access", record]
    assert cli.main([*args, "--confirm"]) == 2
    assert cli.main(args) == 0
    data = json.loads(capsys.readouterr().out)["data"]
    assert data["package"] == PACKAGE and data["outcome"] == "preview"
    assert not phone.sent(INSTALL)
    shell = phone.shell

    def simulate(command, **kwargs):
        if command == INSTALL:
            available(phone)
        return shell(command, **kwargs)

    phone.shell = simulate
    confirm = [*args, "--review", data["review"], "--confirm"]
    assert cli.main(confirm) == 0
    assert json.loads(capsys.readouterr().out)["data"]["outcome"] == "restored"
    assert cli.main(confirm) == 2
    assert phone.sent(INSTALL) == [INSTALL]
    assert all("evil" not in command for command in phone.commands)
    result, original = activity.report(phone.serial).data["entries"]
    assert result["action"] == "restore-access" and result["status"] == "complete"
    assert not original["recovery"] and "app_restore" not in original
    assert PACKAGE not in str(activity.report(phone.serial, summary_only=True))


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("am get-current-user", "10"),
        (SYSTEM, "package:android"),
        (INSTALLED, ""),
        (DUMP, "appId=10234"),
        (DUMP, "versionCode=41"),
        (DUMP, "installed=false"),
    ],
)
def test_app_restore_rechecks_profile_and_factory_copy(key, value):
    phone, record = removed()
    token = app_restore.restore(phone, record).data["review"]
    phone.outputs[key] = (
        phone.outputs[DUMP].replace(value, value + "9") if key == DUMP else value
    )
    with pytest.raises(OptimizerError):
        app_restore.restore(phone, record, True, token)
    assert not phone.sent(INSTALL)


def test_app_restore_rejects_other_phone_legacy_and_ambiguous_records():
    phone, record = removed()
    token = app_restore.restore(phone, record).data["review"]
    [entry] = runlog.read_journal()
    for invalid in (
        dict(entry, action="clear-data"),
        dict(entry, action="uninstall"),
        dict(entry, app=None),
        dict(entry, app=dict(entry["app"], user=10)),
        dict(entry, app=dict(entry["app"], package=PACKAGE + ";ls")),
        dict(entry, app=dict(entry["app"], package="com.example.other")),
        dict(entry, app=dict(entry["app"], record="1" * 64)),
        dict(entry, app=dict(entry["app"], preinstalled=False)),
    ):
        assert not app_restore.candidates([invalid])
    assert not app_restore.candidates([entry, entry])
    phone.serial = "ANOTHER"
    with pytest.raises(OptimizerError):
        app_restore.restore(phone, record, True, token)
    assert not phone.sent(INSTALL)


def test_app_restore_already_available_does_not_repeat_install():
    phone, record = removed()
    token = app_restore.restore(phone, record).data["review"]
    available(phone)
    assert app_restore.restore(phone, record).data["outcome"] == "available"
    assert (
        app_restore.restore(phone, record, True, token).data["outcome"] == "available"
    )
    assert not phone.sent(INSTALL)


@pytest.mark.parametrize(
    ("message", "outcome"), [("Success", "uncertain"), ("Failure", "refused")]
)
def test_app_restore_requires_observed_access_and_fresh_review(message, outcome):
    phone, record = removed()
    phone.outputs[INSTALL] = message
    token = app_restore.restore(phone, record).data["review"]
    assert app_restore.restore(phone, record, True, token).data["outcome"] == outcome
    with pytest.raises(OptimizerError):
        app_restore.restore(phone, record, True, token)
    assert phone.sent(INSTALL) == [INSTALL]
    assert activity.report(phone.serial).data["entries"][0]["outcome"] == outcome
