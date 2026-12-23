"""Both hosts and routes share one device-bound cache operation."""

import pytest

from fakes import FakePhone
from mobopt import cli, runlog
from mobopt.android import cleanup
from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError


def command(device, args):
    parsed = cli.build_parser().parse_args(args)
    return cli.DEVICE_COMMANDS[parsed.command](device, parsed).data


performance = ["performance", "apply", "trim-caches"]


def cleanup_route(device):
    device.outputs.update({"getprop": "samsung", "find /sdcard/ -mindepth": ""})
    plan = cleanup.plan(device)
    path = cleanup.managed_plan_path(device.serial, plan.data["plan_id"])
    return ["cleanup", "apply", "--plan", path, "--group", "app-caches"]


@pytest.mark.parametrize("from_cleanup", [False, True])
@pytest.mark.parametrize(
    "reply,status,after,change",
    [
        ("", "complete", 20, 0),
        ("Success", "complete", 19, -1024),
        ("", "complete", 25, 5120),
        ("Failure [denied]", "refused", 20, 0),
        ("disconnected", "uncertain", None, None),
    ],
)
def test_cache_trim(from_cleanup, reply, status, after, change, monkeypatch):
    phone = FakePhone(outputs={"dumpsys diskstats": ""})
    route = cleanup_route(phone) if from_cleanup else performance
    preview = command(phone, route)
    assert preview["status"] == "preview"
    assert preview["estimate_bytes"] is None
    assert not phone.sent("pm ") and not runlog.read_journal()
    apply = ["--confirm", "--review", preview["review"]]
    other = FakePhone()
    other.serial = "OTHER"
    with pytest.raises(OptimizerError):
        command(other, route + apply)
    assert not other.commands
    readings = iter([20, after])

    def shell(cmd, timeout=0):
        phone.commands.append(cmd)
        if cmd == "df -k /data":
            free = next(readings)
            return f"/dev/test 100 80 {free} 80% /data"
        assert cmd == "pm trim-caches 999G"
        if reply == "disconnected":
            raise AdbError("lost phone")
        return reply

    monkeypatch.setattr(phone, "shell", shell)
    result = command(phone, route + apply)
    assert result["status"] == status
    assert result["measured_change_bytes"] == change
    assert result["before"]["free_bytes"] == 20 * 1024
    with pytest.raises(OptimizerError, match="review"):
        command(phone, performance + apply)
    assert phone.sent("pm ") == ["pm trim-caches 999G"]
    [entry] = runlog.read_journal()
    assert entry["action"] == "trim-caches" and entry["undo"] is None
    assert entry["outcome"] == status and entry["recovery"] is False
    assert entry.get("measured_change_bytes") == change
    assert "selected_bytes" not in entry


def test_cache_scope_is_one_approval_and_never_uses_estimated_bytes():
    phone = FakePhone(outputs={"df -k /data": "denied", "pm trim-caches": ""})
    route = cleanup_route(phone)
    for args in [route, performance, route + ["--group", "app-caches"]]:
        with pytest.raises(OptimizerError, match="review"):
            command(phone, args + ["--confirm"])
    preview = command(phone, performance)
    assert preview["estimate_bytes"] > 0
    assert not phone.sent("pm ")
    result = command(phone, route + ["--confirm", "--review", preview["review"]])
    assert result["measured_change_bytes"] is None
    [entry] = runlog.read_journal()
    assert "measured_change_bytes" not in entry
