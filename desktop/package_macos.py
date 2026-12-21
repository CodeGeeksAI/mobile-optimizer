"""Build the Apple Silicon application. Distribution signing is a separate step."""

from pathlib import Path
import hashlib
import platform
import shutil
import subprocess
import tempfile

DESKTOP = Path(__file__).resolve().parent
TARGET = DESKTOP / "src-tauri/target"
APP = TARGET / "release/bundle/macos/Mobile Optimizer.app"
PLUGIN = DESKTOP.parent / "plugins/mobile-optimizer"
ENGINE = Path("Contents/Resources/engine")
PYTHON = Path("runtime/bin/python3.13")
URL = (
    "https://github.com/astral-sh/python-build-standalone/releases/download/20261110/"
    "cpython-3.13.18%2B20261110-aarch64-apple-darwin-pgo%2Blto-full.tar.zst"
)
SHA256 = "11c316dfa24e1184e91de3c1434ed1d3e986c30b2d7a0273257067efe611a677"


def install_runtime(engine: Path) -> None:
    # The full distribution includes licenses for the statically linked libraries.
    archive = TARGET / "cpython-3.13.18.tar.zst"
    if not archive.exists():
        subprocess.run(
            ["curl", "-q", "-fsSL", "--proto", "=https", "-o", archive, URL],
            check=True,
        )
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        archive.unlink()
        raise SystemExit(
            "Unexpected Python archive checksum. Check the source and retry."
        )
    with tempfile.TemporaryDirectory() as work:
        subprocess.run(
            [
                "/usr/bin/tar",
                "-xf",
                archive,
                "-C",
                work,
                "python/licenses",
                "python/install/bin/python3.13",
                "python/install/lib/python3.13",
            ],
            check=True,
        )
        python = Path(work) / "python"
        shutil.copytree(python / "licenses", engine / "licenses")
        executable = engine / PYTHON
        executable.parent.mkdir(parents=True)
        shutil.copyfile(python / "install/bin/python3.13", executable)
        executable.chmod(0o755)
        stdlib = Path("lib/python3.13")
        shutil.copytree(
            python / "install" / stdlib,
            engine / "runtime" / stdlib,
            ignore=shutil.ignore_patterns(
                "__pycache__",
                "test",
                "tests",
                "ensurepip",
                "idlelib",
                "tkinter",
                "site-packages",
                "config-*",
                "*.so",
            ),
        )
        (engine / "licenses/README.txt").write_text(
            "Mobile Optimizer includes CPython 3.13.18 with the libraries licensed "
            "here. The bundle omits developer tools, tests, optional extensions "
            f"and third-party packages. Source distribution: {URL}\n"
        )


def main() -> None:
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        raise SystemExit("Build on a native Apple Silicon Mac.")
    subprocess.run(
        ["npm", "run", "tauri", "build", "--", "--ci", "--no-sign", "--", "--locked"],
        cwd=DESKTOP,
        check=True,
    )
    engine = APP / ENGINE
    for folder, pattern in [("scripts", "*.py"), ("data", "*.json")]:
        for source in (PLUGIN / folder).rglob(pattern):
            dest = engine / source.relative_to(PLUGIN)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
    install_runtime(engine)
    shutil.copyfile(DESKTOP.parent / "LICENSE", engine / "LICENSE")
    for path in [engine / PYTHON, APP]:
        subprocess.run(
            ["codesign", "--force", "--sign", "-", "--options", "runtime", path],
            check=True,
        )
    print(f"Development build (ad hoc only): {APP}")


if __name__ == "__main__":
    main()
