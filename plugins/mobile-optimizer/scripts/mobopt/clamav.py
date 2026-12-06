"""Local ClamAV adapter. A file counts as scanned only with a positive per-file verdict."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

SKIPPED = "not scanned"
DETECTED = "detected"
DETECTED_PARTIAL = "detected; incomplete coverage"
DETECTION_STATUSES = (DETECTED, DETECTED_PARTIAL)
NO_DETECTION = "no detection"
SETUP = "See the ClamAV setup in README.md or LEGGIMI.md; initialize signatures with freshclam."
SCAN_SECONDS = 600


@dataclass
class Scanner:
    executable: str | None
    version: str | None = None
    signature_date: str | None = None
    problem: str | None = None

    @classmethod
    def discover(cls, folder: Path) -> Scanner:
        engine = cls(shutil.which("clamscan"))
        if not engine.executable:
            engine.problem = "clamscan is missing from PATH"
            return engine
        try:
            result = subprocess.run(
                [engine.executable, "--version"],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=30,
                check=False,
            )
            version = result.stdout.strip().split("/", 2)
            if result.returncode == 0 and version[0].startswith("ClamAV "):
                engine.version = version[0]
                engine.signature_date = version[2] if len(version) == 3 else None
        except (OSError, subprocess.TimeoutExpired):
            engine.problem = "clamscan could not start"
            return engine

        # A version string alone does not establish that the database loads.
        probe = folder / "readiness.txt"
        probe.write_bytes(b"Mobile Optimizer local scanner readiness check.\n")
        status, _ = engine.check(folder, [probe.name])[probe.name]
        if status != NO_DETECTION:
            engine.problem = (
                "ClamAV readiness check failed; verify the scanner and signatures"
            )
        return engine

    def check(self, folder: Path, names: list[str]) -> dict[str, tuple[str, str]]:
        default_reason = "ClamAV returned no usable verdict"
        if not self.executable:
            return {name: (SKIPPED, "clamscan is missing") for name in names}
        try:
            result = subprocess.run(
                [
                    self.executable,
                    "--no-summary",
                    "--stdout",
                    "--allmatch",
                    "--alert-exceeds-max=yes",
                    "--alert-encrypted=yes",
                    f"--tempdir={folder}",
                    *names,
                ],
                cwd=folder,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=SCAN_SECONDS,
                check=False,
            )
            returncode = result.returncode
            output = result.stdout
        except subprocess.TimeoutExpired as exc:
            # Positive per-file findings already emitted survive a later timeout.
            returncode = 2
            partial = exc.stdout or b""
            output = (
                partial.decode(errors="replace")
                if isinstance(partial, bytes)
                else partial
            )
            default_reason = "ClamAV timed out"
        except OSError:
            return {name: (SKIPPED, "ClamAV invocation failed") for name in names}

        results = {name: (SKIPPED, default_reason) for name in names}
        detections = {}
        gaps = {}
        for line in output.splitlines():
            name, _, verdict = line.rpartition(": ")
            # Some releases print the absolute path even with relative inputs.
            name = Path(name).name
            if name not in results:
                continue
            if verdict == "OK" and returncode in (0, 1, 2):
                results[name] = (NO_DETECTION, "")
            elif match := re.fullmatch(r"([A-Za-z0-9._-]{1,200}) FOUND", verdict):
                signature = match[1]
                if signature.startswith(
                    ("Heuristics.Limits.", "Heuristics.Encrypted.")
                ):
                    gaps[name] = signature
                elif returncode in (1, 2):
                    detections.setdefault(name, signature)
            elif verdict.endswith(" ERROR"):
                gaps[name] = "ClamAV reported an error for this APK"
        for name, reason in gaps.items():
            results[name] = (SKIPPED, reason)
        for name, signature in detections.items():
            if name in gaps:
                results[name] = (
                    DETECTED_PARTIAL,
                    f"{signature}. Inspection incomplete ({gaps[name]})",
                )
            else:
                results[name] = (DETECTED, signature)
        return results
