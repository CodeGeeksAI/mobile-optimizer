"""Simulated Android settings with distinct values and an absent key."""

import json

import pytest

from mobopt import activity, cli, runlog
from mobopt.android import animations, performance
from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError
from test_reports import performance_phone

START = dict(zip(animations.SETTINGS, ("1.5", "null", "0.5")))


def phone_for_test(fail=None):
    phone = performance_phone()
    phone.values = START.copy()
    original = phone.shell

    def shell(command, **kwargs):
        if command.startswith("settings get"):
            phone.commands.append(command)
            if fail == "offline" and phone.sent("settings put"):
                raise AdbError("disconnected")
            return "\n".join(phone.values.values()) + "\n"
        if command.startswith(("settings put", "settings delete")):
            phone.commands.append(command)
            _, verb, _, key, *args = command.split()
            assert key in START
            if key == fail:
                raise AdbError("Permission Denial")
            phone.values[key] = "null" if verb == "delete" else args[0]
            return ""
        return original(command, **kwargs)

    phone.shell = shell
    return phone


def apply(phone, *args, scale="0", record=None):
    change = ["animations", "--scale", scale]
    if record:
        change = ["restore-animations", "--record", record]
    parsed = cli.build_parser().parse_args(["performance", "apply", *change, *args])
    return cli.run_performance(phone, parsed).data


def entries(phone):
    return activity.report(phone.serial).data["entries"]


@pytest.mark.parametrize("scale", animations.SCALES)
def test_animation_change_and_exact_restoration(scale):
    phone = phone_for_test()
    first = apply(phone, scale=scale)
    assert first["current"] == START and first["target"] == dict.fromkeys(START, scale)
    assert not phone.sent("settings put") and not runlog.read_journal()
    result = apply(phone, "--confirm", scale=scale)
    assert result["status"] == "complete"
    assert result["before"]["animations"] == START
    assert result["after"]["animations"] == first["target"] == phone.values
    assert result["history_saved"]
    assert phone.commands.count(performance.TOP_COMMAND) == 2
    [change] = runlog.read_journal()
    assert change["animation"]["previous"] == START and change["undo"] is None
    record = entries(phone)[0]["animation_restore"]
    restore = apply(phone, record=record)
    assert restore["target"] == START and phone.values == first["target"]
    assert restore["review"] != first["review"]
    done = apply(phone, "--review", restore["review"], "--confirm", record=record)
    assert done["status"] == "complete" and phone.values == START
    assert phone.sent("settings delete") == [
        "settings delete global transition_animation_scale"
    ]
    restored, original = entries(phone)
    assert (
        restored["action"] == "restore-animations" and restored["status"] == "complete"
    )
    assert restored["observed"] == START and restored["current"] == first["target"]
    assert not original["recovery"] and "animation_restore" not in original
    with pytest.raises(OptimizerError):
        apply(phone, "--confirm", record=record)


@pytest.mark.parametrize(
    "failure,status",
    [
        (animations.SETTINGS[0], "refused"),
        (animations.SETTINGS[1], "partial"),
        ("offline", "uncertain"),
    ],
)
def test_animation_observed_status(failure, status):
    phone = phone_for_test(failure)
    apply(phone)
    data = apply(phone, "--confirm")
    assert data["status"] == status
    [entry] = entries(phone)
    assert entry["outcome"] == status
    assert entry["recovery"] == (status == "partial")
    if status == "partial":
        apply(phone, record=entry["animation_restore"])
        apply(phone, "--confirm", record=entry["animation_restore"])
        assert phone.values == START


def test_animation_review_binds_scale_phone_and_observed_settings():
    phone = phone_for_test()
    with pytest.raises(OptimizerError):
        apply(phone, "--confirm")
    preview = apply(phone)
    with pytest.raises(OptimizerError):
        apply(phone, "--review", preview["review"], "--confirm", scale="1.0")
    assert not phone.sent("settings put")
    apply(phone)
    apply(phone, "--confirm")
    record = entries(phone)[0]["animation_restore"]
    restore = apply(phone, record=record)
    other = phone_for_test()
    other.serial = "ANOTHER"
    other.values = phone.values.copy()
    with pytest.raises(OptimizerError):
        apply(other, "--confirm", "--review", restore["review"], record=record)
    assert not other.sent("settings put")
    phone.values[animations.SETTINGS[1]] = "2"
    phone.commands.clear()
    with pytest.raises(OptimizerError, match="changed"):
        apply(phone, "--confirm", "--review", restore["review"], record=record)
    with pytest.raises(OptimizerError, match="changed"):
        apply(phone, record=record)
    assert not phone.sent("settings put") and not phone.sent("settings delete")


def test_animation_malformed_values_and_tampered_receipt_never_written():
    phone = phone_for_test()
    key = animations.SETTINGS[1]
    phone.values[key] = "1.0; echo injected"
    with pytest.raises(OptimizerError):
        apply(phone)
    phone.values[key] = "0.25"
    apply(phone)
    apply(phone, "--confirm")
    record = entries(phone)[0]["animation_restore"]
    [entry] = runlog.read_journal()
    entry["undo"] = "never run this"
    entry["animation"]["previous"][key] = "1.0"
    journal = runlog.durable_directory(phone.serial) / runlog.JOURNAL_NAME
    journal.write_text(json.dumps(entry))
    assert "animation_restore" not in entries(phone)[0]
    with pytest.raises(OptimizerError):
        apply(phone, record=record)
    assert all("never run" not in command for command in phone.commands)


def test_animation_noop_preserves_earlier_recovery_and_does_not_repeat_writes():
    phone = phone_for_test()
    apply(phone)
    apply(phone, "--confirm")
    record = entries(phone)[0]["animation_restore"]
    phone.commands.clear()
    apply(phone)
    apply(phone, "--confirm")
    assert not phone.sent("settings put")
    assert entries(phone)[1]["animation_restore"] == record


def test_animation_intervening_edit_during_restore_stops_remaining_writes():
    phone = phone_for_test()
    apply(phone)
    apply(phone, "--confirm")
    record = entries(phone)[0]["animation_restore"]
    apply(phone, record=record)
    original = phone.shell
    phone.commands.clear()

    def edit_after_first_write(command, **kwargs):
        result = original(command, **kwargs)
        if command.startswith("settings put global window_animation_scale"):
            phone.values["transition_animation_scale"] = "2.0"
        return result

    phone.shell = edit_after_first_write
    data = apply(phone, "--confirm", record=record)
    assert data["status"] == "uncertain"
    assert phone.values["transition_animation_scale"] == "2.0"
    assert not phone.sent("settings delete") and len(phone.sent("settings put")) == 1
    assert not any(row["recovery"] for row in entries(phone))
