#!/usr/bin/env python3
"""Validate both host packages, their resources, the generated skills and the READMEs.

Usage: python3 .github/scripts/validate_plugin.py
Run from the repository root, or from the root of an extracted release.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from build_codex import (
    CONVENTIONS,
    OPERATION_REFERENCE,
    OPERATIONS,
    PACKAGE,
    PLUGIN,
    InvalidSource,
    outputs,
)

MARKETPLACE = "codegeeks-mobile-optimizer"
SEMVER = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
MANIFESTS = tuple(
    PACKAGE / host / "plugin.json" for host in (".claude-plugin", ".codex-plugin")
)
MARKETPLACES = (
    (Path(".claude-plugin/marketplace.json"), f"./{PACKAGE.as_posix()}"),
    (
        Path(".agents/plugins/marketplace.json"),
        {"source": "local", "path": f"./{PACKAGE.as_posix()}"},
    ),
)
REQUIRED_RESOURCES = (
    "scripts/mobile_optimizer.py",
    "data/cleanup_rules.json",
    "data/protected_packages.json",
    "skills/mobile-optimizer/setup.md",
)
# README.md is the official text; LEGGIMI.md is its Italian edition.
READMES = ("README.md", "LEGGIMI.md")
USER_PATH = re.compile(r"/Users/|/home/|(?<![A-Za-z0-9])[A-Za-z]:[\\/]")
ROOT_REFERENCE = re.compile(r"\$\{[A-Z_]+_PLUGIN_ROOT\}/([^\s`\"')]+)")
PORTABLE_SUFFIXES = {".md", ".py", ".json"}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def load(path: Path) -> dict:
    value = json.loads(
        path.read_text(encoding="utf-8"), object_pairs_hook=unique_object
    )
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return value


def valid_version(value) -> bool:
    return isinstance(value, str) and SEMVER.fullmatch(value) is not None


def read(repo: Path, relative: Path, errors: list[str]) -> dict:
    try:
        return load(repo / relative)
    except (OSError, UnicodeError, ValueError) as exc:
        errors.append(f"{relative}: {exc}")
        return {}


def marketplace_errors(repo: Path) -> list[str]:
    errors = []
    for path, expected_source in MARKETPLACES:
        market = read(repo, path, errors)
        plugins = market.get("plugins")
        if market.get("name") != MARKETPLACE:
            errors.append(f"{path}: marketplace name must be {MARKETPLACE}")
        if not isinstance(plugins, list) or len(plugins) != 1:
            errors.append(f"{path}: expected exactly one plugin")
        elif (
            plugins[0].get("name") != PLUGIN
            or plugins[0].get("source") != expected_source
        ):
            errors.append(f"{path}: plugin must be {PLUGIN} at ./{PACKAGE.as_posix()}")
    return errors


def manifest_errors(repo: Path) -> list[str]:
    errors = []
    claude, codex = (read(repo, path, errors) for path in MANIFESTS)
    for path, manifest in zip(MANIFESTS, (claude, codex)):
        if manifest.get("name") != PLUGIN:
            errors.append(f"{path}: plugin name must be {PLUGIN}")
        if not str(manifest.get("description", "")).strip():
            errors.append(f"{path}: missing description")
        if not valid_version(manifest.get("version")):
            errors.append(f"{path}: version must be strict MAJOR.MINOR.PATCH")
    if claude.get("version") != codex.get("version"):
        errors.append("host manifest versions must match")
    if codex.get("skills") != "./codex-skills/":
        errors.append("Codex manifest skills must select ./codex-skills/")
    if "skills" in claude or "commands" in claude:
        errors.append("Claude manifest must keep default command and skill discovery")
    return errors


def package_errors(repo: Path) -> list[str]:
    package = repo / PACKAGE
    errors = [
        f"{relative}: missing package resource"
        for relative in REQUIRED_RESOURCES
        if not (package / relative).is_file()
    ]
    for path in package.rglob("*"):
        relative = path.relative_to(repo)
        if path.is_symlink():
            errors.append(f"{relative}: symbolic links are not allowed in the package")
        elif (
            path.is_file()
            and path.suffix in PORTABLE_SUFFIXES
            and "tests" not in path.relative_to(package).parts
        ):
            text = path.read_text(encoding="utf-8")
            if USER_PATH.search(text):
                errors.append(f"{relative}: nonportable absolute user path")
            if path.suffix == ".md":
                errors += [
                    f"{relative}: unresolved resource {target}"
                    for target in ROOT_REFERENCE.findall(text)
                    if not (package / target).is_file()
                ]
    return errors


def repository_errors(repo: Path) -> list[str]:
    errors = []
    link = repo / "AGENTS.md"
    if not (link.is_symlink() and os.readlink(link) == "CLAUDE.md" and link.is_file()):
        errors.append("AGENTS.md must be a relative link to CLAUDE.md")
    for name in READMES:
        try:
            documented = set(
                OPERATION_REFERENCE.findall((repo / name).read_text("utf-8"))
            )
        except OSError as exc:
            errors.append(f"{name}: {exc}")
            continue
        if documented != set(OPERATIONS):
            difference = sorted(documented ^ set(OPERATIONS))
            errors.append(
                f"{name}: must document exactly the plugin commands; off by {difference}"
            )
    return errors


def generated_errors(repo: Path) -> list[str]:
    try:
        expected = outputs(repo)
    except (InvalidSource, OSError, UnicodeError) as exc:
        return [f"generated skills: {exc}"]
    errors = [
        f"{path.relative_to(repo)}: stale generated output"
        for path, content in expected.items()
        if not path.is_file() or path.read_bytes() != content
    ]
    skills = {
        path.parent.name
        for path in (repo / PACKAGE / "codex-skills").glob("*/SKILL.md")
    }
    if skills != {*OPERATIONS, *CONVENTIONS}:
        errors.append(f"codex-skills: unexpected inventory {sorted(skills)}")
    return errors


def validate(repo: Path) -> list[str]:
    return [
        *marketplace_errors(repo),
        *manifest_errors(repo),
        *package_errors(repo),
        *repository_errors(repo),
        *generated_errors(repo),
    ]


def main() -> int:
    errors = validate(Path.cwd())
    if errors:
        print("\n".join(f"error: {error}" for error in errors), file=sys.stderr)
        return 1
    print(
        "OK: marketplaces, manifests, resources, READMEs and generated skills are valid"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
