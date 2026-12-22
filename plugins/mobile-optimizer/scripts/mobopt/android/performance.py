"""Performance: memory and CPU report, and the optimizations that help."""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone

from mobopt import diagnostic_history
from mobopt.android import animations, health, optimization
from mobopt.android.disk import KILOBYTE, data_partition
from mobopt.android.optimization import CACHE_EFFECT, TRIM_CACHES, trim_caches
from mobopt.android.system import read_battery, read_memory
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, NUMBER, Column, Report, Table

PSS_SECTION = "Total PSS by process:"
PSS_LINE = re.compile(r"^\s+([\d,]+)K: (\S+) \(pid ")
# Two samples: the first one of `top` covers the time since boot, not now.
TOP_COMMAND = "top -b -n 2 -d 2 -m 15 -s 3 -o PID,USER,%CPU,RES,ARGS"
TOP_FIELD_COUNT = 5
TOTAL_CPU = re.compile(
    r"^ *([0-9]{1,6})%cpu(?: [^\n]*)? ([0-9]{1,6})%idle\b", re.MULTILINE
)
RES_UNITS = {"K": KILOBYTE, "M": KILOBYTE**2, "G": KILOBYTE**3}
ANIMATION_SETTINGS = animations.SETTINGS
DEFAULT_ANIMATION_SCALE = "1.0"
ALLOWED_ANIMATION_SCALES = animations.SCALES
COMPILE_TIMEOUT_SECONDS = 3600
DUMPSYS_TIMEOUT_SECONDS = 180
KILL_BACKGROUND = "kill-background"
ANIMATIONS = animations.CHANGE
COMPILE = "compile"
ACTIONS = {
    KILL_BACKGROUND: (
        "Ask Android to close cached background apps without force-stopping active "
        "services. Any extra memory is temporary. Apps may start cold next time. "
        "No undo."
    ),
    TRIM_CACHES: CACHE_EFFECT,
    ANIMATIONS: animations.EFFECT,
    animations.RESTORE: "Restore the three prior animation scales from Activity.",
    COMPILE: (
        "Ask Android to recompile apps using their usage profiles. This can take "
        "many minutes and warm the phone. Keep it connected. No undo."
    ),
}


def cpu_totals(output: str) -> tuple[int, int]:
    """Compare only complete samples from the same CPU configuration."""
    samples = TOTAL_CPU.findall(output)
    if len(samples) != 2 or samples[0][0] != samples[1][0]:
        raise OptimizerError("missing CPU sample; repeat the performance check")
    capacity, idle = map(int, samples[-1])
    if (
        not capacity
        or capacity % 100
        or idle > capacity
        or int(samples[0][1]) > capacity
    ):
        raise OptimizerError("invalid CPU totals; repeat the performance check")
    return capacity - idle, capacity


def busy_percent(busy: int, capacity: int) -> float:
    return round(100 * busy / capacity, 1)


def cpu_sample(device) -> tuple[int, int]:
    """Busy and total capacity from the second sample, without process names."""
    return cpu_totals(device.shell(TOP_COMMAND))


def parse_top_memory(meminfo_dump: str, count: int) -> list[list]:
    """Processes with the most memory, from `dumpsys meminfo`."""
    section = meminfo_dump.partition(PSS_SECTION)[2]
    rows = []
    for line in section.splitlines()[1:]:
        match = PSS_LINE.match(line)
        if not match:
            break
        pss = int(match[1].replace(",", "")) * KILOBYTE
        if pss >= 2**53:
            raise ValueError
        rows.append([match[2], pss])
    return sorted(rows, key=lambda row: row[1], reverse=True)[:count]


def parse_res(text: str) -> int:
    unit = RES_UNITS.get(text[-1:])
    return int(float(text[:-1]) * unit) if unit else int(text)


def parse_top_cpu(top_output: str, count: int) -> tuple[list[list], str]:
    """Never use a process list from the first (since boot) sample."""
    busy, capacity = cpu_totals(top_output)
    summary = f"{busy}% busy of {capacity}% ({capacity // 100} cores)"
    return cpu_processes(top_output, count, capacity), summary


def cpu_processes(top_output: str, count: int, capacity: int) -> list[list]:
    second = list(TOTAL_CPU.finditer(top_output))[-1]
    lines = iter(top_output[second.end() :].splitlines())
    for line in lines:
        if line.split()[:1] == ["PID"]:
            break
    rows = []
    for line in lines:
        fields = line.split(None, TOP_FIELD_COUNT - 1)
        if not fields or not fields[0].isdigit():
            continue
        if len(fields) != TOP_FIELD_COUNT:
            raise ValueError
        name = fields[4].split()[0]
        if name == "top":
            continue
        fraction = float(fields[2])
        memory = parse_res(fields[3])
        if not 0 <= fraction <= capacity or not 0 <= memory < 2**53:
            raise ValueError
        rows.append([name, fields[1], fraction, memory])
    return sorted(rows, key=lambda row: row[2], reverse=True)[:count]


def optional(read, default=None):
    """A denied or malformed source must not hide independent measurements."""
    try:
        return read()
    except (OptimizerError, OSError, ValueError, OverflowError):
        return default


def load_average(device) -> list[float] | None:
    values = [float(raw) for raw in device.shell("cat /proc/loadavg").split()[:3]]
    if len(values) == 3 and all(math.isfinite(v) and v >= 0 for v in values):
        return values
    return None


def report(device, top: int = 5, *, redact_processes: bool = False) -> Report:
    if type(top) is not int or top < 1:
        raise OptimizerError("choose a positive number of processes")
    measured_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    memory = optional(lambda: read_memory(device), {})
    total, free = optional(lambda: data_partition(device), (None, None))
    if not total or total >= 2**53:
        total, free = None, None
    temperature = health.temperature_check(optional(lambda: read_battery(device), {}))
    load = optional(lambda: load_average(device))
    scales = {
        key: DEFAULT_ANIMATION_SCALE if value == "null" else value
        for key, value in animations.read(device).items()
    }

    # Include room for top itself. Keep both CPU measures on the same interval.
    command = TOP_COMMAND.replace("-m 15", f"-m {max(15, top + 1)}")
    output = optional(lambda: device.shell(command), "")
    totals = optional(lambda: cpu_totals(output))
    percent = busy_percent(*totals) if totals else None
    cores = totals[1] // 100 if totals else None
    cpu_rows = (
        optional(lambda: cpu_processes(output, top, totals[1]), []) if totals else []
    )
    memory_rows = optional(
        lambda: parse_top_memory(
            device.shell("dumpsys meminfo", timeout=DUMPSYS_TIMEOUT_SECONDS), top
        ),
        [],
    )
    if redact_processes:
        memory_rows = [[f"#{i}", size] for i, (_, size) in enumerate(memory_rows, 1)]
        cpu_rows = [
            [f"#{i}", "-", cpu, size] for i, (_, _, cpu, size) in enumerate(cpu_rows, 1)
        ]

    data = dict(
        measured_at=measured_at,
        top=top,
        total_ram_bytes=memory.get("MemTotal"),
        available_ram_bytes=memory.get("MemAvailable"),
        swap_total_bytes=memory.get("SwapTotal"),
        swap_free_bytes=memory.get("SwapFree"),
        total_bytes=total,
        free_bytes=free,
        temperature_c=temperature.value,
        cpu_percent=percent,
        cores=cores,
        sample_seconds=2,
        load=load,
        animations=scales,
        by_memory=[dict(name=name, pss_bytes=size) for name, size in memory_rows]
        or None,
        by_cpu=[
            dict(name=name, user=user, core_percent=cpu, resident_bytes=size)
            for name, user, cpu, size in cpu_rows
        ]
        or None,
        hot=temperature.status == health.WARNING,
        low_storage=bool(
            total and health.storage_check(total, free).status == health.WARNING
        ),
    )
    if not redact_processes:
        data["serial"] = device.serial
    result = Report("Performance report", data=data)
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
                    data["total_ram_bytes"],
                    data["available_ram_bytes"],
                    data["swap_total_bytes"],
                    data["swap_free_bytes"],
                ]
            ],
        ),
        Table(
            f"Top {top} by memory",
            [Column("Process"), Column("Memory", BYTES)],
            memory_rows or [["Unavailable", None]],
        ),
        Table(
            f"Top {top} by CPU (100% = one core)",
            [
                Column("Process"),
                Column("User"),
                Column("CPU %", NUMBER),
                Column("Memory", BYTES),
            ],
            cpu_rows or [["Unavailable", None, None, None]],
        ),
        Table(
            "Animation scales",
            [Column("Setting"), Column("Value", NUMBER)],
            list(scales.items()),
        ),
    ]
    result.notes += [
        f"Measured at {measured_at}.",
        f"CPU now: {percent}% of total capacity ({cores} cores)."
        if totals
        else "CPU now: unavailable.",
        "Load average (1, 5, 15 minutes): "
        + (", ".join(map(str, load)) if load else "unavailable")
        + ".",
        f"Battery temperature: {temperature.display}.",
        "CPU is a two-second sample. Repeat during the slowdown and at idle before interpreting a spike. One sample cannot establish a cause.",
    ]
    if data["hot"]:
        result.notes.append(
            "The battery is warm. Let the phone cool and compare readings."
        )
    if data["low_storage"]:
        result.notes.append("Storage is low. Review the largest files.")
    if not diagnostic_history.save(device.serial, "performance", data):
        result.notes.append("Diagnostic history could not be saved.")
    return result


def aggregate_sample(device):
    """Repeat the measured checks without retrieving detailed memory rankings."""
    measured_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    memory = optional(lambda: read_memory(device), {})
    temperature = health.temperature_check(optional(lambda: read_battery(device), {}))
    totals = optional(lambda: cpu_sample(device))
    return dict(
        measured_at=measured_at,
        available_ram_bytes=memory.get("MemAvailable"),
        temperature_c=temperature.value,
        cpu_percent=busy_percent(*totals) if totals else None,
        cores=totals[1] // 100 if totals else None,
        sample_seconds=2,
        free_bytes=optimization.free_space(device),
    )


def run_action(device, action):
    """An acknowledgement is not a count of apps changed."""
    acknowledged = False
    try:
        if action == KILL_BACKGROUND:
            output = device.shell("am kill-all").strip()
            acknowledged = output in ("", "Success")
        elif action == COMPILE:
            output = device.shell(
                "cmd package compile -m speed-profile -a",
                timeout=COMPILE_TIMEOUT_SECONDS,
            ).strip()
            # ART reports one line per package on newer Android versions.
            # Accept only an intact response from a successful shell call.
            lines = output.splitlines()
            if any(line.startswith("[") for line in lines):
                statuses = set()
                for line in lines:
                    match = re.fullmatch(r"\[[^\]\s]+\]\s+(Success|Failure)", line)
                    if not match:
                        return "uncertain"
                    statuses.add(match[1])
                if len(statuses) > 1:
                    return "partial"
                return "complete" if "Success" in statuses else "refused"
            acknowledged = lines[-1:] == ["Success"] and all(
                re.fullmatch(r"\d+/\d+: \S+", line) for line in lines[:-1]
            )
        else:
            raise ValueError("unsupported performance action")
    except (OptimizerError, OSError) as exc:
        # A non-zero exit can carry Android's refusal or partial result.
        output = str(exc)
    if re.search(r"timed out|disconnected|device offline", output, re.I):
        return "uncertain"
    if re.search(r"permission deni|securityexception|refused", output, re.I):
        return "refused"
    if re.search(r"\bFailure|\bFailed to compile|^Error:", output, re.I | re.M):
        if action == COMPILE and re.search(
            r"^Success$|Failed to compile packages", output, re.M
        ):
            return "partial"
        return "refused"
    return "complete" if acknowledged else "uncertain"


def reviewed_action(device, action, confirm, review):
    data = optimization.review_action(
        device, action, confirm, review, allow_latest=True
    )
    result = Report(f"Performance action: {action}", data=data)
    result.notes.append(ACTIONS[action])
    if not confirm:
        result.notes.append(
            f"Nothing was changed. After approval, repeat with --review {data['review']} --confirm."
        )
        return result

    before = aggregate_sample(device)
    status = run_action(device, action)
    after = aggregate_sample(device)
    optimization.record(device, data, status, before, after)
    add_comparison(result, before, after)
    if action == COMPILE and status != "partial":
        result.notes.append(
            {
                "complete": "Android finished the request. It may have skipped some apps.",
                "refused": "Android could not complete compilation.",
                "uncertain": "Compilation unconfirmed. Some apps may already be optimized. Do not repeat just to check.",
            }[status]
        )
        return result
    result.notes.append(
        {
            "complete": "Android completed the request.",
            "refused": "Android refused the request.",
            "partial": "Android reported compilation failures. Some apps may have changed.",
            "uncertain": "Completion unconfirmed. Check the phone before retrying.",
        }[status]
    )
    return result


def add_comparison(result, before, after):
    result.tables.append(
        Table(
            "Observed readings",
            [
                Column("Sample"),
                Column("Time"),
                Column("Available RAM", BYTES),
                Column("Overall CPU %", NUMBER),
                Column("Cores", NUMBER),
                Column("Battery °C", NUMBER),
                Column("Free space", BYTES),
            ],
            [
                [
                    label,
                    row["measured_at"],
                    row["available_ram_bytes"],
                    row["cpu_percent"],
                    row["cores"],
                    row["temperature_c"],
                    row["free_bytes"],
                ]
                for label, row in (("Before", before), ("After", after))
            ],
        )
    )
    result.notes.append(
        "CPU samples cover two seconds. A dash means unavailable. Differences alone cannot establish a cause."
    )


def apply(
    device, action: str, scale: str | None, confirm: bool, review=None, record=None
) -> Report:
    if action in (ANIMATIONS, animations.RESTORE):
        result = animations.apply(
            device, action, scale, record, confirm, review, aggregate_sample
        )
        if confirm:
            add_comparison(result, result.data["before"], result.data["after"])
        return result
    if record is not None:
        raise OptimizerError("use --record only with restore-animations")
    if action == TRIM_CACHES:
        return trim_caches(device, confirm, review)
    if action in (KILL_BACKGROUND, COMPILE):
        return reviewed_action(device, action, confirm, review)
    raise OptimizerError("choose a supported performance action")
