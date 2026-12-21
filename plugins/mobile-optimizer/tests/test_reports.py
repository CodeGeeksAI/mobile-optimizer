"""Read-only reports: rendering, parsing of adb output, storage, performance, health."""

import json

import pytest

from fakes import FakePhone, fixture
from mobopt import cli
from mobopt.android import disk, files, health, performance, storage
from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError
from mobopt.render import BYTES, Column, Report, Table, human_size, to_json, to_markdown

GIGABYTE = 1024**3


def test_human_size_uses_binary_units():
    assert human_size(0) == "0 B"
    assert human_size(1536) == "1.5 KB"
    assert human_size(5 * GIGABYTE) == "5.0 GB"


def test_markdown_escapes_pipes_and_aligns_sizes():
    report = Report(
        "Title",
        [Table("Files", [Column("Path"), Column("Size", BYTES)], [["a|b", 2048]])],
    )
    text = to_markdown(report)
    assert "| a\\|b | 2.0 KB |" in text
    assert "| --- | ---: |" in text


def test_empty_table_says_so_and_json_keeps_raw_numbers():
    empty = Report("Title", [Table("Files", [Column("Path")], [])], ["a note"])
    assert "Nothing found." in to_markdown(empty)
    full = Report("Title", [Table("Files", [Column("Size", BYTES)], [[2048]])])
    assert json.loads(to_json(full))["tables"][0]["rows"] == [[2048]]


def test_diskstats_categories_and_package_sizes():
    stats = disk.parse_diskstats(fixture("diskstats.txt"))
    assert stats.categories["Videos"] == 51563585536
    assert stats.categories["App Cache"] == 1033076224
    upday = stats.packages["de.axelspringer.yana.zeropage"]
    assert (upday.app, upday.data, upday.cache) == (44994048, 1288490188, 41984)
    assert upday.total == 44994048 + 1288490188 + 41984


def test_data_partition_is_read_from_df_in_bytes():
    assert disk.data_partition(FakePhone()) == (235730924 * 1024, 129391136 * 1024)
    with pytest.raises(AdbError):
        disk.data_partition(FakePhone(outputs={"df -k /data": "df: /data: denied\n"}))


def test_list_files_skips_lines_that_are_not_file_records():
    phone = FakePhone()
    phone.shell = lambda command, **options: (
        "10\t1700000000\t/sdcard/a b.jpg\nfind: /sdcard/x: Permission denied\n"
    )
    assert files.list_files(phone) == [
        files.PhoneFile(10, 1700000000, "/sdcard/a b.jpg")
    ]


def test_files_outside_shared_storage_are_never_removed():
    phone = FakePhone()
    for path in ("/data/system/packages.xml", "/sdcard/../data/x", "relative.txt"):
        with pytest.raises(OptimizerError):
            files.remove_paths(phone, [path], files.REMOVE_FILE)
    assert phone.commands == []


def test_remove_paths_quotes_names_and_reports_survivors():
    phone = FakePhone(
        files={"/sdcard/it's here.tmp": b"1", "/sdcard/locked.tmp": b"22"}
    )
    phone.undeletable.add("/sdcard/locked.tmp")
    survivors = files.remove_paths(phone, list(phone.files), files.REMOVE_FILE)
    assert survivors == ["/sdcard/locked.tmp"]
    assert list(phone.files) == ["/sdcard/locked.tmp"]


def test_category_follows_the_extension_whatever_its_case():
    assert files.category_of("/sdcard/DCIM/IMG.JPG") == files.IMAGES
    assert files.category_of("/sdcard/Movies/clip.mp4") == files.VIDEOS
    assert files.category_of("/sdcard/notes") == files.OTHER


def test_storage_report_ranks_files_types_and_folders():
    phone = FakePhone(
        files={
            "/sdcard/DCIM/Camera/big.mp4": b"v" * 900,
            "/sdcard/DCIM/Camera/photo.jpg": b"p" * 300,
            "/sdcard/DCIM/Camera/2020/old.jpg": b"p" * 50,
            "/sdcard/Download/doc.pdf": b"d" * 100,
        }
    )
    report = storage.storage_report(phone, "/sdcard", top=2)
    tables = {table.title: table.rows for table in report.tables}
    assert tables["Files in /sdcard/ by type"] == [
        ["Videos", 1, 900],
        ["Images", 2, 350],
        ["Documents", 1, 100],
    ]
    assert tables["Heaviest folders in /sdcard/"][0] == ["/sdcard/DCIM/Camera", 3, 1250]
    assert [row[0] for row in tables["2 largest files in /sdcard/"]] == [
        "/sdcard/DCIM/Camera/big.mp4",
        "/sdcard/DCIM/Camera/photo.jpg",
    ]
    assert not any(command.startswith(("rm", "rmdir")) for command in phone.commands)

    assert report.data["serial"] == "FAKE123"
    assert report.data["measured_at"].endswith("+00:00")
    assert report.data["files"]["bytes"] == 1350
    assert report.data["android_categories"]["rows"][0] == {
        "name": "Videos",
        "bytes": 51563585536,
    }
    assert "cached Android category estimates" in to_markdown(report)


@pytest.mark.parametrize(
    ("listing", "coverage", "count", "size"),
    [
        ("\nfind exit 0\n", "complete", 0, 0),
        ("find: permission denied\n\nfind exit 1\n", "unavailable", None, None),
        (
            "2048\t1700000000\t/sdcard/b.pdf\nfind: permission denied\n\nfind exit 1\n",
            "partial",
            1,
            2048,
        ),
    ],
)
def test_storage_distinguishes_empty_from_unreadable(listing, coverage, count, size):
    class FixturePhone(FakePhone):
        def shell(self, command, **options):
            if command.startswith("find "):
                return listing
            return super().shell(command, **options)

    phone = FixturePhone(outputs={"dumpsys diskstats": "Permission Denial"})
    report = storage.storage_report(phone, "/sdcard", top=5)
    assert report.data["android_categories"] == {"status": "unavailable", "rows": []}
    measured = report.data["files"]
    assert (measured["status"], measured["count"], measured["bytes"]) == (
        coverage,
        count,
        size,
    )
    assert "did not provide readable cached category estimates" in to_markdown(report)


def test_storage_keeps_android_categories_when_app_array_is_malformed():
    phone = FakePhone(
        outputs={"dumpsys diskstats": "Videos Size: 42\nApp Sizes: [1, broken]"}
    )
    report = storage.storage_report(phone, "/sdcard", top=5)
    assert report.data["android_categories"] == {
        "status": "cached",
        "rows": [{"name": "Videos", "bytes": 42}],
    }


def test_top_memory_reads_only_the_per_process_section():
    rows = performance.parse_top_memory(fixture("meminfo.txt"), 3)
    assert rows == [
        ["system", 615845 * 1024],
        ["com.example.assistant", 474826 * 1024],
        ["com.android.systemui", 394004 * 1024],
    ]
    assert len(performance.parse_top_memory(fixture("meminfo.txt"), 50)) == 6


def test_top_cpu_uses_the_last_sample_and_leaves_out_top_itself():
    rows, summary = performance.parse_top_cpu(fixture("top.txt"), 3)
    assert rows == [
        ["com.google.android.apps.photos", "u0_a299", 73.9, 239 * 1024**2],
        ["com.example.sync:auth", "u0_a159", 10.8, 163 * 1024**2],
        ["com.google.android.providers.media.module", "u0_a279", 8.6, 116 * 1024**2],
    ]
    assert summary == "80% busy of 800% (8 cores)"


def performance_phone(**outputs):
    return FakePhone(
        outputs={
            "cat /proc/meminfo": (
                "MemTotal:       10829468 kB\nMemAvailable:    3068500 kB\n"
                "SwapTotal:       4194300 kB\nSwapFree:         867136 kB\n"
            ),
            "top -b": fixture("top.txt"),
            "dumpsys meminfo": fixture("meminfo.txt"),
            "dumpsys battery": "  level: 85\n  temperature: 305\n  health: 2\n",
            "settings get global": "0.5\nnull\n1.0\n",
            "cat /proc/loadavg": "1.20 0.90 0.70 2/4000 123\n",
            **outputs,
        }
    )


def test_performance_report_is_read_only_and_defaults_unset_animations():
    phone = performance_phone()
    report = performance.report(phone, top=2)
    tables = {table.title: table.rows for table in report.tables}
    assert tables["Memory"] == [
        [10829468 * 1024, 3068500 * 1024, 4194300 * 1024, 867136 * 1024]
    ]
    assert tables["Animation scales"] == [
        ("window_animation_scale", "0.5"),
        ("transition_animation_scale", "1.0"),
        ("animator_duration_scale", "1.0"),
    ]
    assert "Battery temperature: 30.5 C." in report.notes
    assert not phone.sent("settings put") and not phone.sent("am ")


def health_phone(**overrides):
    outputs = {
        "getprop": "green\n1\n2026-10-01\n",
        "date": "2026-11-29 10:00:00\n",
        "settings get secure": "null\n",
        "settings get global": "0\n",
        "pm list packages -3 -i": (
            "package:com.example.chat  installer=com.android.vending\n"
            "package:com.example.byhand  installer=null\n"
        ),
        "dumpsys battery": "  level: 85\n  temperature: 305\n  health: 2\n",
        "cat /proc/uptime": "1728000.55 9000.00\n",
    }
    return FakePhone(outputs={**outputs, **overrides})


def statuses(report):
    return {row[0]: (row[1], row[2]) for row in report.tables[0].rows}


def test_health_of_a_sound_phone():
    checks = statuses(health.health_report(health_phone()))
    assert checks["Verified boot"] == ("green", health.OK)
    assert checks["Bootloader"] == ("locked", health.OK)
    assert checks["Security patch"] == ("2026-10-01 (59 days old)", health.OK)
    assert checks["Apps installed outside a store"] == (
        "com.example.byhand",
        health.INFO,
    )
    assert checks["Days since restart"] == (20, health.INFO)
    assert checks["Free storage"] == ("54%", health.OK)


def test_health_warns_about_unlocked_old_or_exposed_phones():
    phone = health_phone(
        **{
            "getprop": "orange\n0\n2025-01-01\n",
            "settings get global": "1\n",
            "settings get secure": "com.spy/.Service:com.other/.Reader\n",
        }
    )
    checks = statuses(health.health_report(phone))
    assert checks["Verified boot"][1] == health.WARNING
    assert checks["Bootloader"] == ("unlocked", health.WARNING)
    assert checks["Security patch"][1] == health.WARNING
    assert checks["Wireless debugging"] == ("on", health.WARNING)
    assert checks["Accessibility services"] == (
        "com.spy/.Service, com.other/.Reader",
        health.INFO,
    )


def test_cli_reports_a_missing_adb_as_one_line(monkeypatch, capsys):
    monkeypatch.setattr("shutil.which", lambda name: None)
    assert cli.main(["storage"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: adb not found on PATH")


def test_cli_journal_needs_no_phone(capsys):
    assert cli.main(["journal"]) == 0
    assert "Nothing found." in capsys.readouterr().out
