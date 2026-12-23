#!/usr/bin/env python3
"""Bump both host manifests and the desktop application together.

Usage: python3 .github/scripts/bump_version.py {major|minor|patch}
Inputs and rewrites are validated before anything is written. GitHub Actions
receives previous_version and new_version in GITHUB_OUTPUT only on success.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from validate_plugin import MANIFESTS, load, valid_version


def bump(version: str, release_type: str) -> str:
    major, minor, patch = map(int, version.split("."))
    if release_type == "major":
        return f"{major + 1}.0.0"
    if release_type == "minor":
        return f"{major}.{minor + 1}.0"
    if release_type == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise ValueError(f"unknown release type {release_type!r}")


def desktop_updates(previous: str, new: str) -> dict[Path, str]:
    # Match the app by name. Dependencies can legitimately have the same version.
    updates = {}
    for filename, name, separator, count in [
        ("package.json", "mobile-optimizer-desktop", ":", 1),
        ("package-lock.json", "mobile-optimizer-desktop", ":", 2),
        ("src-tauri/Cargo.toml", "mobile-optimizer", "=", 1),
        ("src-tauri/Cargo.lock", "mobile-optimizer", "=", 1),
    ]:
        path = Path("desktop") / filename
        if separator == ":":
            prefix = rf'"name":\s*"{name}",\s*"version":\s*'
        else:
            prefix = rf'name\s*=\s*"{name}"\s+version\s*=\s*'
        updated, matches = re.subn(
            f'({prefix})"{re.escape(previous)}"',
            lambda match: f'{match[1]}"{new}"',
            path.read_text(encoding="utf-8"),
        )
        if matches != count:
            raise ValueError(f"{path}: expected app version {previous}")
        updates[path] = updated
    return updates


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 1
    try:
        versions = {load(path).get("version") for path in MANIFESTS}
        if len(versions) != 1:
            raise ValueError("host manifest versions must match before bumping")
        previous = versions.pop()
        if not valid_version(previous):
            raise ValueError(f"version {previous!r} is not strict MAJOR.MINOR.PATCH")
        new = bump(previous, sys.argv[1])
        updated = desktop_updates(previous, new)
        for path in MANIFESTS:
            text, count = re.subn(
                r'("version"\s*:\s*)"' + re.escape(previous) + '"',
                lambda match: f'{match[1]}"{new}"',
                path.read_text(encoding="utf-8"),
            )
            if count != 1:
                raise ValueError(f"{path}: expected one version field")
            updated[path] = text
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for path, text in updated.items():
        path.write_text(text, encoding="utf-8")
    print(f"{previous} -> {new}")
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as handle:
            handle.write(f"previous_version={previous}\nnew_version={new}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
