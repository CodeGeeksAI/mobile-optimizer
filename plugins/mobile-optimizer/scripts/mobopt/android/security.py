"""Read-only inventory of user 0's apps and local scanning of their installed APKs."""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path, PurePosixPath

from mobopt import clamav, runlog
from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table

PACKAGE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*")
APK_PATH = re.compile(
    r"/(?:data/app(?:-private)?|mnt/expand/[A-Za-z0-9-]+/app|system|system_ext|"
    r"product|oem|odm|vendor|apex)/[A-Za-z0-9_~+@=./-]+\.apk"
)
TIMESTAMP = r"\d{4}-\d\d-\d\d \d\d[:]\d\d[:]\d\d"
# Limit transient disk usage while amortizing ClamAV's signature load over multiple APKs.
BATCH_BYTES = 256 * 1024 * 1024
BATCH_FILES = 32


def read_local_report(serial: str, report_path: str | Path) -> tuple[Path, bytes, dict]:
    device_name = runlog.UNSAFE_NAME_CHARACTERS.sub("_", serial)
    if device_name in ("", ".", ".."):
        raise OptimizerError("invalid device serial")
    try:
        directory = runlog.home().resolve() / device_name
        path = Path(report_path).resolve()
        if not path.is_relative_to(directory):
            raise OptimizerError(
                "use a local Mobile Optimizer security report for this phone"
            )
        if not path.is_file():
            raise OptimizerError("choose an existing local security report file")
        raw = path.read_bytes()
        evidence = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, RuntimeError) as exc:
        raise OptimizerError("could not read the local security report") from exc
    if not isinstance(evidence, dict):
        raise OptimizerError("choose a Mobile Optimizer security report")
    if evidence.get("serial") != serial:
        raise OptimizerError("the security report belongs to a different phone")
    return path, raw, evidence


def read_package_fields(device, package: str, *, timeout: float = 10) -> str:
    if not PACKAGE.fullmatch(package):
        raise OptimizerError("invalid Android package identifier")
    try:
        dump = device.shell(f"dumpsys package {package}", timeout=timeout)
    except AdbError:
        dump = ""
    # Only the active package block. Hidden system package copies can have another version.
    block = re.search(
        rf"(?ms)^  Package \[{re.escape(package)}\] \([^\n]*\):\n(.*?)(?=^\S|^  \S|\Z)",
        dump,
    )
    return block[1] if block else ""


def package_user(fields: str, user: int = 0):
    return re.search(
        rf"(?ms)^    User {user}:([^\n]*)\n(.*?)(?=^    User \d+:|\Z)", fields
    )


def parse_package_metadata(fields: str, user: int = 0) -> dict:
    common = re.split(r"(?m)^    User \d+:", fields, maxsplit=1)[0]
    owner = package_user(fields, user)

    def field(name: str, pattern: str, source: str = common) -> str | None:
        match = re.search(rf"(?m)^ +{name}=({pattern})(?=\s|$)", source)
        if not match or match[1] == "null":
            return None
        # Android app labels and version names are app-controlled report data.
        return (
            "".join(character for character in match[1] if character.isprintable())
            or None
        )

    first = field("firstInstallTime", TIMESTAMP, owner[2]) if owner else None
    return {
        "name": field("nonLocalizedLabel", r"[^\r\n]{1,150}"),
        "version_code": field("versionCode", r"\d+"),
        "version_name": field("versionName", r"[^\r\n]{1,150}"),
        "first_install_time": first or field("firstInstallTime", TIMESTAMP),
        "last_update_time": field("lastUpdateTime", TIMESTAMP),
        "uid": field("appId", r"\d+") or field("userId", r"\d+"),
        "installed": bool(owner and re.search(r"\binstalled=true\b", owner[1])),
    }


def package_metadata(device, package: str, *, timeout: float = 10) -> dict:
    return parse_package_metadata(read_package_fields(device, package, timeout=timeout))


def installed_paths(
    device, package: str, *, timeout: float = 10
) -> tuple[list[str], str | None]:
    try:
        lines = device.shell(
            f"pm path --user 0 {package}", timeout=timeout
        ).splitlines()
    except AdbError:
        return [], "Android could not list the installed APK paths"
    paths = []
    problem = None
    for line in lines:
        path = line.removeprefix("package:")
        if (
            not line.startswith("package:")
            or not APK_PATH.fullmatch(path)
            or any(part in ("", ".", "..") for part in path.split("/")[1:])
        ):
            problem = "unrecognized installed APK path"
        elif path not in paths:
            paths.append(path)
    if not paths and not problem:
        problem = "Android returned no installed APK paths"
    return sorted(paths), problem


def identity_for(package: str, meta: dict, paths: list[str], path_error: str | None):
    keys = ("version_code", "first_install_time", "last_update_time")
    if path_error or not meta["installed"] or not all(meta[k] for k in keys):
        return None
    return {
        "package": package,
        "version_name": meta["version_name"],
        **{k: meta[k] for k in keys},
        "apk_paths": paths,
    }


def read_identity(
    device, package: str, *, expected_uid: int | None = None, timeout: float = 10
) -> dict | None:
    meta = package_metadata(device, package, timeout=timeout)
    if expected_uid is not None and meta["uid"] != str(expected_uid):
        return None
    paths, problem = installed_paths(device, package, timeout=timeout)
    return identity_for(package, meta, paths, problem)


def inventory(device) -> list[dict]:
    output = device.shell("pm list packages --user 0 -i")
    result = []
    for line in output.splitlines():
        match = re.fullmatch(r"package:(\S+)(?:\s+installer=(\S+))?\s*", line)
        if not match or not PACKAGE.fullmatch(match[1]):
            raise OptimizerError(
                "unexpected Android inventory output; check the USB connection"
            )
        package, installer = match.groups()
        meta = package_metadata(device, package)
        paths, problem = installed_paths(device, package)
        result.append(
            {
                "package": package,
                "name": meta["name"],
                "version_code": meta["version_code"],
                "version_name": meta["version_name"],
                "installer": installer
                if installer and installer != "null" and PACKAGE.fullmatch(installer)
                else None,
                "identity": identity_for(package, meta, paths, problem),
                "paths": paths,
                "path_error": problem,
                "components": [],
            }
        )
    if not result:
        raise OptimizerError(
            "Android returned an empty inventory; check the USB connection"
        )
    return result


def scan_components(
    device, folder: Path, engine: clamav.Scanner, apps: list[dict]
) -> None:
    pending: dict[str, dict] = {}
    size = 0

    def flush():
        if pending:
            for name, (status, detail) in engine.check(folder, list(pending)).items():
                pending[name].update(status=status, detail=detail)
                (folder / name).unlink()
            pending.clear()

    for app in apps:
        for path in app.pop("paths"):
            component = {
                "name": PurePosixPath(path).name,
                "status": clamav.SKIPPED,
                "detail": engine.problem or "APK could not be copied over USB",
            }
            app["components"].append(component)
            if engine.problem:
                continue
            # adb pull uses the sync protocol, not the device shell. Both the local
            # basename and the scanner arguments are generated by this process.
            name = f"component-{len(pending)}.apk"
            local = folder / name
            try:
                device.pull(path, str(local), timeout=300)
                size += local.stat().st_size
            except (AdbError, OSError):
                local.unlink(missing_ok=True)
                continue
            pending[name] = component
            if len(pending) >= BATCH_FILES or size >= BATCH_BYTES:
                flush()
                size = 0
    flush()


def build_report(device, apps: list[dict], engine: clamav.Scanner) -> Report:
    rows, findings = [], []
    checked_apps = checked_apks = known_apks = 0
    for app in apps:
        components = app["components"]
        checked = sum(c["status"] != clamav.SKIPPED for c in components)
        detected = any(c["status"] in clamav.DETECTION_STATUSES for c in components)
        checked_apps += bool(checked)
        checked_apks += checked
        known_apks += len(components)
        incomplete = (
            bool(app["path_error"])
            or checked < len(components)
            or any(c["status"] == clamav.DETECTED_PARTIAL for c in components)
        )
        if detected:
            coverage = "detection; incomplete coverage" if incomplete else "detection"
            if (
                app["identity"]
                and read_identity(device, app["package"]) != app["identity"]
            ):
                app["identity"] = None
        elif not checked:
            coverage = "not scanned"
        else:
            coverage = "incomplete coverage" if incomplete else "no detection"
        app["coverage"] = coverage
        rows.append(
            [
                app["name"],
                app["package"],
                app["version_name"],
                app["version_code"],
                app["installer"],
                checked,
                len(components),
                coverage,
            ]
        )
        if app["path_error"]:
            findings.append([app["package"], None, clamav.SKIPPED, app["path_error"]])
        for item in components:
            if item["status"] != clamav.NO_DETECTION:
                findings.append(
                    [app["package"], item["name"], item["status"], item["detail"]]
                )
        if detected and not app["identity"]:
            findings.append(
                [
                    app["package"],
                    None,
                    "review",
                    "Installed version could not be bound to this finding",
                ]
            )
    report = Report("App security report")
    report.tables = [
        Table(
            "Installed apps in user 0",
            [
                Column(c)
                for c in (
                    "Name",
                    "Package",
                    "Version",
                    "Version code",
                    "Installer",
                    "APKs checked",
                    "APKs listed",
                    "Result",
                )
            ],
            rows,
        ),
        Table(
            "Findings and coverage gaps",
            [Column(c) for c in ("Package", "APK", "Status", "Evidence or reason")],
            findings,
        ),
    ]
    report.notes = [
        f"Scanner: {engine.version or 'ClamAV (version unavailable)'}. "
        f"Signature date: {engine.signature_date or 'unavailable'}.",
        f"Checked {checked_apps}/{len(apps)} inventoried apps and "
        f"{checked_apks}/{known_apks} listed APKs.",
    ]
    if engine.problem:
        report.notes.append(
            f"Antivirus scan unavailable: {engine.problem}. {clamav.SETUP}"
        )
    return report


def scan(device) -> Report:
    if device.shell("am get-current-user").strip() != "0":
        raise OptimizerError(
            "switch to the primary personal profile (user 0) before scanning"
        )
    if device.serial in ("", ".", ".."):
        raise OptimizerError("invalid device serial")
    apps = inventory(device)
    try:
        directory = runlog.run_directory(device.serial)
        with tempfile.TemporaryDirectory(prefix="apk-scan-", dir=directory) as work:
            folder = Path(work).resolve()
            engine = clamav.Scanner.discover(folder)
            scan_components(device, folder, engine, apps)
        report = build_report(device, apps, engine)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            prefix="security-",
            suffix=".json",
            dir=directory,
            delete=False,
        ) as out:
            json.dump(
                {
                    "kind": "app-security-scan",
                    "serial": device.serial,
                    "apps": apps,
                    "scanner": engine.version,
                    "signature_date": engine.signature_date,
                    "scanner_problem": engine.problem,
                },
                out,
                ensure_ascii=False,
                indent=1,
            )
        report.notes.append(f"Local report: {out.name}")
        return report
    except OSError as exc:
        raise OptimizerError(
            "check free space and permissions in the local report directory"
        ) from exc
