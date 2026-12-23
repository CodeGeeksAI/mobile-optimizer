"""Build, validation and release scripts under .github/scripts."""

import hashlib
import json
import plistlib
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

import build_codex
import bump_version
import release_assets
import release_labels
import validate_plugin

REPO = Path(__file__).resolve().parents[3]
COPIED = (
    ".claude-plugin",
    ".github/scripts",
    "desktop/package.json",
    "desktop/package-lock.json",
    "desktop/src-tauri/Cargo.toml",
    "desktop/src-tauri/Cargo.lock",
    ".agents",
    "plugins",
    "README.md",
    "LEGGIMI.md",
    "CLAUDE.md",
)


@pytest.fixture
def repo_copy(tmp_path):
    """A private copy of the repository files the scripts read."""
    for name in COPIED:
        source = REPO / name
        (tmp_path / name).parent.mkdir(exist_ok=True, parents=True)
        if source.is_dir():
            shutil.copytree(
                source, tmp_path / name, ignore=shutil.ignore_patterns("__pycache__")
            )
        else:
            shutil.copy(source, tmp_path / name)
    (tmp_path / "AGENTS.md").symlink_to("CLAUDE.md")
    return tmp_path


@pytest.mark.parametrize(
    ("labels", "expected"),
    [
        (["patch_release"], "release_type=patch\nshould_release=true\n"),
        (["bug", "minor_release"], "release_type=minor\nshould_release=true\n"),
        (["major_release"], "release_type=major\nshould_release=true\n"),
        (["documentation", "no_release"], "release_type=none\nshould_release=false\n"),
    ],
)
def test_one_release_label_selects_the_release_type(
    tmp_path, monkeypatch, labels, expected
):
    output = tmp_path / "github-output"
    monkeypatch.setenv("PR_LABELS", json.dumps(labels))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    assert release_labels.main() == 0
    assert output.read_text() == expected


@pytest.mark.parametrize(
    "labels",
    [
        [],
        ["documentation", "minor-release", "PATCH_RELEASE"],
        ["major_release", "minor_release"],
        ["patch_release", "no_release"],
    ],
)
def test_missing_or_conflicting_release_labels_fail(
    tmp_path, monkeypatch, capsys, labels
):
    output = tmp_path / "github-output"
    monkeypatch.setenv("PR_LABELS", json.dumps(labels))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    assert release_labels.main() == 1
    assert not output.exists()
    assert "Choose exactly one release label" in capsys.readouterr().err


def test_version_bumps_follow_semver():
    assert bump_version.bump("0.1.0", "patch") == "0.1.1"
    assert bump_version.bump("0.1.9", "minor") == "0.2.0"
    assert bump_version.bump("0.9.9", "major") == "1.0.0"
    with pytest.raises(ValueError):
        bump_version.bump("0.1.0", "huge")


def test_bump_rewrites_both_manifests_together(repo_copy, monkeypatch):
    monkeypatch.chdir(repo_copy)
    monkeypatch.setattr("sys.argv", ["bump_version.py", "minor"])
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    before = validate_plugin.load(validate_plugin.MANIFESTS[0])["version"]
    assert bump_version.main() == 0
    versions = {
        validate_plugin.load(path)["version"] for path in validate_plugin.MANIFESTS
    }
    new = bump_version.bump(before, "minor")
    assert versions == {new}
    assert len(bump_version.desktop_updates(new, new)) == 4


def test_the_repository_is_valid_and_its_codex_skills_are_fresh():
    assert validate_plugin.validate(REPO) == []
    assert build_codex.main(["--check"], repo=REPO) == 0


def test_editing_a_command_makes_the_generated_skill_stale(repo_copy):
    command = repo_copy / build_codex.PACKAGE / "commands" / "mobile-health.md"
    command.write_text(command.read_text() + "\nOne more rule.\n")
    assert build_codex.main(["--check"], repo=repo_copy) == 1
    assert build_codex.main([], repo=repo_copy) == 0
    assert build_codex.main(["--check"], repo=repo_copy) == 0


def test_codex_adaptation_translates_host_constructs(repo_copy):
    package = repo_copy / build_codex.PACKAGE
    source = package / "commands" / "mobile-doctor.md"
    adapted = build_codex.adapt(
        "Read [[mobile-optimizer]], use `$ARGUMENTS`, run /mobile-cleanup and "
        '"${CLAUDE_PLUGIN_ROOT}/scripts/mobile_optimizer.py".',
        package,
        source,
    )
    assert adapted == (
        "Read $mobile-optimizer, use `INVOCATION_INPUT`, run $mobile-cleanup and "
        '"${MOBILE_OPTIMIZER_PLUGIN_ROOT}/scripts/mobile_optimizer.py".'
    )
    for broken in ("run /mobile-teleport", "open ${CLAUDE_PLUGIN_ROOT}/missing.py"):
        with pytest.raises(build_codex.InvalidSource):
            build_codex.adapt(broken, package, source)


def test_a_readme_that_misses_a_command_fails_validation(repo_copy):
    readme = repo_copy / "LEGGIMI.md"
    readme.write_text(readme.read_text().replace("/mobile-health", "/mobile-salute"))
    errors = validate_plugin.validate(repo_copy)
    assert any(
        error.startswith("LEGGIMI.md: must document exactly") for error in errors
    )


def test_desktop_mismatch_stops_before_writing_manifests(repo_copy, monkeypatch):
    monkeypatch.chdir(repo_copy)
    monkeypatch.setattr("sys.argv", ["bump_version.py", "minor"])
    before = [p.read_bytes() for p in validate_plugin.MANIFESTS]
    Path("desktop/package.json").write_text('{"version":"9.9.9"}')
    assert bump_version.main() == 1
    assert [p.read_bytes() for p in validate_plugin.MANIFESTS] == before


@pytest.fixture
def tagged(repo_copy, monkeypatch):
    """No remotes, hooks, user configuration, system signing tools or GitHub token."""
    monkeypatch.chdir(repo_copy)
    for name in (
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "GIT_DIR",
        "GIT_INDEX_FILE",
        "GIT_WORK_TREE",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    version = validate_plugin.load(validate_plugin.MANIFESTS[0])["version"]
    subprocess.run(["git", "init", "-q"], check=True)
    subprocess.run(["git", "add", "."], check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=Tester",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "fixture",
        ],
        check=True,
    )
    subprocess.run(["git", "tag", "v" + version], check=True)
    monkeypatch.setenv("GITHUB_OUTPUT", str(repo_copy / "out"))
    return "v" + version


def fake_mac(monkeypatch, version, *, signed=True):
    """Fake platform tools only. Use real archives and the production version gate."""
    info = release_assets.APP / "Contents/Info.plist"
    info.parent.mkdir(parents=True)
    info.write_bytes(
        plistlib.dumps(
            {
                "CFBundleIdentifier": "ai.codegeeks.mobileoptimizer",
                "CFBundleShortVersionString": version,
                "CFBundleVersion": version,
            }
        )
    )
    run = subprocess.run

    def simulate(command, **kwargs):
        if command[0] == "ditto":
            if command[1] == "-c":
                with zipfile.ZipFile(command[-1], "w") as archive:
                    archive.write(info, info.relative_to(release_assets.APP.parent))
            else:
                with zipfile.ZipFile(command[-2]) as archive:
                    archive.extractall(command[-1])
        elif command[0] == "codesign":
            text = "\nSignature=adhoc" if signed else "unsigned"
            return subprocess.CompletedProcess(command, 0, stdout=text)
        elif command[0] in ("spctl", "xcrun"):
            return subprocess.CompletedProcess(command, 0)
        else:
            assert command[0] != "gh"
            return run(command, **kwargs)

    monkeypatch.setattr(subprocess, "run", simulate)


@pytest.mark.parametrize("problem", ["build", "version", "unsigned"])
def test_failed_mac_never_stages_a_pair(tagged, monkeypatch, problem):
    if problem != "build":
        fake_mac(
            monkeypatch,
            "0.0.999" if problem == "version" else tagged[1:],
            signed=problem != "unsigned",
        )
    with pytest.raises(ValueError):
        release_assets.main("stage", tagged)
    assert not Path("out").exists()
    assert not any(path.exists() for path in release_assets.assets(tagged))


def test_stage_and_retry_one_draft_with_both_downloads(tagged, monkeypatch):
    fake_mac(monkeypatch, tagged[1:])
    release_assets.main("stage", tagged)
    plugin, installer, sums = release_assets.assets(tagged)
    assert sums.read_text().splitlines() == [
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}"
        for p in (plugin, installer)
    ]
    with tarfile.open(plugin) as archive:
        assert not any("/desktop/" in name for name in archive.getnames())
    assert zipfile.is_zipfile(installer)
    receipt = Path("out").read_text().strip().removeprefix("receipt=")
    monkeypatch.setenv("RELEASE_RECEIPT", receipt)
    records = []
    uploaded = {}
    interrupted = True

    def fake_gh(*args):
        nonlocal interrupted
        if args[0] == "api":
            return json.dumps({"tag_name": tagged, "assets": list(uploaded.values())})
        assert args[2] == tagged
        if args[1] == "view":
            if not records:
                raise subprocess.CalledProcessError(1, args)
            return json.dumps(records[0])
        if args[1] == "create":
            assert "--draft" in args
            records.append({"databaseId": 1, "tagName": tagged, "isDraft": True})
        elif args[1] == "upload":
            assert records[0]["isDraft"]
            for name in args[3:-1]:
                path = Path(name)
                uploaded[path.name] = {
                    "name": path.name,
                    "digest": release_assets.checksum(path),
                }
                if interrupted:
                    interrupted = False
                    raise subprocess.CalledProcessError(1, args)
        elif args[1] == "edit":
            assert "--draft=false" in args and len(uploaded) == 3
            records[0]["isDraft"] = False
        else:
            pytest.fail(str(args))

    monkeypatch.setattr(release_assets, "gh", fake_gh)
    data = installer.read_bytes()
    installer.unlink()
    with pytest.raises(ValueError, match="missing"):
        release_assets.main("publish", tagged)
    installer.write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="do not match"):
        release_assets.main("publish", tagged)
    assert not records
    installer.write_bytes(data)
    with pytest.raises(subprocess.CalledProcessError):
        release_assets.main("publish", tagged)
    assert records[0]["isDraft"] and len(uploaded) == 1
    release_assets.main("publish", tagged)
    release_assets.main("publish", tagged)
    assert len(records) == 1 and not records[0]["isDraft"]
    assert set(uploaded) == {plugin.name, installer.name, sums.name}


def test_finder_metadata_does_not_hide_unexpected_skill_files(repo_copy):
    generated = repo_copy / build_codex.PACKAGE / "codex-skills"
    metadata = generated / ".DS_Store"
    metadata.write_bytes(b"finder")
    assert build_codex.main(["--check"], repo=repo_copy) == 0
    stray = generated / ".unexpected"
    stray.write_text("extra")
    assert build_codex.main(["--check"], repo=repo_copy) == 2
    stray.unlink()
    metadata.unlink()
    metadata.symlink_to("mobile-optimizer/SKILL.md")
    assert build_codex.main(["--check"], repo=repo_copy) == 2


def test_candidate_from_head_without_release_tag(tagged, monkeypatch):
    subprocess.run(["git", "tag", "-d", tagged], check=True)
    fake_mac(monkeypatch, tagged[1:])
    release_assets.main("candidate")
    assert {p.name for p in Path("dist").iterdir()} == {
        "mobile-optimizer-plugin.tar.gz",
        "Mobile-Optimizer-macOS-arm64.zip",
        "SHA256SUMS",
    }
    assert not Path("out").exists()
    assert not subprocess.check_output(["git", "tag"])
