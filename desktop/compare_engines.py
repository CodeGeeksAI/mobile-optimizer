"""Compare the development app's bundled CLI with the standalone plugin on fake ADB."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from package_macos import APP, ENGINE, PLUGIN, PYTHON

SERIAL = "FAKE123"


def check_bundle(source: Path, bundle: Path):
    # A stale build can still pass every sampled workflow.
    for folder, pattern in (("scripts", "*.py"), ("data", "*.json")):
        expected = {p.relative_to(source) for p in (source / folder).rglob(pattern)}
        installed = {p.relative_to(bundle) for p in (bundle / folder).rglob(pattern)}
        assert expected == installed, f"Rebuild the app. Different files in {folder}."
        for path in sorted(expected):
            if (source / path).read_bytes() != (bundle / path).read_bytes():
                raise AssertionError(f"Rebuild the app. Packaged {path} differs.")


def maintenance(run):
    before = run("journal")["entries"]
    # Compare local typed questions with independently supplied host candidates.
    for question, proposal in (
        ("Apri le miniature", dict(action="cleanup", group="thumbnail-cache")),
        ("Show unused apps for 61 days", dict(action="apps", filter="unused", days=61)),
        ("Open performance", dict(action="performance")),
        ("Controlla la batteria", dict(action="health", indicator="battery_condition")),
        (
            "Liberami 10 GB senza toccare le foto",
            dict(action="space", target_bytes=10 * 1024**3, exclude_photos=True),
        ),
    ):
        typed = run(
            "conversations", "ask", "--connected", request={"question": question}
        )
        candidate = dict(version=1, kind="request", **proposal)
        host = run(
            "assistant", "propose", request=dict(question=question, candidate=candidate)
        )
        assert typed["status"] == "maintenance" and host["status"] == "proposed"
        assert typed["proposal"] == host["proposal"] == proposal
        assert host["provider"] is None and "shared" not in host

    invalid = run(
        "assistant",
        "propose",
        request=dict(
            question="Open cleanup",
            candidate=dict(version=1, kind="request", action="cleanup", confirm=True),
        ),
    )
    assert invalid["status"] in {"invalid", "clarify"} and "proposal" not in invalid

    cleanup = run("cleanup", "plan", FAKE_STORAGE="partial")
    assert cleanup["coverage"] == "partial"
    groups = {g["id"]: g for g in cleanup["groups"]}
    empty = groups["empty-folders"]
    assert (empty["count"], empty["bytes"]) == (1, 0)
    assert groups["app-caches"]["coverage"] == "estimated"

    inventory = run("apps", "list", FAKE_SCAN="apps")
    apps = {row["package"]: row for row in inventory["apps"]}
    assert apps["com.example.chat"]["idle_days"] == 60
    assert apps["com.example.news"]["idle_days"] is None
    assert apps["com.android.systemui"]["status"] == "protected"

    performance = run("performance", "report", "--top=2")
    health = run("health", "--summary")
    assert performance["cpu_percent"] == 10 and performance["temperature_c"] is None
    assert health["temperature_c"]["status"] == "unavailable"
    assert health["available_ram_bytes"]["value"] == performance["available_ram_bytes"]
    assert run("journal")["entries"] == before

    package = "com.samsung.android.app.tips"
    for step, expected in (("uninstall", "removed"), ("restore-access", "restored")):
        target = package
        if step == "restore-access":
            recovery = run("journal")["entries"][0]["app_restore"]
            assert recovery["package"] == package
            target = recovery["record"]
            request = run(
                "conversations",
                "ask",
                "--connected",
                request={"question": f"Restore access to {package}"},
            )
            assert request["proposal"] == dict(action=step, record=target)
        args = ["apps", step, target]
        preview = run(*args, FAKE_SCAN="factory-app")
        assert preview["outcome"] == "preview" and preview["package"] == package
        approved = [*args, "--review", preview["review"], "--confirm"]
        result = run(*approved, FAKE_SCAN="factory-app")
        assert result["outcome"] == expected
        run(*approved, code=2, FAKE_SCAN="factory-app")
    entries = run("journal", FAKE_ADB_STATE="absent")["entries"]
    assert entries[2:] == before
    assert [(row["outcome"], row["recovery"]) for row in entries[:2]] == [
        ("restored", False),
        ("removed", False),
    ]

    # Timestamps and plan IDs are unique to each independently created home.
    for report in (performance, health):
        del report["measured_at"]
    return dict(
        cleanup=cleanup["groups"],
        apps=inventory["apps"],
        performance=performance,
        health=health,
    )


def exercise(root: Path, python: Path, engine: Path):
    # A private PATH contains only the fixture and its interpreter. Even if the
    # fixture fails, no host adb, account or real optimizer home is available.
    tools = root / "tools"
    tools.mkdir(parents=True)
    (tools / "adb").symlink_to(PLUGIN / "tests/fixtures/bridge/adb")
    (tools / "python3").symlink_to(sys.executable)
    home = root / "state"
    env = {
        "PATH": str(tools),
        "HOME": str(root),
        "MOBILE_OPTIMIZER_HOME": str(home),
        "FAKE_ADB_STATE": "device",
        "FAKE_SCAN": "transfer",
        "PYTHONDONTWRITEBYTECODE": "1",
    }

    def run(*args, request=None, code=0, **changes):
        result = subprocess.run(
            [
                python,
                "-E",
                "-S",
                "-B",
                engine / "scripts/mobile_optimizer.py",
                "--json",
                "--serial",
                SERIAL,
                *args,
            ],
            cwd=root,
            env={**env, **changes},
            input=json.dumps(request),
            text=True,
            capture_output=True,
            timeout=60,
        )
        assert result.returncode == code, (args, result.stderr)
        if not code:
            return json.loads(result.stdout)["data"]

    assert run("doctor")["status"] == "ready"
    report = run("storage", "--save")
    saved = run("storage", "--saved", FAKE_ADB_STATE="absent")
    assert saved["report"] == report
    answer = run(
        "conversations",
        "ask",
        FAKE_ADB_STATE="absent",
        request={"question": "How much space is free now?"},
    )
    assert answer["measured_at"] == report["measured_at"]
    assert answer["free_bytes"] == report["free_bytes"]
    large = run("files", "scan", FAKE_SCAN="large")
    assert large["count"] == 20000 and large["status"] == "partial" and large["gaps"]
    scan = run("files", "scan")
    assert scan["status"] == "complete"
    selection = run(
        "files",
        "select",
        request=dict(
            serial=SERIAL,
            action="select-matching",
            scan_status=scan["status"],
            files=scan["files"],
        ),
    )
    assert (selection["count"], selection["bytes"]) == (1, 7)
    (item,) = selection["files"]
    assert item["path"] == "/sdcard/DCIM/IMG_20220704.jpg"
    archive = root / "Archive"
    renamed = archive.joinpath(*["unrelated"] * 30, "renamed.jpg")
    renamed.parent.mkdir(parents=True)
    renamed.write_bytes(b"picture")
    timings = {}
    for mode in ("copy", "move"):
        command = ["transfer", "plan", "--mode", mode, "--dest", archive]
        if mode == "move":
            # Outside Camera, this photo needs an individual mark for removal.
            run(*command, request=selection, code=2)
            selection = run(
                "files",
                "select",
                request=dict(
                    serial=SERIAL,
                    action="mark",
                    id=item["id"],
                    files=[item],
                    selection=selection,
                ),
            )
        plan = run(*command, request=selection)
        assert not plan["duplicate_search"]
        assert plan["status"] == "preview" and plan["items"][0]["id"] == item["id"]
        args = ["transfer", "run", "--mode", mode, "--plan", plan["plan"]]
        assert run(*args)["status"] == "dry_run"
        if mode == "copy":
            paused = run(*args, "--confirm", FAKE_TRANSFER_INTERRUPT="yes")
            assert (
                paused["status"] == "paused"
                and paused["items"][0]["removal"] == "retained"
            )
            args[1] = "resume"
            assert run(*args)["status"] == "dry_run"
            assert [p for p in archive.rglob("*") if p.is_file()] == [renamed]
            (entry,) = run("journal")["entries"]
            assert entry["outcome"] == "paused" and entry["selected_bytes"] is None
            assert entry["timings"] == paused["timings"]
        result = run(*args, "--confirm")
        assert result["status"] == "complete"
        (transferred,) = result["items"]
        assert transferred["id"] == item["id"]
        target = Path(transferred["target"])
        assert target == archive / "2022/07" / Path(item["path"]).name
        assert target.read_bytes() == renamed.read_bytes() == b"picture"
        timings[mode] = result["timings"]
        for phases in timings[mode].values():
            assert "search" not in phases

    # The fixture presents a fresh phone file for this separate trash scenario.
    plan = run("delete", "plan", request=selection)
    assert plan["mode"] == "trash" and plan["items"][0]["id"] == item["id"]
    delete = ["delete", "run", "--plan", plan["plan"]]
    assert run(*delete)["status"] == "dry_run"
    run(*delete, "--confirm", code=2)
    assert len(run("journal")["entries"]) == 2
    deleted = run(*delete, "--confirm", "--allow-media")
    assert deleted["removed"] == 1
    record = deleted["items"][0]["record"]
    recovered = root / "Recovered"
    recovered.mkdir()
    for action, target, settings in [
        ("recover", recovered / Path(item["path"]).name, {"FAKE_ADB_STATE": "absent"}),
        ("restore", home / "simulated-restore.jpg", {"FAKE_SCAN": "restore"}),
    ]:
        command = ["trash", action, "--record", record]
        if action == "recover":
            command.extend(["--dest", recovered])
        preview = run(*command, **settings)
        assert preview["status"] == "preview" and preview["path"] == item["path"]
        run(*command, "--confirm", code=2, **settings)
        assert not target.exists()
        approval = ["--confirm", "--review", preview["review"]]
        assert run(*command, *approval, **settings)["status"] == "complete"
        assert target.read_bytes() == b"picture"
        run(*command, *approval, code=2, **settings)

    journal = run("journal", FAKE_ADB_STATE="absent")
    assert journal["summary"]["records"] == journal["summary"]["complete"] == 5
    assert {
        r["action"]: r["timings"] for r in journal["entries"] if "timings" in r
    } == timings
    outcomes = {r["action"]: (r["outcome"], r["removal"]) for r in journal["entries"]}
    assert outcomes == {
        "copy": ("copied", "retained"),
        "move": ("archived", "removed"),
        "trash": ("trashed", "removed"),
        "recover": ("recovered", None),
        "restore": ("restored", None),
    }, outcomes
    assert next(r for r in journal["entries"] if r["action"] == "trash")["recovery"]
    return dict(
        selection=selection,
        gaps=large["gaps"],
        identities=[row["id"] for row in large["files"]],
        outcomes=outcomes,
        **maintenance(run),
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization so that checks are enabled.")
    with tempfile.TemporaryDirectory(prefix="Engine comparison ") as tmp:
        work = Path(tmp).resolve()
        standalone = work / "Standalone plugin"
        shutil.copytree(
            PLUGIN,
            standalone,
            ignore=shutil.ignore_patterns("tests", "__pycache__", ".ruff_cache"),
        )
        check_bundle(standalone, APP / ENGINE)
        reference = exercise(work / "plugin", Path(sys.executable), standalone)
        actual = exercise(work / "app", APP / ENGINE / PYTHON, APP / ENGINE)
        for name, expected in reference.items():
            assert actual[name] == expected, f"Packaged engine mismatch in {name}"
        print(
            "Matched scans, selections, approvals, transfers, journal outcomes, "
            "maintenance reports, typed requests, host proposals and app recovery."
        )
