#!/usr/bin/env python3
"""Bump the version in both host manifests.

Usage: python3 .github/scripts/bump_version.py {major|minor|patch}
Inputs and rewrites are validated before anything is written. GitHub Actions
receives previous_version and new_version in GITHUB_OUTPUT only on success.
"""

from __future__ import annotations

import os
import re
import sys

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
        updated = []
        for path in MANIFESTS:
            text, count = re.subn(
                r'("version"\s*:\s*)"' + re.escape(previous) + '"',
                lambda match: f'{match[1]}"{new}"',
                path.read_text(encoding="utf-8"),
            )
            if count != 1:
                raise ValueError(f"{path}: expected one version field")
            updated.append(text)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for path, text in zip(MANIFESTS, updated):
        path.write_text(text, encoding="utf-8")
    print(f"{previous} -> {new}")
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as handle:
            handle.write(f"previous_version={previous}\nnew_version={new}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
