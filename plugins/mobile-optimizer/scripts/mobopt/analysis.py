"""One deliberate phone analysis. Only the local desktop receives private rows."""

from __future__ import annotations

import os
import threading
from contextlib import contextmanager

from mobopt import file_scan, findings, runlog, sessions, space_plan
from mobopt.android import apps, cleanup, disk, health, performance, storage
from mobopt.android.files import SHARED_STORAGE, scan_files
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table, human_size, to_json, to_markdown

CHECKS = ("health", "storage", "cleanup", "apps", "performance")
READ_ERRORS = (OptimizerError, OSError, ValueError, OverflowError)


def arguments(commands):
    parser = commands.add_parser("analyze", help="read a local phone summary")
    parser.add_argument("--stream", action="store_true", help="private desktop events")
    parser.add_argument("--cancel-on-eof", action="store_true")


@contextmanager
def coordinate(args):
    """Keep an analysis out of an approved operation, even across CLI processes."""
    analyzing = args.command == "analyze" or (
        args.command == "space" and args.step == "scan"
    )
    changing = getattr(args, "confirm", False) and args.command in {
        "cleanup",
        "apps",
        "performance",
        "transfer",
        "delete",
        "trash",
        "offload",
        "security",
        "dns",
        "space",
    }
    if not analyzing and not changing:
        yield
        return
    home = runlog.base_home()
    try:
        home.mkdir(mode=0o700, parents=True, exist_ok=True)
        handle = (home / ".analysis.lock").open("a+b")
    except OSError as exc:
        raise OptimizerError("check access to local storage and retry") from exc
    with handle:
        try:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                mode = fcntl.LOCK_EX if analyzing else fcntl.LOCK_SH
                fcntl.flock(handle, mode | fcntl.LOCK_NB)
        except OSError as exc:
            raise OptimizerError(
                "wait for the active operation or stop analysis first"
            ) from exc
        yield


def aggregate(check, data):
    if check == "health":
        return {
            key: data[key]
            for key in ("temperature_c", "available_ram_bytes", "battery_condition")
        }
    if check == "storage":
        return dict(
            free_bytes=data["free_bytes"],
            files=data["files"]["count"],
            coverage=data["files"]["status"],
        )
    if check == "cleanup":
        return dict(
            coverage=data["coverage"], groups=data["groups"], plan_id=data["plan_id"]
        )
    if check == "apps":
        return dict(
            count=len(data["apps"]),
            unknown_usage=sum(app["idle_days"] is None for app in data["apps"]),
        )
    return {
        key: data[key]
        for key in ("available_ram_bytes", "cpu_percent", "temperature_c")
    }


def describe(check, summary):
    if not summary:
        return "Unavailable"
    if check == "health":
        temperature = summary["temperature_c"]["value"]
        return (
            f"{temperature} °C"
            if temperature is not None
            else "Temperature unavailable"
        )
    if check == "storage":
        return human_size(summary["free_bytes"]) + " free"
    if check == "cleanup":
        return f"{len(summary['groups'])} groups checked"
    if check == "apps":
        return f"{summary['count']} apps"
    cpu = summary["cpu_percent"]
    return f"{cpu}% CPU" if cpu is not None else "CPU unavailable"


def run(device, emit=None) -> Report:
    reports = {}
    summaries = {}
    rows = []
    scan = ([], "unavailable")
    stats = disk.DiskStats({}, {})
    for check in CHECKS:
        if sessions.stopping():
            raise OptimizerError(sessions.LOCKED)
        try:
            if check == "health":
                report = health.health_report(device, summary=True)
            elif check == "storage":
                stats = disk.shared_disk(device)
                scan = scan_files(device, SHARED_STORAGE)
                report = storage.storage_report(
                    device, SHARED_STORAGE, 20, scan=scan, categories=stats.categories
                )
            elif check == "cleanup":
                report = cleanup.plan(device, scan=scan, categories=stats.categories)
            elif check == "apps":
                report = apps.list_apps(device, sizes=stats.packages)
            else:
                report = performance.report(device, 5)
        except READ_ERRORS:
            # Never include raw adb errors, paths or package names in a summary.
            data = summary = None
        else:
            data = reports[check] = report.data
            summary = aggregate(check, data)
            summary["measured_at"] = data["measured_at"]
        if emit:
            emit(check, data)
        summaries[check] = summary
        rows.append(
            [
                check.capitalize(),
                describe(check, summary),
                summary.get("coverage", "Read") if summary else "Failed",
            ]
        )
    try:
        plan_id = space_plan.measure(
            device,
            scan=scan,
            cleanup_data=reports.get("cleanup", {}),
            inventory=reports.get("apps", {}).get("apps", []),
        )
    except READ_ERRORS:
        plan_id = None
    ranked = findings.rank(reports)
    result = Report(
        "Phone analysis",
        data={"checks": summaries, "space_plan_id": plan_id, "findings": ranked},
    )
    if ranked:
        result.tables.append(findings.leading(ranked))
    if len(ranked) > 3:
        result.notes.append("Use --json analyze to see all findings in data.findings.")
    result.tables.append(
        Table(
            "Readings", [Column("Check"), Column("Finding"), Column("Coverage")], rows
        )
    )
    result.notes.append(
        "Incomplete readings stay unavailable. No action was selected or approved."
    )
    if plan_id:
        result.notes.append(f"Space plan ID: {plan_id}")
    return result


def execute(args, select_device):
    if args.stream != args.cancel_on_eof or (args.stream and not args.json):
        raise OptimizerError(
            "use --json with --stream and --cancel-on-eof for the desktop"
        )
    try:
        if args.stream:
            threading.Thread(target=file_scan.cancel_on_eof, daemon=True).start()
        device = select_device(args.serial)
        result = run(device, file_scan.event if args.stream else None)
        if args.stream:
            file_scan.event(
                "final",
                {
                    "serial": device.serial,
                    "space": result.data["space_plan_id"],
                    "findings": result.data["findings"],
                },
            )
        else:
            print(to_json(result) if args.json else to_markdown(result))
    except KeyboardInterrupt:
        return 130
    return 0
