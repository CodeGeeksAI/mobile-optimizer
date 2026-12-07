"""Build, validation and release scripts under .github/scripts."""

import json
import shutil
from pathlib import Path

import pytest

import build_codex
import bump_version
import release_labels
import validate_plugin

REPO = Path(__file__).resolve().parents[3]
COPIED = (
    ".claude-plugin",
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
    assert versions == {bump_version.bump(before, "minor")}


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
