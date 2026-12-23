#!/usr/bin/env python3
"""Archive a Git revision, then verify the extracted archive on its own.

Usage: python3 .github/scripts/package_release.py REVISION OUTPUT.tar.gz
The archive omits the desktop build tree; no file of the
working tree is substituted for it.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from validate_plugin import MANIFESTS, load, valid_version

PREFIX = "mobile-optimizer"
ENTRY_POINT = "plugins/mobile-optimizer/scripts/mobile_optimizer.py"
STEP_TIMEOUT_SECONDS = 180
INHERITED_SECRETS = ("PYTHONPATH", "GITHUB_TOKEN", "GH_TOKEN")


def run(arguments: list[str], cwd: Path, env: dict[str, str]) -> None:
    subprocess.run(
        arguments, cwd=cwd, env=env, check=True, timeout=STEP_TIMEOUT_SECONDS
    )


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 1
    revision = sys.argv[1]
    destination = Path(sys.argv[2]).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    env = {
        key: value for key, value in os.environ.items() if key not in INHERITED_SECRETS
    }
    try:
        run(
            [
                "git",
                "archive",
                "--format=tar.gz",
                f"--prefix={PREFIX}/",
                "-o",
                str(destination),
                revision,
                "--",
                ".",
                ":(exclude)desktop",
            ],
            Path.cwd(),
            env,
        )
        with tempfile.TemporaryDirectory(
            prefix="mobile-optimizer-release-"
        ) as temporary:
            extracted = Path(temporary)
            with tarfile.open(destination) as archive:
                archive.extractall(extracted, filter="data")
            candidate = extracted / PREFIX
            if revision.startswith("v") and valid_version(revision[1:]):
                for manifest in MANIFESTS:
                    if load(candidate / manifest).get("version") != revision[1:]:
                        raise ValueError(
                            f"{manifest} version does not match {revision}"
                        )
            run([sys.executable, ".github/scripts/validate_plugin.py"], candidate, env)
            elsewhere = extracted / "another folder with spaces"
            elsewhere.mkdir()
            run(
                [sys.executable, str(candidate / ENTRY_POINT), "--help"], elsewhere, env
            )
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as exc:
        # A failed candidate must not stay available for the release upload.
        destination.unlink(missing_ok=True)
        print(f"error: archive validation failed: {exc}", file=sys.stderr)
        return 1
    print(f"OK: validated archive {destination.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
