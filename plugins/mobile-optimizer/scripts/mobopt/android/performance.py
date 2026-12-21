"""Performance: memory and CPU report, and the optimizations that help."""

from __future__ import annotations

import re

from mobopt import runlog
from mobopt.android.disk import KILOBYTE, trim_app_caches
from mobopt.android.system import read_battery, read_settings
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, NUMBER, Column, Report, Table, human_size

MEMINFO_LINE = re.compile(r"^(\w+):\s+(\d+) kB$", re.MULTILINE)
PSS_SECTION = "Total PSS by process:"
PSS_LINE = re.compile(r"^\s+([\d,]+)K: (\S+) \(pid ")
# Two samples: the first one of `top` covers the time since boot, not now.
TOP_COMMAND = "top -b -n 2 -d 2 -m 15 -s 3 -o PID,USER,%CPU,RES,ARGS"
TOP_FIELD_COUNT = 5
TOTAL_CPU = re.compile(r"^(\d+)%cpu .*?(\d+)%idle", re.MULTILINE)
RES_UNITS = {"K": KILOBYTE, "M": KILOBYTE**2, "G": KILOBYTE**3}
ANIMATION_SETTINGS = [
    "window_animation_scale",
    "transition_animation_scale",
    "animator_duration_scale",
]
DEFAULT_ANIMATION_SCALE = "1.0"
ALLOWED_ANIMATION_SCALES = ("0", "0.5", "1.0")
COMPILE_TIMEOUT_SECONDS = 3600
DUMPSYS_TIMEOUT_SECONDS = 180
KILL_BACKGROUND = "kill-background"
TRIM_CACHES = "trim-caches"
ANIMATIONS = "animations"
COMPILE = "compile"
ACTIONS = {
    KILL_BACKGROUND: (
        "Close cached background apps. Frees memory now; Android refills it over "
        "time. Apps with an active service or a notification keep running."
    ),
    TRIM_CACHES: (
        "Drop the cache of every app. Frees storage; apps rebuild what they need."
    ),
    ANIMATIONS: (
        "Set the three system animation scales. 0.5 halves animation time, "
        "0 turns animations off, 1.0 is the default."
    ),
    COMPILE: (
        "Recompile every app from its usage profile. Can take many minutes; "
        "helps only when Android has not already done it while charging."
    ),
}


def read_memory(device) -> dict[str, int]:
    """/proc/meminfo in bytes."""
    values = MEMINFO_LINE.findall(device.shell("cat /proc/meminfo"))
    return {name: int(kilobytes) * KILOBYTE for name, kilobytes in values}


def cpu_sample(device) -> tuple[int, int]:
    """Busy and total capacity from the second sample, without process names."""
    samples = TOTAL_CPU.findall(device.shell(TOP_COMMAND))
    if len(samples) != 2:
        raise OptimizerError("missing CPU sample; repeat the performance check")
    capacity, idle = map(int, samples[-1])
    if not capacity or idle > capacity:
        raise OptimizerError("invalid CPU totals; repeat the performance check")
    return capacity - idle, capacity


def parse_top_memory(meminfo_dump: str, count: int) -> list[list]:
    """Processes with the most memory, from `dumpsys meminfo`."""
    section = meminfo_dump.split(PSS_SECTION, 1)[-1]
    rows = []
    for line in section.splitlines()[1:]:
        match = PSS_LINE.match(line)
        if not match:
            break
        rows.append([match[2], int(match[1].replace(",", "")) * KILOBYTE])
    return rows[:count]


def parse_res(text: str) -> int:
    unit = RES_UNITS.get(text[-1:])
    return int(float(text[:-1]) * unit) if unit else int(text)


def parse_top_cpu(top_output: str, count: int) -> tuple[list[list], str]:
    """Processes using the most CPU in the last sample, and the total load."""
    lines = top_output.splitlines()
    header = max(
        index for index, line in enumerate(lines) if line.split()[:1] == ["PID"]
    )
    rows = []
    for line in lines[header + 1 :]:
        fields = line.split(None, TOP_FIELD_COUNT - 1)
        if len(fields) < TOP_FIELD_COUNT or fields[4].startswith("top "):
            continue
        rows.append(
            [fields[4].split()[0], fields[1], float(fields[2]), parse_res(fields[3])]
        )
    totals = TOTAL_CPU.findall(top_output)
    if not totals:
        raise OptimizerError("unexpected `top` output: no CPU summary line")
    capacity, idle = (int(value) for value in totals[-1])
    summary = f"{capacity - idle}% busy of {capacity}% ({capacity // 100} cores)"
    return rows[:count], summary


def animation_scales(device) -> dict[str, str]:
    settings = read_settings(device, "global", ANIMATION_SETTINGS)
    return {name: value or DEFAULT_ANIMATION_SCALE for name, value in settings.items()}


def report(device, top: int) -> Report:
    memory = read_memory(device)
    cpu_rows, cpu_summary = parse_top_cpu(device.shell(TOP_COMMAND), top)
    memory_rows = parse_top_memory(
        device.shell("dumpsys meminfo", timeout=DUMPSYS_TIMEOUT_SECONDS), top
    )
    temperature = int(read_battery(device).get("temperature", "0")) / 10
    result = Report("Performance report")
    result.tables = [
        Table(
            "Memory",
            [
                Column("RAM total", BYTES),
                Column("RAM available", BYTES),
                Column("Swap total", BYTES),
                Column("Swap free", BYTES),
            ],
            [
                [
                    memory["MemTotal"],
                    memory["MemAvailable"],
                    memory["SwapTotal"],
                    memory["SwapFree"],
                ]
            ],
        ),
        Table(
            f"Top {top} by memory",
            [Column("Process"), Column("Memory", BYTES)],
            memory_rows,
        ),
        Table(
            f"Top {top} by CPU (100% = one core)",
            [
                Column("Process"),
                Column("User"),
                Column("CPU %", NUMBER),
                Column("Memory", BYTES),
            ],
            cpu_rows,
        ),
        Table(
            "Animation scales",
            [Column("Setting"), Column("Value", NUMBER)],
            list(animation_scales(device).items()),
        ),
    ]
    result.notes += [
        f"CPU now: {cpu_summary}.",
        f"Load average: {device.shell('cat /proc/loadavg').strip()}.",
        f"Battery temperature: {temperature:.1f} C.",
        "CPU is a two-second sample; run again before drawing conclusions.",
    ]
    return result


def set_animations(device, scale: str) -> str:
    if scale not in ALLOWED_ANIMATION_SCALES:
        allowed = ", ".join(ALLOWED_ANIMATION_SCALES)
        raise OptimizerError(f"animation scale must be one of: {allowed}")
    previous = animation_scales(device)
    device.shell(
        "; ".join(f"settings put global {name} {scale}" for name in ANIMATION_SETTINGS)
    )
    undo = "; ".join(
        f"settings put global {name} {value}" for name, value in previous.items()
    )
    runlog.record(
        device.serial,
        ANIMATIONS,
        f"animation scales set to {scale}, were {previous}",
        f'adb shell "{undo}"',
    )
    return f"Animation scales set to {scale}."


def kill_background(device) -> str:
    before = read_memory(device)["MemAvailable"]
    device.shell("am kill-all")
    gained = read_memory(device)["MemAvailable"] - before
    runlog.record(device.serial, KILL_BACKGROUND, "closed cached background apps", None)
    return f"Background apps closed; available memory changed by {human_size(gained)}."


def trim_caches(device) -> str:
    freed = trim_app_caches(device)
    runlog.record(
        device.serial, TRIM_CACHES, f"app caches dropped, {freed} bytes", None
    )
    return f"App caches dropped; {human_size(freed)} of storage freed."


def compile_apps(device) -> str:
    output = device.shell(
        "cmd package compile -m speed-profile -a", timeout=COMPILE_TIMEOUT_SECONDS
    )
    succeeded = output.count("Success")
    runlog.record(device.serial, COMPILE, f"{succeeded} apps recompiled", None)
    return f"{succeeded} apps recompiled from their usage profile."


def apply(device, action: str, scale: str, confirm: bool) -> Report:
    result = Report(f"Performance action: {action}")
    result.notes.append(ACTIONS[action])
    if not confirm:
        result.notes.append(
            "Nothing was changed. Run the same command with --confirm to apply."
        )
        return result
    if action == ANIMATIONS:
        outcome = set_animations(device, scale)
    elif action == KILL_BACKGROUND:
        outcome = kill_background(device)
    elif action == TRIM_CACHES:
        outcome = trim_caches(device)
    else:
        outcome = compile_apps(device)
    result.notes.append(outcome)
    return result
