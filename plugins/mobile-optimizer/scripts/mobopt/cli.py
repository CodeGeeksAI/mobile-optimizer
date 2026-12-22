"""Command line of mobile-optimizer.

Every command prints one report. Commands that change the phone do nothing
unless --confirm is given; without it they print what they would do.
"""

from __future__ import annotations

import argparse
import sys

from mobopt import (
    activity,
    assistant,
    combined,
    conversations,
    file_scan,
    preview,
    runlog,
    selection,
    sessions,
    storage_history,
)
from mobopt import deletion, transfer, trash_management
from mobopt.android import (
    ad_check,
    apps,
    aura,
    cleanup,
    dns,
    health,
    offload,
    performance,
    security,
    security_removal,
    storage,
    storage_suggestions,
)
from mobopt.android.adb import AdbError, require_usb, select_device
from mobopt.android.doctor import doctor
from mobopt.android.files import SHARED_STORAGE
from mobopt.android.setup import SetupError, setup_adb
from mobopt.errors import OptimizerError
from mobopt.profiles import add_profiles, profile_report, saved_profiles
from mobopt.render import Column, Report, Table, to_json, to_markdown

CONFIRM_HELP = "apply the change; without this flag nothing is changed"
DEFAULT_TOP_FILES = 20
DEFAULT_TOP_PROCESSES = 5
DEFAULT_SHOW_LIMIT = 50


def journal_report() -> Report:
    report = Report("Change journal")
    report.tables.append(
        Table(
            "Changes applied by mobile-optimizer",
            [
                Column("Time"),
                Column("Device"),
                Column("Action"),
                Column("Detail"),
                Column("Undo"),
            ],
            [
                [
                    entry["time"],
                    entry["serial"],
                    entry["action"],
                    entry["detail"],
                    entry["undo"] or "cannot be undone",
                ]
                for entry in runlog.read_journal()
            ],
        )
    )
    report.notes.append(f"Journal folder: {runlog.journal_home()}")
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mobile_optimizer.py", description=__doc__)
    parser.add_argument("--serial", help="device to use when several are attached")
    parser.add_argument("--json", action="store_true", help="print JSON, not Markdown")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("doctor", help="check adb and the connection to the phone")

    setup_parser = commands.add_parser("setup", help="install local prerequisites")
    setup_steps = setup_parser.add_subparsers(dest="step", required=True)
    setup_adb_parser = setup_steps.add_parser(
        "adb", help="install Platform-Tools on macOS"
    )
    setup_adb_parser.add_argument(
        "--confirm",
        action="store_true",
        help="accept the Android SDK terms and install",
    )

    profiles_parser = commands.add_parser("profiles", help="list or name saved phones")
    profiles_parser.add_argument("--name", help="local display name for --serial")
    profiles_parser.add_argument("--confirm", action="store_true", help=CONFIRM_HELP)

    assistant.arguments(commands)
    sessions.arguments(commands)
    conversations.arguments(commands)
    file_scan.arguments(commands)
    transfer.arguments(commands)
    deletion.arguments(commands)
    trash_management.arguments(commands)

    storage_parser = commands.add_parser("storage", help="report where the space went")
    storage_parser.add_argument("--top", type=int, default=DEFAULT_TOP_FILES)
    storage_parser.add_argument("--root", default=SHARED_STORAGE)
    storage_mode = storage_parser.add_mutually_exclusive_group()
    storage_mode.add_argument(
        "--suggestions", action="store_true", help="measure browse-only storage groups"
    )
    storage_mode.add_argument(
        "--save", action="store_true", help="save a dated report locally"
    )
    storage_mode.add_argument(
        "--saved", action="store_true", help="open the latest report without adb"
    )

    cleanup_parser = commands.add_parser("cleanup", help="find and delete junk")
    cleanup_steps = cleanup_parser.add_subparsers(dest="step", required=True)
    cleanup_steps.add_parser("plan", help="list what can be deleted, by group")
    show_parser = cleanup_steps.add_parser("show", help="list the items of one group")
    show_parser.add_argument("--plan", required=True)
    show_parser.add_argument("--group", required=True)
    show_parser.add_argument("--limit", type=int, default=DEFAULT_SHOW_LIMIT)
    apply_parser = cleanup_steps.add_parser("apply", help="delete the chosen groups")
    apply_parser.add_argument("--plan", required=True)
    apply_parser.add_argument("--group", action="append", required=True)
    apply_parser.add_argument(
        "--allow-media",
        action="store_true",
        help="allow groups that hold photos, videos or audio",
    )
    apply_parser.add_argument("--confirm", action="store_true", help=CONFIRM_HELP)

    performance_parser = commands.add_parser("performance", help="memory and CPU")
    performance_steps = performance_parser.add_subparsers(dest="step", required=True)
    report_parser = performance_steps.add_parser(
        "report", help="measure memory and CPU"
    )
    report_parser.add_argument("--top", type=int, default=DEFAULT_TOP_PROCESSES)
    action_parser = performance_steps.add_parser("apply", help="apply one optimization")
    action_parser.add_argument("action", choices=sorted(performance.ACTIONS))
    action_parser.add_argument(
        "--scale",
        default="0.5",
        choices=performance.ALLOWED_ANIMATION_SCALES,
        help="animation scale, used by the animations action",
    )
    action_parser.add_argument("--confirm", action="store_true", help=CONFIRM_HELP)

    apps_parser = commands.add_parser("apps", help="unused apps and their removal")
    apps_steps = apps_parser.add_subparsers(dest="step", required=True)
    list_parser = apps_steps.add_parser("list", help="apps by size and last use")
    list_parser.add_argument(
        "--unused-days",
        type=int,
        default=0,
        help="only apps not opened for this many days",
    )
    for step, text in (
        ("uninstall", "remove one app"),
        ("clear-data", "reset one app to its just-installed state"),
    ):
        step_parser = apps_steps.add_parser(step, help=text)
        step_parser.add_argument("package")
        step_parser.add_argument("--confirm", action="store_true", help=CONFIRM_HELP)

    offload_parser = commands.add_parser(
        "offload", help="move photos and videos to a folder on this computer"
    )
    offload_steps = offload_parser.add_subparsers(dest="step", required=True)
    plan_parser = offload_steps.add_parser("plan", help="choose the files to move")
    plan_parser.add_argument("--dest", required=True, help="destination folder")
    plan_parser.add_argument("--kind", choices=sorted(offload.KINDS), default="all")
    plan_parser.add_argument(
        "--before-year", type=int, help="only files dated before this year"
    )
    plan_parser.add_argument("--min-size-mb", type=int, default=0)
    plan_parser.add_argument(
        "--root",
        action="append",
        help=f"phone folder to scan, repeatable; default {offload.DEFAULT_ROOTS}",
    )
    run_parser = offload_steps.add_parser("run", help="copy, verify, then delete")
    run_parser.add_argument("--plan", required=True)
    run_parser.add_argument(
        "--keep-on-phone", action="store_true", help="copy and verify without deleting"
    )
    run_parser.add_argument("--confirm", action="store_true", help=CONFIRM_HELP)

    security_parser = commands.add_parser(
        "security", help="assess installed Android apps"
    )
    security_steps = security_parser.add_subparsers(dest="step", required=True)
    security_steps.add_parser(
        "scan", help="inventory apps and scan accessible APKs locally"
    )
    aura_check = security_steps.add_parser(
        "check-aura", help="look for documented Unity Aura packages"
    )
    aura_check.add_argument(
        "--profile",
        type=int,
        action="append",
        default=[],
        help="also inspect this Android profile ID, repeatable",
    )

    observe_ad = security_steps.add_parser(
        "observe-ad", help="attribute a visible disruptive ad"
    )
    observe_ad.add_argument(
        "--after",
        metavar="PREVIEW",
        help="check again just after you dismiss the popup",
    )
    security_uninstall = security_steps.add_parser(
        "uninstall", help="review and apply one app security recommendation"
    )
    security_uninstall.add_argument(
        "--report", required=True, help="original security report"
    )
    security_uninstall.add_argument("package")
    security_uninstall.add_argument("--confirm", action="store_true", help=CONFIRM_HELP)

    dns_parser = commands.add_parser("dns", help="optional Android Private DNS filter")
    dns_steps = dns_parser.add_subparsers(dest="step", required=True)
    dns_plan = dns_steps.add_parser("plan", help="preview a DNS filtering change")
    dns_provider = dns_plan.add_mutually_exclusive_group(required=True)
    dns_provider.add_argument("--provider", choices=["adguard"])
    dns_provider.add_argument("--hostname", help="custom Private DNS hostname")
    for step, help_text in (
        ("apply", "apply an approved DNS plan"),
        ("restore", "restore the previous DNS settings"),
    ):
        dns_step = dns_steps.add_parser(step, help=help_text)
        dns_step.add_argument("--plan", required=True)
        dns_step.add_argument("--confirm", action="store_true", help=CONFIRM_HELP)

    commands.add_parser("health", help="check for signs of tampering or wear")
    journal = commands.add_parser(
        "journal", help="list changes locally, optionally scoped by --serial"
    )
    journal.add_argument("--date-from", help="first day, inclusive (YYYY-MM-DD)")
    journal.add_argument("--date-to", help="last day, inclusive (YYYY-MM-DD)")
    journal.add_argument(
        "--summary",
        action="store_true",
        help="only counts and known byte totals for one phone",
    )
    return parser


def run_cleanup(device, arguments) -> Report:
    if arguments.step == "plan":
        return cleanup.plan(device)
    if arguments.step == "show":
        return cleanup.show(device, arguments.plan, arguments.group, arguments.limit)
    return cleanup.apply(
        device,
        arguments.plan,
        arguments.group,
        arguments.allow_media,
        arguments.confirm,
    )


def run_performance(device, arguments) -> Report:
    if arguments.step == "report":
        return performance.report(device, arguments.top)
    return performance.apply(
        device, arguments.action, arguments.scale, arguments.confirm
    )


def run_apps(device, arguments) -> Report:
    if arguments.step == "list":
        return apps.list_apps(device, arguments.unused_days)
    if arguments.step == "uninstall":
        return apps.uninstall(device, arguments.package, arguments.confirm)
    return apps.clear_data(device, arguments.package, arguments.confirm)


def run_offload(device, arguments) -> Report:
    if arguments.step == "plan":
        return offload.plan(
            device,
            arguments.dest,
            arguments.kind,
            arguments.before_year,
            arguments.min_size_mb,
            arguments.root or offload.DEFAULT_ROOTS,
        )
    return offload.run(
        device, arguments.plan, arguments.keep_on_phone, arguments.confirm
    )


def run_security(device, arguments) -> Report:
    require_usb(device.serial)
    if arguments.step == "check-aura":
        return aura.check(device, arguments.profile)
    if arguments.step == "observe-ad":
        return ad_check.observe(device, before=arguments.after)
    if arguments.step == "uninstall":
        return security_removal.uninstall(
            device, arguments.report, arguments.package, arguments.confirm
        )
    return security.scan(device)


def run_dns(device, arguments) -> Report:
    if arguments.step == "plan":
        return dns.plan(device, arguments.provider, arguments.hostname)
    if arguments.step == "apply":
        return dns.apply(device, arguments.plan, arguments.confirm)
    return dns.restore(device, arguments.plan, arguments.confirm)


def run_storage(device, arguments) -> Report:
    if arguments.suggestions:
        return storage_suggestions.measure(device)
    report = storage.storage_report(device, arguments.root, arguments.top)
    if arguments.save:
        storage_history.save(report)
        saved_profiles(seen=device.serial)
    return report


DEVICE_COMMANDS = {
    "storage": run_storage,
    "security": run_security,
    "dns": run_dns,
    "cleanup": run_cleanup,
    "performance": run_performance,
    "apps": run_apps,
    "offload": run_offload,
    "health": lambda device, arguments: health.health_report(device),
}


def build_report(arguments) -> Report:
    if arguments.command == "storage" and arguments.saved:
        return storage_history.latest(arguments.serial)
    if arguments.command == "trash":
        return trash_management.report(arguments)
    if arguments.command == "delete":
        return deletion.report(arguments)
    if arguments.command == "transfer":
        return transfer.report(arguments)
    if arguments.command == "conversations":
        return conversations.report(arguments)
    if arguments.command == "assistant":
        return assistant.run(arguments)
    if arguments.command == "doctor":
        report = doctor(arguments.serial)
        add_profiles(report.data)
        return report
    if arguments.command == "setup":
        return setup_adb(arguments.confirm)
    if arguments.command == "profiles":
        return profile_report(arguments.serial, arguments.name, arguments.confirm)
    if arguments.command == "journal":
        if (
            arguments.serial is None
            and not arguments.summary
            and arguments.date_from is None
            and arguments.date_to is None
        ):
            return journal_report()
        return activity.report(
            arguments.serial, arguments.date_from, arguments.date_to, arguments.summary
        )
    device = select_device(arguments.serial)
    return DEVICE_COMMANDS[arguments.command](device, arguments)


def main(argv: list[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    try:
        if arguments.command == "operator":
            report = sessions.report(arguments)
            print(to_json(report) if arguments.json else to_markdown(report))
            return 0
        # Doctor binds the ready device. A proposal validates its candidate
        # before binding the selected phone to the active customer.
        defer_phone = arguments.command == "doctor" or (
            arguments.command == "assistant" and arguments.step == "propose"
        )
        with sessions.lease(None if defer_phone else arguments.serial):
            return execute(arguments)
    except OptimizerError as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2


def execute(arguments) -> int:
    try:
        if arguments.command == "files":
            if arguments.step == "scan":
                return file_scan.run(arguments)
            if arguments.step == "select":
                report = selection.report(arguments)
            elif arguments.step == "combine":
                report = combined.report(arguments)
            elif arguments.step == "preview":
                report = preview.report(arguments, file_scan.cancel_on_eof)
            else:
                report = file_scan.filter_report(arguments)
        else:
            report = build_report(arguments)
    except OptimizerError as problem:
        if arguments.command == "doctor" and arguments.json:
            status = problem.code if isinstance(problem, AdbError) else "adb_error"
            data = {"status": status, "devices": []}
            if not sessions.current():
                add_profiles(data)
            print(to_json(Report("Connection check", data=data)))
        if (
            arguments.command == "setup"
            and arguments.json
            and isinstance(problem, SetupError)
        ):
            print(to_json(Report("ADB setup", data={"status": problem.status})))
        print(f"error: {problem}", file=sys.stderr)
        return 2
    print(to_json(report) if arguments.json else to_markdown(report))
    return 0
