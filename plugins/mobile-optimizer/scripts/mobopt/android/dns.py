"""Owner-approved Android Private DNS changes, with USB recovery."""

from __future__ import annotations

import ipaddress
import os
import re
import shlex
import sys
import time
from pathlib import Path
from typing import NamedTuple
from uuid import uuid4

from mobopt import runlog
from mobopt.android import dns_records
from mobopt.android.adb import require_usb
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table

ADGUARD = "dns.adguard-dns.com"
MODES = {"hostname", "off", "opportunistic", "", None}
LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")
MODE = "private_dns_mode"
HOSTNAME = "private_dns_specifier"
DEFAULT = "private_dns_default_mode"
# 'settings get' renders an absent property as the literal string 'null'.
# Listing the keys distinguishes absence, an empty string, and a stored value.
READ_SETTINGS = "settings list global | grep -E '^(adb_enabled|private_dns_(mode|specifier|default_mode))='"
LINKS = "dumpsys connectivity | grep -E '^[[:space:]]*(Active default network:|NetworkAgentInfo\\{)'"
LINK_ATTEMPTS = 10
ADB_TIMEOUT = 8


class State(NamedTuple):
    mode: str | None
    hostname: str | None


def _hostname(value: str, *, custom: bool = False) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= 253:
        raise OptimizerError("enter a valid ASCII Private DNS hostname")
    labels = value.split(".")
    if not all(LABEL.fullmatch(label) for label in labels) or (
        custom and (len(labels) < 2 or not re.search("[A-Za-z]", labels[-1]))
    ):
        raise OptimizerError(
            "enter a DNS hostname, such as dns.example.org, without a scheme, port or path"
        )
    return value


def _state(device) -> tuple[State, str]:
    text = device.shell(READ_SETTINGS, timeout=ADB_TIMEOUT)
    values = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if (
            not sep
            or key not in {"adb_enabled", MODE, HOSTNAME, DEFAULT}
            or key in values
        ):
            raise OptimizerError(
                "cannot read the Android Private DNS settings reliably"
            )
        values[key] = value
    if values.get("adb_enabled") != "1":
        raise OptimizerError(
            "cannot verify the Android settings listing; check authorized USB debugging"
        )
    mode, hostname = values.get(MODE), values.get(HOSTNAME)
    default = values.get(DEFAULT) or "opportunistic"
    if mode not in MODES or default not in {"hostname", "off", "opportunistic"}:
        raise OptimizerError(
            "unrecognized Android Private DNS mode; review Private DNS in Settings"
        )
    if hostname:
        _hostname(hostname)
    return State(mode, hostname), default


def _check(device, allowed) -> State:
    current, _ = _state(device)
    if current not in allowed:
        raise OptimizerError(
            "DNS settings changed outside this step; review the current Android Settings before continuing"
        )
    return current


def _value(value: str | None) -> str:
    if value is None:
        return "(setting absent)"
    return value if value else "(empty string)"


def _offline(original: State, default: str) -> str:
    effective = original.mode or default
    option = {
        "off": "Off",
        "opportunistic": "Automatic",
        "hostname": f"Private DNS provider hostname and enter {original.hostname}",
    }[effective]
    return f'Offline recovery: on the phone open Settings, search for "Private DNS", select {option}, then save. USB restore recovers the exact stored values.'


def _preview(path: Path, data: dict, title: str) -> Report:
    original = State(**data["original"])
    return Report(
        title,
        [
            Table(
                "Private DNS settings",
                [Column("Setting"), Column("Original"), Column("Requested")],
                [
                    ["Mode", _value(original.mode), "hostname"],
                    ["Provider hostname", _value(original.hostname), data["hostname"]],
                ],
            )
        ],
        [
            f"Selected provider: {data['provider']}. It can receive DNS queries from this phone. Filtering can break app connectivity.",
            "Verification resolves a random Android probe name under metric.gstatic.com from the phone and may send an echo request to the resolved address.",
            data["offline_recovery"],
            f"Plan and recovery instructions on this computer: {path}",
        ],
    )


def plan(device, provider: str | None = None, hostname: str | None = None) -> Report:
    if provider == "adguard" and hostname is None:
        target, label = ADGUARD, "AdGuard Public DNS"
    elif provider is None and hostname is not None:
        target, label = _hostname(hostname, custom=True), "Custom"
    else:
        raise OptimizerError("choose either --provider adguard or --hostname HOST")
    require_usb(device.serial)
    sdk = device.shell("getprop ro.build.version.sdk", timeout=ADB_TIMEOUT).strip()
    if not sdk.isdecimal() or int(sdk) < 28:
        raise OptimizerError("Android Private DNS requires Android 9 (API 28) or later")
    original, default = _state(device)
    if (original.mode or default) == "hostname" and not original.hostname:
        raise OptimizerError(
            "current Private DNS provider hostname is missing; review Android Settings"
        )
    data = {
        "original": original._asdict(),
        "default_mode": default,
        "provider": label,
        "hostname": target,
        "offline_recovery": _offline(original, default),
    }
    path = dns_records.save(device.serial, data)
    return _preview(path, data, "Private DNS preview")


def _load_plan(device, plan_path: str, *, restoring=False) -> tuple[Path, dict]:
    path, data = dns_records.load(device.serial, plan_path, restoring=restoring)
    original = data.get("original")
    if not isinstance(original, dict) or set(original) != {"mode", "hostname"}:
        raise OptimizerError("invalid original settings in DNS plan; make a fresh plan")
    mode, previous = original["mode"], original["hostname"]
    default = data.get("default_mode")
    if (
        (mode is not None and not isinstance(mode, str))
        or mode not in MODES
        or default not in ("hostname", "off", "opportunistic")
    ):
        raise OptimizerError("invalid mode in DNS plan; make a fresh plan")
    if previous is not None and previous != "":
        _hostname(previous)
    if (mode or default) == "hostname" and not previous:
        raise OptimizerError("missing original provider hostname in DNS plan")
    hostname = _hostname(data.get("hostname"), custom=True)
    label = data.get("provider")
    if not (
        label == "Custom" or (label == "AdGuard Public DNS" and hostname == ADGUARD)
    ):
        raise OptimizerError("invalid provider in DNS plan; make a fresh plan")
    if data.get("offline_recovery") != _offline(State(mode, previous), default):
        raise OptimizerError(
            "invalid recovery instructions in DNS plan; make a fresh plan"
        )
    return path, data


def _validated_link(text: str, hostname: str | None) -> bool:
    active = re.search(r"^\s*Active default network:\s*(\d+)\s*$", text, re.MULTILINE)
    if not active:
        return False
    for line in text.splitlines():
        if (
            not line.lstrip().startswith("NetworkAgentInfo{")
            or f"network{{{active[1]}}}" not in line
        ):
            continue
        if "lp{" not in line:
            continue
        link = line.split("lp{", 1)[1].split(" nc{", 1)[0].split("Stacked:", 1)[0]
        server = re.search(r"PrivateDnsServerName:\s*([^\s}]+)", link)
        if hostname is None:
            return server is None or server[1] == "null"
        addresses = re.search(r"ValidatedPrivateDnsAddresses:\s*\[([^\]]+)\]", link)
        if server and server[1].lower() == hostname.lower() and addresses:
            return any(
                _ip(value.strip().lstrip("/")) for value in addresses[1].split(",")
            )
    return False


def _ip(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return not address.is_unspecified and not address.is_loopback


def _verify_resolution(device, strict_hostname: str | None) -> None:
    for attempt in range(LINK_ATTEMPTS):
        if _validated_link(device.shell(LINKS, timeout=ADB_TIMEOUT), strict_hostname):
            break
        if attempt + 1 < LINK_ATTEMPTS:
            time.sleep(2)
    else:
        raise OptimizerError(
            "Android did not confirm the requested DNS configuration on its active network"
        )
    # Use the AOSP NetworkMonitor one-time probe suffix. A numeric address in
    # ping's header proves lookup succeeded even when the network blocks ICMP.
    host = uuid4().hex[:8] + "-dnsotls-ds.metric.gstatic.com"
    for ping in ("ping", "ping6"):
        output = device.shell(
            f"{ping} -c 1 -W 1 {host}", timeout=ADB_TIMEOUT, tolerate_failure=True
        )
        header = re.search(
            rf"^PING\s+{re.escape(host)}\s*\(([^()\s]+)\)",
            output,
            re.MULTILINE | re.IGNORECASE,
        )
        if header and _ip(header[1]):
            return
    raise OptimizerError(
        "the phone could not resolve the fresh Android DNS validation name"
    )


def _write_setting(device, key, value) -> None:
    if value is None:
        device.shell(f"settings delete global {key}", timeout=ADB_TIMEOUT)
    else:
        device.shell(
            f"settings put global {key} {shlex.quote(value)}", timeout=ADB_TIMEOUT
        )


def _step(device, recovery, stage, key, before, after):
    if before == after:
        return
    recovery.checkpoint(stage)
    _check(device, [before])
    value = after.hostname if key == HOSTNAME else after.mode
    _write_setting(device, key, value)
    _check(device, [after])


def _undo_command(device, path) -> str:
    script = Path(__file__).resolve().parents[2] / "mobile_optimizer.py"
    args = [
        sys.executable,
        str(script),
        "--serial",
        device.serial,
        "dns",
        "restore",
        "--plan",
        str(path),
        "--confirm",
    ]
    if os.name == "nt":
        # The Windows guide uses PowerShell, whose single-quoted literals do not
        # expand variables or evaluate metacharacters in a saved local path.
        return "& " + " ".join("'" + arg.replace("'", "''") + "'" for arg in args)
    return shlex.join(args)


def _restore(device, path, data, recovery, confirm):
    original = State(**data["original"])
    middle = State(original.mode, data["hostname"])
    target = State("hostname", data["hostname"])
    stage = recovery.stage(path)
    allowed = {
        "apply-hostname": (original, middle),
        "apply-mode": (middle, target),
        "applied": (target,),
        "restore-mode": (middle, target),
        "restore-hostname": (original, middle),
    }[stage]
    current = _check(device, allowed)
    if not confirm:
        result = _preview(path, data, "Private DNS restore preview")
        result.tables = [
            Table(
                "Restore these values",
                [Column("Setting"), Column("Current"), Column("Restore")],
                [
                    ["Mode", _value(current.mode), _value(original.mode)],
                    [
                        "Provider hostname",
                        _value(current.hostname),
                        _value(original.hostname),
                    ],
                ],
            )
        ]
        result.notes.append("Add --confirm after reviewing the restore.")
        return result
    if current == target:
        _step(device, recovery, "restore-mode", MODE, target, middle)
        current = middle
    if current == middle:
        _step(device, recovery, "restore-hostname", HOSTNAME, middle, original)
    _check(device, [original])
    note = "Original Private DNS mode and hostname restored and verified on the phone."
    strict = (
        original.hostname
        if (original.mode or data["default_mode"]) == "hostname"
        else None
    )
    try:
        _verify_resolution(device, strict)
        note += " Name resolution verified."
    except (OptimizerError, KeyboardInterrupt) as exc:
        note += (
            f" Name resolution after restore is unverified ({exc or 'interrupted'})."
        )
    runlog.record(device.serial, "dns restore", note, None)
    recovery.finish()
    return Report("Private DNS restore", notes=[note, f"Recovery instructions: {path}"])


def apply(device, plan_path: str, confirm: bool = False) -> Report:
    path, data = _load_plan(device, plan_path)
    require_usb(device.serial)
    original, default = _state(device)
    if original != State(**data["original"]) or (
        not original.mode and default != data["default_mode"]
    ):
        raise OptimizerError("DNS settings changed since preview; make a fresh plan")
    if not confirm:
        report = _preview(path, data, "Private DNS apply preview")
        report.notes.append("Add --confirm after reviewing this plan.")
        return report
    target = State("hostname", data["hostname"])
    if original == target:
        return Report(
            "Private DNS",
            notes=[
                "The requested provider is already configured; no change was needed."
            ],
        )
    middle = State(original.mode, target.hostname)
    undo = _undo_command(device, path)
    with dns_records.locked(device.serial) as recovery:
        _check(device, [original])
        recovery.start(path)
        try:
            runlog.record(
                device.serial, "dns apply started", f"Recovery plan: {path}", undo
            )
            _step(device, recovery, "apply-hostname", HOSTNAME, original, middle)
            _step(device, recovery, "apply-mode", MODE, middle, target)
            _verify_resolution(device, target.hostname)
            _check(device, [target])
            recovery.checkpoint("applied")
            runlog.record(
                device.serial,
                "dns apply",
                f"Confirmed {target.hostname}; name resolution verified.",
                undo,
            )
        except (OptimizerError, OSError, KeyboardInterrupt) as exc:
            problem = str(exc) or "interrupted"
            try:
                require_usb(device.serial)
                result = _restore(device, path, data, recovery, True)
            except (OptimizerError, OSError, KeyboardInterrupt) as restore_error:
                raise OptimizerError(
                    f"DNS change failed ({problem}). Restoration pending ({restore_error or 'interrupted'}). Reconnect by USB and preview dns restore --plan for {path}. {data['offline_recovery']}"
                ) from exc
            raise OptimizerError(
                f"DNS change failed ({problem}). {result.notes[0]}"
            ) from exc
    return Report(
        "Private DNS applied",
        notes=[
            f"Android validated {target.hostname} on the active network and resolved a fresh name.",
            f"Undo: {undo}",
        ],
    )


def restore(device, plan_path: str, confirm: bool = False) -> Report:
    path, data = _load_plan(device, plan_path, restoring=True)
    require_usb(device.serial)
    with dns_records.locked(device.serial) as recovery:
        try:
            return _restore(device, path, data, recovery, confirm)
        except (OptimizerError, OSError, KeyboardInterrupt) as exc:
            raise OptimizerError(
                f"DNS restore could not finish ({exc or 'interrupted'}). Recovery instructions: {path}. {data['offline_recovery']}"
            ) from exc
