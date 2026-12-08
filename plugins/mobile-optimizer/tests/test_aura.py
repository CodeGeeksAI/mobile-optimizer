"""Aura detection and evidence-bound removal on a simulated phone."""

import json

import pytest

from fakes import FakePhone, fixture
from mobopt import cli, runlog
from mobopt.android import aura, security_removal
from mobopt.errors import OptimizerError

AURA = "com.aura.oobe.samsung.gl"
CANDIDATE = "com.example.appcloud"
HOME = "net.example.home"
APK = "/system/priv-app/Aura/base.apk"
PROPERTIES = "getprop ro.product.manufacturer; getprop ro.product.model"


def aura_phone():
    package_info = fixture("security-package.txt").replace("net.example.clock", AURA)
    permission_info = (
        "    requested permissions:\n"
        "      android.permission.INSTALL_PACKAGES\n"
        "      android.permission.GET_ACCOUNTS\n"
        "    install permissions:\n"
        "      android.permission.INSTALL_PACKAGES: granted=true\n"
    )
    package_info = package_info.replace(
        "    User 0:", permission_info + "    User 0:", 1
    )
    package_info = package_info.replace(
        "    User 10:",
        "      runtime permissions:\n"
        "        android.permission.GET_ACCOUNTS: granted=false, flags=[]\n"
        "    User 10:",
        1,
    )
    package_info = package_info.replace(
        "Hidden system packages:",
        "      runtime permissions:\n"
        "        android.permission.GET_ACCOUNTS: granted=true, flags=[]\n"
        "Hidden system packages:",
        1,
    )
    installed = f"package:android\npackage:{AURA}\npackage:{CANDIDATE}\n"
    return FakePhone(
        outputs={
            PROPERTIES: "samsung\nSM-A515U1\n",
            "pm list users": "Users:\n\tUserInfo{0:Owner:13} running\n\tUserInfo{10:Work profile:30} running\n",
            "pm list packages --user 0 -u": installed,
            "pm list packages --user 0 -d": f"package:{AURA}\n",
            "pm list packages --user 0": installed,
            "pm list packages --user 10 -u": installed,
            "pm list packages --user 10 -d": "",
            "pm list packages --user 10": installed,
            f"dumpsys package {AURA}": package_info,
            f"dumpsys package {CANDIDATE}": "",
            f"pm path --user 0 {AURA}": f"package:{APK}\n",
            "am get-current-user": "0\n",
            "pm list packages -s -i": f"package:{AURA} installer=null\n",
            "settings get secure": "net.example.keyboard/.Service\n",
            "cmd package resolve-activity": f"{HOME}/.Launcher\n",
            f"pm uninstall --user 0 --versionCode 41 {AURA}": "Success\n",
        }
    )


def test_default_cli_checks_primary_and_lists_work_profile(
    monkeypatch, optimizer_home, capsys
):
    phone = aura_phone()
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    monkeypatch.setattr(cli, "require_usb", lambda serial: None)

    assert cli.main(["security", "check-aura"]) == 0
    output = capsys.readouterr().out
    assert "Work profile" in output and "Not checked" in output
    assert "Documented package ID for this model" in output
    assert (
        "Disabled" in output and "Possible Aura-related package; review only" in output
    )
    assert "INSTALL_PACKAGES | Yes | Granted" in output
    assert "GET_ACCOUNTS | Yes | Not granted" in output
    assert not phone.sent("pm list packages --user 10")
    assert not phone.sent("pm uninstall")
    [path] = optimizer_home.rglob("unity-aura-*.json")
    evidence = json.loads(path.read_text(encoding="utf-8"))
    assert [app["package"] for app in evidence["apps"]] == [AURA]


def test_selected_secondary_profile_is_read_only_and_uses_its_permissions(
    optimizer_home,
):
    phone = aura_phone()
    phone.outputs["pm list packages --user 0"] = "package:android\n"
    phone.outputs["pm list packages --user 0 -d"] = ""
    report = aura.check(phone, [10])

    assert [10, "Work profile", "Checked"] in report.tables[1].rows
    assert [10, AURA, "GET_ACCOUNTS", "Yes", "Granted"] in report.tables[3].rows
    assert all(row[-1] is None for row in report.tables[2].rows)
    assert not list(optimizer_home.rglob("unity-aura-*.json"))
    assert not phone.sent("pm uninstall")


def test_inaccessible_profile_is_not_a_negative_finding():
    phone = aura_phone()
    phone.outputs["pm list packages --user 10"] = ""
    report = aura.check(phone, [10])

    assert [
        10,
        "Work profile",
        "Not verified; Android package inventory unavailable",
    ] in report.tables[1].rows
    assert all(row[0] != 10 for row in report.tables[2].rows)


def test_catalogued_ids_match_on_other_manufacturers(optimizer_home):
    phone = aura_phone()
    phone.outputs[PROPERTIES] = "unknown manufacturer\nUnknown model\n"
    report = aura.check(phone, [])

    assert [
        0,
        "AppCloud",
        AURA,
        "4.1",
        "Disabled",
        "Documented Unity Aura package ID",
        "Available",
    ] in report.tables[2].rows


def test_aura_removal_requires_exact_evidence_preview_and_current_version(
    optimizer_home,
):
    phone = aura_phone()
    aura.check(phone, [])
    [path] = optimizer_home.rglob("unity-aura-*.json")

    with pytest.raises(OptimizerError, match="requires a documented package"):
        security_removal.uninstall(phone, path, CANDIDATE)
    with pytest.raises(OptimizerError, match="preview this exact report"):
        security_removal.uninstall(phone, path, AURA, confirm=True)

    preview = security_removal.uninstall(phone, path, AURA)
    assert preview.tables[0].rows[0][:4] == ["AppCloud", AURA, "4.1", "41"]
    assert "factory copy remains" in preview.notes[0]
    assert not phone.sent("pm uninstall")
    package_info = phone.outputs[f"dumpsys package {AURA}"]
    phone.outputs[f"dumpsys package {AURA}"] = package_info.replace(
        "versionCode=41", "versionCode=42"
    )
    with pytest.raises(OptimizerError, match="changed or could not be verified"):
        security_removal.uninstall(phone, path, AURA, confirm=True)
    assert not phone.sent("pm uninstall")

    phone.outputs[f"dumpsys package {AURA}"] = package_info
    security_removal.uninstall(phone, path, AURA, confirm=True)
    assert phone.sent("pm uninstall") == [
        f"pm uninstall --user 0 --versionCode 41 {AURA}"
    ]
    assert f"install-existing --user 0 {AURA}" in runlog.read_journal()[-1]["undo"]


def test_protected_aura_package_cannot_open_an_uninstall_preview(optimizer_home):
    phone = aura_phone()
    phone.outputs["settings get secure"] = f"{AURA}/.Service\n"

    report = aura.check(phone, [])

    assert "Protected: it is the keyboard in use" in report.tables[2].rows[0]
    assert not list(optimizer_home.rglob("unity-aura-*.json"))
    assert not phone.sent("pm uninstall")
