"""Private DNS operations against a simulated phone and a temporary journal."""

import json
import os
import shlex

import pytest

from mobopt import runlog, sessions
from mobopt.android import dns, dns_records
from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError
from mobopt.render import to_markdown


class Phone:
    serial = "DNS-TEST"

    def __init__(self):
        self.settings = {"adb_enabled": "1"}
        self.commands = []
        self.after_write = None
        self.online = True
        self.failed_providers = set()
        self.ipv6_only = False
        self.sdk = "33"

    def shell(self, command, timeout, tolerate_failure=False):
        assert timeout > 0
        self.commands.append(command)
        if not self.online:
            raise AdbError("USB disconnected")
        if command.startswith("getprop "):
            return self.sdk
        if command == dns.READ_SETTINGS:
            return "".join(f"{key}={value}\n" for key, value in self.settings.items())
        mode = (
            self.settings.get(dns.MODE)
            or self.settings.get(dns.DEFAULT)
            or "opportunistic"
        )
        host = self.settings.get(dns.HOSTNAME) if mode == "hostname" else None
        if command == dns.LINKS:
            properties = "InterfaceName: wlan0"
            if host:
                properties += f" PrivateDnsServerName: {host} ValidatedPrivateDnsAddresses: [192.0.2.3]"
            return f"Active default network: 102\n  NetworkAgentInfo{{network{{102}} lp{{ {properties} }} nc{{ WIFI }} }}"
        if command.startswith(("ping ", "ping6 ")):
            assert tolerate_failure
            name = command.split()[-1]
            if host in self.failed_providers or (
                self.ipv6_only and command.startswith("ping ")
            ):
                return ""
            return f"PING {name} ({'2001:db8::1' if self.ipv6_only else '192.0.2.1'}): 56 data bytes\n100% packet loss"
        words = shlex.split(command)
        assert words[:1] == ["settings"]
        assert words[2:3] == ["global"]
        if words[1] == "delete":
            self.settings.pop(words[3], None)
        elif words[1] == "put":
            self.settings[words[3]] = words[4]
        else:
            pytest.fail(f"unexpected Android command: {words}")
        if self.after_write:
            self.after_write(words)
        return ""

    @property
    def changes(self):
        return [
            s
            for s in self.commands
            if s.startswith(("settings put ", "settings delete "))
        ]


@pytest.fixture
def phone(monkeypatch):
    sim = Phone()

    def usb(serial):
        if not sim.online or serial != sim.serial:
            raise AdbError("USB disconnected")

    monkeypatch.setattr(dns, "require_usb", usb)
    monkeypatch.setattr(dns, "LINK_ATTEMPTS", 1)
    return sim


def make_plan(phone, hostname=None):
    if hostname is None:
        report = dns.plan(phone, provider="adguard")
    else:
        report = dns.plan(phone, hostname=hostname)
    return report.notes[-1].split("computer: ", 1)[1]


def test_preview_is_separate_and_unique(phone):
    phone.settings[dns.DEFAULT] = "off"
    first = make_plan(phone)
    second = make_plan(phone)
    assert first != second
    preview = to_markdown(dns.apply(phone, first))
    assert "AdGuard Public DNS" in preview and dns.ADGUARD in preview
    assert "DNS queries" in preview and "connectivity" in preview
    assert "select Off" in preview and "(setting absent)" in preview
    assert "metric.gstatic.com" in preview and "Offline recovery" in preview
    assert not phone.changes and not runlog.read_journal()
    assert not any(command.startswith("ping") for command in phone.commands)
    with pytest.raises(OptimizerError, match="latest outstanding"):
        dns.restore(phone, first, True)
    assert not phone.changes


@pytest.mark.parametrize(
    "hostname",
    [
        "",
        "dns",
        "1.1.1.1",
        "dns.test:443",
        "https://dns.test",
        "-dns.test",
        "dns.test\n",
        "a" * 64 + ".test",
        "dns.test;date",
        "dns..test",
    ],
)
def test_invalid_hostname_cannot_reach_adb(phone, hostname):
    with pytest.raises(OptimizerError):
        dns.plan(phone, hostname=hostname)
    assert not phone.commands


def test_preview_rejects_unknown_mode_unusable_listing_and_old_android(phone):
    phone.settings[dns.MODE] = "invalid"
    with pytest.raises(OptimizerError, match="unrecognized"):
        make_plan(phone)
    phone.settings = {}
    with pytest.raises(OptimizerError, match="verify the Android settings listing"):
        make_plan(phone)
    phone.sdk = "27"
    with pytest.raises(OptimizerError, match="Android 9"):
        make_plan(phone)
    assert not phone.changes


@pytest.mark.parametrize(
    "original",
    [
        {},
        {dns.MODE: "", dns.HOSTNAME: ""},
        {dns.MODE: "off", dns.HOSTNAME: "null"},
        {dns.MODE: "hostname", dns.HOSTNAME: "Old.Dns.test"},
    ],
)
def test_exact_restore_and_verified_lookup(phone, original):
    phone.settings.update(original)
    expected = dict(phone.settings)
    path = make_plan(phone, "filter.example")
    phone.ipv6_only = True
    applied = dns.apply(phone, path, True)
    assert "validated filter.example" in to_markdown(applied)
    assert phone.settings[dns.MODE] == "hostname"
    assert phone.settings[dns.HOSTNAME] == "filter.example"
    journal = runlog.read_journal()[-1]
    assert journal["action"] == "dns apply" and shlex.split(journal["undo"])[-2:] == [
        path,
        "--confirm",
    ]
    changed = list(phone.changes)
    preview = dns.restore(phone, path)
    assert "Restore these values" in to_markdown(preview) and phone.changes == changed
    restored = dns.restore(phone, path, True)
    assert "Name resolution verified" in to_markdown(restored)
    assert phone.settings == expected
    assert runlog.read_journal()[-1]["action"] == "dns restore"
    names = {cmd.split()[-1] for cmd in phone.commands if cmd.startswith("ping6 ")}
    assert len(names) == 2 and all(
        name.endswith("-dnsotls-ds.metric.gstatic.com") for name in names
    )


def test_failed_lookup_rolls_back(phone):
    path = make_plan(phone)
    phone.failed_providers.add(dns.ADGUARD)
    with pytest.raises(
        OptimizerError, match="could not resolve.*restored and verified"
    ):
        dns.apply(phone, path, True)
    assert (
        phone.settings == {"adb_enabled": "1"}
        and "settings delete global private_dns_mode" in phone.changes
    )


@pytest.mark.parametrize("error", [AdbError("USB timed out"), KeyboardInterrupt()])
@pytest.mark.parametrize("failed_key", [dns.MODE, dns.HOSTNAME])
def test_interruption_after_write_recovers_using_saved_checkpoint(
    phone, error, failed_key
):
    path = make_plan(phone)

    def fail_once(words):
        if words[3] == failed_key:
            assert json.loads(dns_records.Path(path).read_text())["original"] == {
                "mode": None,
                "hostname": None,
            }
            receipt = dns_records.Path(path).parent.parent / "dns-recovery.json"
            assert json.loads(receipt.read_text())[-1]["plan"] == path
            phone.after_write = None
            raise error

    phone.after_write = fail_once
    with pytest.raises(OptimizerError, match="restored and verified"):
        dns.apply(phone, path, True)
    assert phone.settings == {"adb_enabled": "1"}


def test_disconnect_records_pending_rollback_then_resume(phone):
    path = make_plan(phone)

    def disconnect(words):
        phone.online = False
        phone.after_write = None

    phone.after_write = disconnect
    with pytest.raises(OptimizerError, match="Restoration pending.*Offline recovery"):
        dns.apply(phone, path, True)
    assert phone.settings == {"adb_enabled": "1", dns.HOSTNAME: dns.ADGUARD}
    assert runlog.read_journal()[0]["undo"]
    phone.online = True
    dns.restore(phone, path, True)
    assert phone.settings == {"adb_enabled": "1"}


def test_restore_disconnected_after_first_write_can_resume(phone):
    path = make_plan(phone)
    dns.apply(phone, path, True)

    def disconnect(words):
        phone.online = False
        phone.after_write = None

    phone.after_write = disconnect
    with pytest.raises(OptimizerError, match="Recovery instructions"):
        dns.restore(phone, path, True)
    assert phone.settings == {"adb_enabled": "1", dns.HOSTNAME: dns.ADGUARD}
    phone.online = True
    dns.restore(phone, path, True)
    assert phone.settings == {"adb_enabled": "1"}


def test_restore_reports_network_failure_separately(phone):
    path = make_plan(phone)
    dns.apply(phone, path, True)
    phone.failed_providers.add(None)
    restored = to_markdown(dns.restore(phone, path, True))
    assert "mode and hostname restored and verified" in restored
    assert "Name resolution after restore is unverified" in restored


def test_stale_preview_and_manual_provider_after_apply_are_protected(phone):
    path = make_plan(phone)
    phone.settings[dns.HOSTNAME] = "manual.example"
    with pytest.raises(OptimizerError, match="changed since preview"):
        dns.apply(phone, path, True)
    assert not phone.changes
    path = make_plan(phone)
    dns.apply(phone, path, True)
    for key, value in [(dns.HOSTNAME, "new.example"), (dns.MODE, "off")]:
        expected = dict(phone.settings)
        phone.settings[key] = value
        changes = list(phone.changes)
        with pytest.raises(OptimizerError, match="outside this step"):
            dns.restore(phone, path, True)
        assert changes == phone.changes
        phone.settings = expected


def test_recovery_refuses_to_undo_an_unattempted_setting(phone):
    path = make_plan(phone)

    def change_mode(words):
        phone.after_write = None
        phone.settings[dns.MODE] = "hostname"  # manual change during the first write
        raise AdbError("read timed out")

    phone.after_write = change_mode
    with pytest.raises(OptimizerError, match="Restoration pending"):
        dns.apply(phone, path, True)
    assert phone.changes == [
        "settings put global private_dns_specifier dns.adguard-dns.com"
    ]


def test_latest_plan_restores_first_even_if_earlier_target_matches(phone):
    first = make_plan(phone, "one.example")
    dns.apply(phone, first, True)
    second = make_plan(phone, "two.example")
    dns.apply(phone, second, True)
    third = make_plan(phone, "one.example")
    dns.apply(phone, third, True)
    writes = list(phone.changes)
    with pytest.raises(OptimizerError, match="latest outstanding"):
        dns.restore(phone, first, True)
    assert phone.changes == writes
    for path in (third, second, first):
        dns.restore(phone, path, True)
    assert phone.settings == {"adb_enabled": "1"}


def test_only_the_original_local_plan_and_usb_device_can_apply(phone):
    path = dns_records.Path(make_plan(phone))
    phone.online = False
    with pytest.raises(AdbError, match="USB"):
        dns.apply(phone, str(path), True)
    phone.online = True
    phone.serial = "ANOTHER-FAKE"
    with pytest.raises(OptimizerError, match="attached device"):
        dns.apply(phone, str(path), True)
    phone.serial = "DNS-TEST"
    path.write_bytes(path.read_bytes().replace(b"dns.adguard-dns.com", b"dns.example"))
    with pytest.raises(OptimizerError, match="changed since preview"):
        dns.apply(phone, str(path), True)
    assert not phone.changes


def test_storage_failure_precedes_phone_write(phone, monkeypatch):
    path = make_plan(phone)

    def fail(*args):
        raise OptimizerError("disk full")

    monkeypatch.setattr(dns_records, "_write", fail)
    with pytest.raises(OptimizerError, match="disk full"):
        dns.apply(phone, path, True)
    assert not phone.changes


def test_concurrent_process_cannot_start_second_change(phone):
    path = make_plan(phone)
    with dns_records.locked(phone.serial):
        with pytest.raises(OptimizerError, match="another DNS change"):
            dns.apply(phone, path, True)
    assert not phone.changes


def test_link_requires_validated_address_on_active_network():
    dump = (
        "Active default network: 102\n"
        "NetworkAgentInfo{network{101} lp{{PrivateDnsServerName: filter.test ValidatedPrivateDnsAddresses: [192.0.2.10]}}}\n"
        "NetworkAgentInfo{network{102} lp{{PrivateDnsServerName: filter.test ValidatedPrivateDnsAddresses: []}}}\n"
    )
    assert not dns._validated_link(dump, "filter.test")
    assert dns._validated_link(dump.replace("[]", "[/2001:db8::1]"), "filter.test")
    assert not dns._validated_link(
        dump.replace("network{102}", "network{103}"), "filter.test"
    )


def test_unwritable_dns_folder_is_reported_without_changes(phone, monkeypatch):
    def fail_directory(serial):
        raise PermissionError("local DNS folder unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(runlog, "run_directory", fail_directory)
        with pytest.raises(
            OptimizerError, match="cannot access the local DNS recovery folder"
        ):
            dns.plan(phone, provider="adguard")
    assert not phone.changes


def test_android_9_null_dns_name_is_not_a_strict_hostname():
    text = "Active default network: 42\nNetworkAgentInfo{network{42} lp{PrivateDnsServerName: null}}\n"
    assert dns._validated_link(text, None)


@pytest.mark.skipif(os.name != "posix", reason="macOS desktop sessions")
def test_customer_plan_and_journal_do_not_publish_session(phone, monkeypatch):
    customer = sessions.change("begin")["session"]
    monkeypatch.setenv(sessions.VARIABLE, customer)
    with sessions.lease(phone.serial):
        path = make_plan(phone)
        dns.apply(phone, path, True)
        journal = runlog.read_journal()
        assert journal[-1]["undo"] and path in journal[-1]["undo"]
        assert customer not in json.dumps(journal)
        assert customer not in str(runlog.home())


@pytest.mark.skipif(os.name != "posix", reason="macOS desktop sessions")
def test_customer_dns_undo_needs_original_plan_phone_and_personal_mode(
    phone, monkeypatch
):
    original = dict(phone.settings)
    first = sessions.change("begin")["session"]
    monkeypatch.setenv(sessions.VARIABLE, first)
    with sessions.lease(phone.serial):
        path = make_plan(phone)
        dns.apply(phone, path, True)
    changes = list(phone.changes)
    sessions.change("end")
    second = sessions.change("begin")["session"]
    monkeypatch.setenv(sessions.VARIABLE, second)
    with sessions.lease(phone.serial):
        with pytest.raises(OptimizerError, match="attached device"):
            dns.restore(phone, path)
        assert not runlog.read_journal()
    monkeypatch.delenv(sessions.VARIABLE)
    with pytest.raises(OptimizerError, match="attached device"):
        dns.restore(phone, path)
    sessions.change("end")
    with pytest.raises(OptimizerError, match="attached device"):
        dns.restore(phone, path)
    sessions.change("personal")
    with pytest.raises(OptimizerError, match="attached device"):
        dns.apply(phone, path, True)
    with monkeypatch.context() as other:
        other.setattr(phone, "serial", "ANOTHER-FAKE")
        with pytest.raises(OptimizerError, match="attached device"):
            dns.restore(phone, path, True)
    assert "Restore these values" in to_markdown(dns.restore(phone, path))
    assert phone.changes == changes
    newer = make_plan(phone, "new.example")
    dns.apply(phone, newer, True)
    with pytest.raises(OptimizerError, match="latest outstanding"):
        dns.restore(phone, path, True)
    dns.restore(phone, newer, True)
    dns.restore(phone, path, True)
    assert phone.settings == original
    with pytest.raises(OptimizerError, match="latest outstanding"):
        dns.restore(phone, path, True)


@pytest.mark.skipif(os.name != "posix", reason="macOS desktop sessions")
def test_customer_dns_interrupted_change_survives_startup_cleanup(phone, monkeypatch):
    def disconnect(words):
        phone.online = False
        phone.after_write = None

    original = dict(phone.settings)
    monkeypatch.setenv(sessions.VARIABLE, sessions.change("begin")["session"])
    with sessions.lease(phone.serial):
        path = make_plan(phone)
        phone.after_write = disconnect
        with pytest.raises(OptimizerError, match="Restoration pending"):
            dns.apply(phone, path, True)
    monkeypatch.delenv(sessions.VARIABLE)
    sessions.change("startup")
    sessions.change("personal")
    phone.online = True
    dns.restore(phone, path, True)
    assert phone.settings == original
    assert [entry["action"] for entry in runlog.read_journal()] == ["dns restore"]
