"""Preview and apply one uninstall supported by a local security report."""

from __future__ import annotations

import hashlib
import os
from datetime import datetime
from pathlib import Path, PurePosixPath

from mobopt import clamav
from mobopt.android import ad_check, apps, aura, security
from mobopt.errors import OptimizerError
from mobopt.render import Column, Report, Table


def _preview_path(report: Path, raw: bytes, package: str) -> Path:
    digest = hashlib.sha256(
        b"\0".join((os.fsencode(report.name), package.encode(), raw))
    )
    return report.with_name(f"removal-{digest.hexdigest()}.preview")


def _save_preview(path: Path) -> None:
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
    except FileExistsError:
        if path.is_symlink() or not path.is_file():
            raise OptimizerError("cannot save a local removal preview") from None
    except OSError as exc:
        raise OptimizerError(
            "cannot save a local removal preview; check permissions"
        ) from exc


def _require_identity(record: dict, package: str) -> dict:
    identity = record.get("identity")
    if not isinstance(identity, dict) or identity.get("package") != package:
        raise OptimizerError(
            f"the report has no verified installed identity for {package}. "
            "Create a fresh security report."
        )
    return identity


def _scan_evidence(evidence: dict, package: str) -> tuple[dict, str | None, list[str]]:
    scanned_apps = evidence.get("apps")
    if not isinstance(scanned_apps, list) or not all(
        isinstance(record, dict) for record in scanned_apps
    ):
        raise OptimizerError("could not read the app inventory in the security report")
    selected = [record for record in scanned_apps if record.get("package") == package]
    if len(selected) != 1:
        raise OptimizerError(
            f"select one app identified in the security report: {package}"
        )
    app = selected[0]
    components = app.get("components")
    if (
        evidence.get("scanner_problem")
        or app.get("coverage") not in ("detection", "detection; incomplete coverage")
        or not isinstance(components, list)
    ):
        raise OptimizerError(
            f"the security report has no antivirus detection for {package}"
        )
    identity = _require_identity(app, package)
    paths = identity.get("apk_paths")
    if not isinstance(paths, list) or not all(isinstance(path, str) for path in paths):
        raise OptimizerError(f"the report has no verified APK paths for {package}")
    known_components = {PurePosixPath(path).name for path in paths}
    detections = []
    for component in components:
        if (
            not isinstance(component, dict)
            or component.get("status") not in clamav.DETECTION_STATUSES
        ):
            continue
        name, signature = component.get("name"), component.get("detail")
        if (
            isinstance(name, str)
            and name in known_components
            and isinstance(signature, str)
            and signature.strip()
        ):
            detections.append(f"ClamAV detected {signature} in {name}")
    if not detections:
        raise OptimizerError(
            f"the security report has no antivirus detection for {package}"
        )
    if app.get("version_code") != identity.get("version_code") or app.get(
        "version_name"
    ) != identity.get("version_name"):
        raise OptimizerError("the version fields in the security report disagree")
    name = app.get("name")
    return identity, name if isinstance(name, str) else None, detections


def _guided_evidence(evidence: dict, package: str) -> tuple[dict, list[str]]:
    observation = evidence.get("observation")
    if not isinstance(observation, dict) or observation.get("package") != package:
        raise OptimizerError(
            f"the guided ad check did not attribute a popup to {package}"
        )
    window_type = observation.get("window_type")
    if window_type not in ad_check.OVERLAY_TYPES.values():
        raise OptimizerError("the guided ad check has no reliably attributed overlay")
    observed_at = observation.get("time")
    try:
        time = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
        if time.utcoffset() is None:
            raise ValueError
    except (AttributeError, ValueError) as exc:
        raise OptimizerError(
            "the guided ad check has no valid observation time"
        ) from exc
    identity = _require_identity(evidence, package)
    return identity, [
        f"Guided ad check observed a visible {window_type} at {observed_at}"
    ]


def uninstall(
    device, report_path: str | Path, package: str, confirm: bool = False
) -> Report:
    if not apps.PACKAGE_NAME.fullmatch(package):
        raise OptimizerError(f"not a package name: {package}")
    path, raw, evidence = security.read_local_report(device.serial, report_path)
    kind = evidence.get("kind")
    if kind == "app-security-scan":
        identity, name, findings = _scan_evidence(evidence, package)
    elif kind == "guided-ad-check":
        identity, findings = _guided_evidence(evidence, package)
        name = security.package_metadata(device, package)["name"]
    elif kind == aura.REPORT_KIND:
        record, source = aura.removal_evidence(evidence, package)
        identity = _require_identity(record, package)
        name = source["name"]
        findings = [
            f"Installed package matches a documented Unity Aura ID. Source: {source['source']}"
        ]
    else:
        raise OptimizerError(
            "choose a scan, guided ad check or Unity Aura report with concrete evidence"
        )

    preview = _preview_path(path, raw, package)
    if confirm and (preview.is_symlink() or not preview.is_file()):
        raise OptimizerError(
            "run without --confirm to preview this exact report and package first"
        )
    report = apps.uninstall(device, package, confirm, expected_identity=identity)
    if not confirm:
        _save_preview(preview)
    report.tables.insert(
        0,
        Table(
            "Removal recommendation",
            [
                Column(title)
                for title in ("App", "Package", "Version", "Version code", "Evidence")
            ],
            [
                [
                    name or package,
                    package,
                    identity["version_name"],
                    identity["version_code"],
                    finding,
                ]
                for finding in findings
            ],
        ),
    )
    return report
