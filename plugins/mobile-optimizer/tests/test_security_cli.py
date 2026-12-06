"""Exercise the normal CLI dispatch for app security and DNS filtering."""

import pytest

from fakes import FakePhone
from mobopt import cli
from mobopt.android import dns, security
from mobopt.android.adb import AdbError
from mobopt.render import Report


def test_security_scan_requires_usb_before_reading_apps(monkeypatch, capsys):
    phone = FakePhone()
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)

    def no_usb(serial):
        assert serial == phone.serial
        raise AdbError("connect the selected phone by USB")

    monkeypatch.setattr(cli, "require_usb", no_usb)
    assert cli.main(["security", "scan"]) == 2
    assert "connect the selected phone by USB" in capsys.readouterr().err
    assert not phone.commands


def test_security_scan_does_not_dispatch_dns(monkeypatch, capsys):
    phone = FakePhone()
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    monkeypatch.setattr(cli, "require_usb", lambda serial: None)
    monkeypatch.setattr(security, "scan", lambda device: Report("scan only"))

    assert cli.main(["security", "scan"]) == 0
    assert "scan only" in capsys.readouterr().out
    assert not phone.commands


def test_dns_plan_requires_an_explicit_provider():
    with pytest.raises(SystemExit) as failure:
        cli.build_parser().parse_args(["dns", "plan"])
    assert failure.value.code == 2


@pytest.mark.parametrize("step", ["apply", "restore"])
def test_cli_dns_actions_are_previewed_default(monkeypatch, capsys, step):
    phone = FakePhone()
    monkeypatch.setattr(cli, "select_device", lambda serial: phone)
    calls = []

    def execute(device, path, confirm):
        calls.append((device, path, confirm))
        return Report("DNS action")

    monkeypatch.setattr(dns, step, execute)
    args = ["dns", step, "--plan", "plan with spaces.json"]
    assert cli.main(args) == 0
    assert cli.main([*args, "--confirm"]) == 0
    assert calls == [(phone, args[-1], False), (phone, args[-1], True)]
    assert "DNS action" in capsys.readouterr().out
