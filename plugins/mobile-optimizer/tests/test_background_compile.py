"""One reviewed Android request, two aggregate samples and one journal entry."""

from datetime import datetime

import pytest

from mobopt import cli, runlog
from mobopt.android import performance
from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError
from test_reports import performance_phone

COMPILE = "cmd package compile -m speed-profile -a"
CLOSE = "am kill-all"


def apply(phone, action, *options):
    args = cli.build_parser().parse_args(["performance", "apply", action, *options])
    return cli.run_performance(phone, args)


@pytest.mark.parametrize("action", ["kill-background", "compile"])
def test_background_compile_needs_a_matching_preview(action):
    phone = performance_phone()
    with pytest.raises(OptimizerError, match="review"):
        apply(phone, action, "--confirm")
    preview = apply(phone, action).data
    assert preview["status"] == "preview"
    other = performance_phone()
    other.serial = "ANOTHER"
    token = preview["review"]
    for args in (["--confirm"], ["--confirm", "--review", token]):
        with pytest.raises(OptimizerError, match="review"):
            apply(other, action, *args)
    wrong = "compile" if action == "kill-background" else "kill-background"
    with pytest.raises(OptimizerError, match="review"):
        apply(phone, wrong, "--review", token, "--confirm")
    assert not phone.commands and not other.commands
    assert not runlog.read_journal()


@pytest.mark.parametrize(
    "action,reply,status",
    [
        ("kill-background", "", "complete"),
        ("kill-background", "Permission Denial", "refused"),
        ("kill-background", AdbError("lost connection"), "uncertain"),
        ("compile", "1/1: private.name\nSuccess", "complete"),
        ("compile", "Success\nFailure [private.name]", "partial"),
        ("compile", AdbError("adb failed (Failure [denied])"), "refused"),
        ("compile", "1/2: private.name", "uncertain"),
        ("compile", "Success", "complete"),
        ("compile", "[private.name] Success\n[other] Success", "complete"),
        ("compile", "[private.name] Success\n[other] Failure", "partial"),
        ("compile", "[private.name] Failure\n[other] Success", "partial"),
        ("compile", "[private.name] Failure", "refused"),
        ("compile", "[private.name] Success\n[other] Succ", "uncertain"),
        ("compile", "unexpected\nSuccess", "uncertain"),
        ("compile", AdbError("[private.name] Success"), "uncertain"),
        ("compile", "Error: device offline", "uncertain"),
        ("compile", "Failure [private.name]\nSuccess", "partial"),
        ("compile", AdbError("adb timed out after 3600s"), "uncertain"),
        ("compile", AdbError("disconnected after Success"), "uncertain"),
    ],
)
def test_background_compile_rechecks_and_records_once(action, reply, status):
    phone = performance_phone()
    token = apply(phone, action).data["review"]
    original = phone.shell
    command = COMPILE if action == "compile" else CLOSE

    def shell(cmd, timeout=0):
        if cmd == command:
            if cmd == COMPILE:
                assert timeout == performance.COMPILE_TIMEOUT_SECONDS
            phone.commands.append(cmd)
            phone.outputs.update(
                {
                    "cat /proc/meminfo": "MemAvailable: 1000 kB",
                    "dumpsys battery": "temperature: 380",
                    "top -b": "missing",
                }
            )
            if isinstance(reply, Exception):
                raise reply
            return reply
        return original(cmd)

    phone.shell = shell
    # Keep the original CLI spelling after a dry run, and the explicit token.
    options = ["--confirm"]
    if action == "compile":
        options.extend(["--review", token])
    result = apply(phone, action, *options)
    data = result.data
    assert data["review"] == token and data["status"] == status
    before, after = data["before"], data["after"]
    assert before["available_ram_bytes"] > after["available_ram_bytes"] == 1024000
    assert before["temperature_c"] == 30.5 and after["temperature_c"] == 38
    assert before["cpu_percent"] == 10 and after["cpu_percent"] is None
    assert before["free_bytes"] == after["free_bytes"]
    assert data["measured_change_bytes"] == 0
    assert all(datetime.fromisoformat(r["measured_at"]).tzinfo for r in (before, after))
    assert "private.name" not in str(result) and "by_cpu" not in str(result)
    with pytest.raises(OptimizerError, match="review"):
        apply(phone, action, "--confirm")
    checks = [
        "cat /proc/meminfo",
        "dumpsys battery",
        performance.TOP_COMMAND,
        "df -k /data",
    ]
    assert phone.commands == [*checks, command, *checks]
    [entry] = runlog.read_journal()
    assert entry["action"] == action and entry["outcome"] == status
    assert entry["undo"] is None and entry["recovery"] is False
    assert "private.name" not in str(entry)


def test_background_compile_disconnect_loses_all_after_readings():
    phone = performance_phone()
    apply(phone, "compile")
    original = phone.shell

    def shell(cmd, timeout=0):
        if cmd == COMPILE or COMPILE in phone.commands:
            phone.commands.append(cmd)
            raise AdbError("disconnected")
        return original(cmd)

    phone.shell = shell
    result = apply(phone, "compile", "--confirm").data
    assert result["status"] == "uncertain"
    for key in ("available_ram_bytes", "temperature_c", "cpu_percent", "free_bytes"):
        assert result["after"][key] is None
    assert result["measured_change_bytes"] is None
    assert len(runlog.read_journal()) == 1
