"""Read-only checks for documented Unity Aura package IDs over USB."""

from __future__ import annotations

import json
import re
import tempfile

from mobopt import rules, runlog
from mobopt.android import apps, security
from mobopt.android.adb import AdbError
from mobopt.android.system import read_properties
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table

REPORT_KIND = "unity-aura-check"
CATALOG = "aura_packages.json"
MANUFACTURER = "ro.product.manufacturer"
MODEL = "ro.product.model"
USER = re.compile(r"\s*UserInfo\{(\d+):(.*):[0-9a-fA-F]+\}.*")
PERMISSIONS = (
    "INSTALL_PACKAGES",
    "REQUEST_INSTALL_PACKAGES",
    "DELETE_PACKAGES",
    "REQUEST_DELETE_PACKAGES",
    "DOWNLOAD_WITHOUT_NOTIFICATION",
    "PACKAGE_USAGE_STATS",
    "GET_ACCOUNTS",
    "READ_PHONE_STATE",
)


def _profiles(device) -> dict[int, str] | None:
    try:
        output = device.shell("pm list users", timeout=10)
    except AdbError:
        return None
    profiles = {}
    for line in output.splitlines():
        if match := USER.fullmatch(line):
            name = "".join(
                character for character in match[2] if character.isprintable()
            )
            profiles[int(match[1])] = name or f"Profile {match[1]}"
    return profiles or None


def _packages(device, profile: int, flag: str = "") -> set[str]:
    output = device.shell(f"pm list packages --user {profile}{flag}", timeout=15)
    packages = set()
    for line in output.strip().splitlines():
        package = line.removeprefix("package:")
        if package == line or not security.PACKAGE.fullmatch(package):
            raise AdbError("Android did not return a readable package inventory")
        packages.add(package)
    return packages


def _section(fields: str, heading: str) -> list[str]:
    match = re.search(rf"(?m)^([ ]+){heading}: *\n", fields)
    if not match:
        return []
    indent = " " * (len(match[1]) + 1)
    lines = []
    for line in fields[match.end() :].splitlines():
        if line.strip() and not line.startswith(indent):
            break
        lines.append(line.strip())
    return lines


def _permission_rows(fields: str, profile: int, package: str) -> list[list]:
    common = re.split(r"(?m)^    User \d+:", fields, maxsplit=1)[0]
    owner = security.package_user(fields, profile)
    declared = set(_section(common, "requested permissions"))
    grants = {}
    if owner and re.search(r"\binstalled=true\b", owner[1]):
        grants_in_scope = _section(common, "install permissions") + _section(
            owner[2], "runtime permissions"
        )
        for line in grants_in_scope:
            match = re.fullmatch(
                r"(android\.permission\.[A-Z0-9_]+): granted=(true|false).*", line
            )
            if match:
                grants[match[1]] = match[2]
    rows = []
    for permission in PERMISSIONS:
        name = f"android.permission.{permission}"
        if name in declared or name in grants:
            grant = {"true": "Granted", "false": "Not granted"}.get(grants.get(name))
            rows.append(
                [
                    profile,
                    package,
                    permission,
                    "Yes" if name in declared else None,
                    grant,
                ]
            )
    return rows


def _read_inventory(device, profile: int) -> tuple[set[str], set[str], set[str]]:
    installed = _packages(device, profile)
    known = _packages(device, profile, " -u")
    if not installed or not installed <= known:
        raise AdbError("Android did not return a complete package inventory")
    disabled = _packages(device, profile, " -d")
    if not disabled <= installed:
        raise AdbError("Android returned inconsistent disabled package data")
    return installed, known, disabled


def _catalog_match(entry: dict, manufacturer: str, model: str) -> str:
    if model and model.upper() in entry.get("models", ()):
        return "Documented package ID for this model"
    if manufacturer and manufacturer == entry.get("manufacturer"):
        return "Documented package ID for this manufacturer"
    return "Documented Unity Aura package ID"


def _removal_candidate(device, package: str, metadata: dict) -> tuple[str, dict | None]:
    try:
        if device.shell("am get-current-user", timeout=10).strip() != "0":
            return "Switch to the primary profile to preview removal", None
        paths, problem = security.installed_paths(device, package)
        identity = security.identity_for(package, metadata, paths, problem)
        if identity is None:
            return "Installed identity unavailable", None
        if reason := apps.protected_reason(device, package):
            return f"Protected: {reason}", None
    except AdbError:
        return "Required removal checks unavailable", None
    return "Available", identity


def _save_report(serial: str, entries: list[dict]) -> str:
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            prefix="unity-aura-",
            suffix=".json",
            dir=runlog.run_directory(serial),
            delete=False,
        ) as out:
            json.dump(
                {"kind": REPORT_KIND, "serial": serial, "profile": 0, "apps": entries},
                out,
                ensure_ascii=False,
                indent=1,
            )
            return out.name
    except OSError as exc:
        raise OptimizerError(
            "cannot write the local Aura report; check its permissions"
        ) from exc


def check(device, additional_profiles: list[int]) -> Report:
    catalog = rules.load(CATALOG)
    entries = catalog["packages"]
    properties = read_properties(device, [MANUFACTURER, MODEL])
    manufacturer = properties.get(MANUFACTURER, "").lower()
    model = properties.get(MODEL, "")
    hints = set(catalog["manufacturer_hints"].get(manufacturer, ()))
    prefixes = tuple(catalog["prefixes"])
    profiles = _profiles(device)
    selectable = {0: "Primary personal profile", **(profiles or {})}
    requested = {0, *additional_profiles}
    if unknown := requested - selectable.keys():
        raise OptimizerError(
            f"unknown Android profile IDs: {sorted(unknown)}; check available profiles first"
        )

    report = Report("Unity Aura check")
    report.notes = [
        "Documented package IDs are checked across Android manufacturers.",
        "A package match identifies a catalog entry. Android may apply additional controls beyond the grants shown.",
    ]
    if profiles is None:
        report.notes.append("Android did not expose the list of additional profiles.")

    profile_rows, finding_rows, permission_rows, eligible = [], [], [], []
    for profile, name in sorted(selectable.items()):
        if profile not in requested:
            profile_rows.append(
                [profile, name, "Not checked; select this profile to check it"]
            )
            continue
        try:
            installed, known, disabled = _read_inventory(device, profile)
        except AdbError:
            profile_rows.append(
                [profile, name, "Not verified; Android package inventory unavailable"]
            )
            continue

        candidates = sorted(
            package
            for package in known
            if package in entries
            or package.startswith(prefixes)
            or hints.intersection(package.lower().split("."))
        )
        checked = "Checked" if candidates else "Checked; no Aura matches"
        profile_rows.append([profile, name, checked])
        for package in candidates:
            entry = entries.get(package)
            label = entry["name"] if entry else None
            match = (
                _catalog_match(entry, manufacturer, model)
                if entry
                else "Possible Aura-related package; review only"
            )
            if package not in installed:
                finding_rows.append(
                    [profile, label, package, None, "Not installed", match, None]
                )
                continue

            fields = security.read_package_fields(device, package)
            metadata = security.parse_package_metadata(fields, profile)
            permission_rows.extend(_permission_rows(fields, profile, package))
            state = "Disabled" if package in disabled else "Enabled"
            version = metadata["version_name"] or metadata["version_code"]
            removal = None
            if entry and profile == 0:
                removal, identity = _removal_candidate(device, package, metadata)
                if identity is not None:
                    eligible.append({"package": package, "identity": identity})
            finding_rows.append(
                [profile, label, package, version, state, match, removal]
            )

    report.tables = [
        Table(
            "Phone",
            [Column("Manufacturer"), Column("Model")],
            [[manufacturer or None, model or None]],
        ),
        Table(
            "Android profiles",
            [Column("Profile ID"), Column("Name"), Column("Coverage")],
            profile_rows,
        ),
        Table(
            "Aura matches",
            [
                Column(title)
                for title in (
                    "Profile ID",
                    "App",
                    "Package",
                    "Version",
                    "State",
                    "Match",
                    "Removal preview",
                )
            ],
            finding_rows,
        ),
    ]
    if permission_rows:
        report.tables.append(
            Table(
                "Selected permissions",
                [
                    Column(title)
                    for title in (
                        "Profile ID",
                        "Package",
                        "Permission",
                        "Declared",
                        "Android grant",
                    )
                ],
                permission_rows,
            )
        )
    if eligible:
        report.notes.append(f"Local report: {_save_report(device.serial, eligible)}")
        report.notes.append(
            "Use security uninstall with the report and exact package to preview removal."
        )
    return report


def removal_evidence(report: dict, package: str) -> tuple[dict, dict]:
    entry = rules.load(CATALOG)["packages"].get(package)
    if entry is None or report.get("profile") != 0:
        raise OptimizerError(
            "Aura removal requires a documented package in the primary profile"
        )
    recorded = report.get("apps")
    matches = (
        [
            app
            for app in recorded
            if isinstance(app, dict) and app.get("package") == package
        ]
        if isinstance(recorded, list)
        else []
    )
    if len(matches) != 1:
        raise OptimizerError(
            f"no verified Unity Aura finding for {package}; run security check-aura again"
        )
    return matches[0], entry
