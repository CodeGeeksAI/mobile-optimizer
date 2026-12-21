"""Stage a matched pair on macOS, then publish only that pair from a separate job."""

from __future__ import annotations

import hashlib
import json
import os
import plistlib
import subprocess
import sys
import tempfile
from pathlib import Path

from validate_plugin import valid_version

APP = Path("desktop/src-tauri/target/release/bundle/macos/Mobile Optimizer.app")


def assets(tag: str) -> tuple[Path, Path]:
    version = tag.removeprefix("v")
    if not valid_version(version) or tag != "v" + version:
        raise ValueError("expected a vMAJOR.MINOR.PATCH tag")
    return (
        Path(f"dist/mobile-optimizer-plugin-{version}.tar.gz"),
        Path(f"dist/mobile-optimizer-macos-arm64-{version}.zip"),
    )


def checksum(path: Path) -> str:
    if not path.is_file() or path.is_symlink() or not path.stat().st_size:
        raise ValueError(f"missing release asset: {path.name}")
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def verify_app(app: Path, version: str) -> None:
    contents = app / "Contents"
    info = plistlib.loads((contents / "Info.plist").read_bytes())
    if (
        info.get("CFBundleIdentifier") != "ai.codegeeks.mobileoptimizer"
        or info.get("CFBundleShortVersionString") != version
        or info.get("CFBundleVersion") != version
    ):
        raise ValueError("wrong app identity or version")
    python = contents / "Resources/engine/runtime/bin/python3.13"
    for path in [python, app]:
        subprocess.run(["codesign", "--verify", "--strict", path], check=True)
        signature = subprocess.check_output(
            ["codesign", "--display", "--verbose=4", path],
            stderr=subprocess.STDOUT,
            text=True,
        )
        if "\nAuthority=Developer ID Application: " not in signature:
            raise ValueError("Developer ID Application signature required")
    subprocess.run(["xcrun", "stapler", "validate", app], check=True)
    subprocess.run(["spctl", "--assess", "--type", "execute", app], check=True)


def stage(tag: str) -> None:
    plugin, installer = assets(tag)
    # Do not expose partial or stale pairs after a failed build or verification.
    plugin.parent.mkdir(exist_ok=True)
    plugin.unlink(missing_ok=True)
    installer.unlink(missing_ok=True)
    if not APP.is_dir():
        raise ValueError("macOS build missing")
    with tempfile.TemporaryDirectory(dir=plugin.parent) as temp:
        work = Path(temp)
        subprocess.run(
            [
                sys.executable,
                ".github/scripts/package_release.py",
                tag,
                work / plugin.name,
            ],
            check=True,
        )
        archive = work / installer.name
        subprocess.run(["ditto", "-c", "-k", "--keepParent", APP, archive], check=True)
        subprocess.run(["ditto", "-x", "-k", archive, work], check=True)
        verify_app(work / APP.name, tag[1:])
        archive.rename(installer)
        (work / plugin.name).rename(plugin)


def gh(*arguments: str) -> str:
    return subprocess.check_output(["gh", *arguments], text=True)


def release(tag: str) -> dict:
    return json.loads(
        gh("release", "view", tag, "--json", "databaseId,isDraft,tagName")
    )


def publish(tag: str, expected: dict) -> None:
    files = assets(tag)
    if {path.name: checksum(path) for path in files} != expected:
        raise ValueError("assets do not match the verified staging job")
    try:
        current = release(tag)
    except subprocess.CalledProcessError:
        # --verify-tag prevents creation of a new tag on a failed lookup.
        gh(
            "release",
            "create",
            tag,
            "--draft",
            "--verify-tag",
            "--title",
            f"Release {tag}",
            "--notes-file",
            "release_notes.md",
        )
        current = release(tag)
    if current["tagName"] != tag:
        raise ValueError("unexpected release tag")
    if current["isDraft"]:
        gh("release", "upload", tag, *(str(path) for path in files), "--clobber")
    remote = json.loads(
        gh("api", "repos/{owner}/{repo}/releases/" + str(current["databaseId"]))
    )
    if (
        remote["tag_name"] != tag
        or {item["name"]: item.get("digest") for item in remote["assets"]} != expected
    ):
        raise ValueError("remote release assets do not match staging")
    if current["isDraft"]:
        gh("release", "edit", tag, "--draft=false", "--verify-tag")


def main(action: str, tag: str) -> None:
    files = assets(tag)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tagged = subprocess.check_output(
        ["git", "rev-parse", f"refs/tags/{tag}^{{commit}}"], text=True
    ).strip()
    if commit != tagged:
        raise ValueError("release checkout must match its tag")
    if action == "stage":
        subprocess.run(["git", "diff", "--exit-code", "--quiet", "HEAD"], check=True)
        stage(tag)
        receipt = {"commit": commit, "files": {p.name: checksum(p) for p in files}}
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print("receipt=" + json.dumps(receipt), file=output)
    elif action == "publish":
        receipt = json.loads(os.environ["RELEASE_RECEIPT"])
        if receipt["commit"] != commit:
            raise ValueError("staged revision does not match tag")
        publish(tag, receipt["files"])
    else:
        raise ValueError("expected stage or publish")


if __name__ == "__main__":
    main(*sys.argv[1:])
