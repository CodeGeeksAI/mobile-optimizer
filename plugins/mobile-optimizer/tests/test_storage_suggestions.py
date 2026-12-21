import pytest

from fakes import FakePhone
from mobopt.android import browser, storage_suggestions
from mobopt.android.file_filters import Criteria
from mobopt.render import to_markdown


@pytest.mark.parametrize("partial", [False, True])
def test_suggestions_cover_confirmed_public_files_once(monkeypatch, partial):
    large = storage_suggestions.LARGE_VIDEO_BYTES
    lines = [
        f"{large}\t1700000000\t/sdcard/WhatsApp/Media/large.mp4",
        f"{large}\t1700000000\t/sdcard/WhatsApp/Media/large.mp4",
        "100\t1700000000\t/sdcard/Movies/short.mp4",
        "512\t1700000000\t/sdcard/Pictures/Screenshots/demo.png",
        "512\t1700000000\t/sdcard/Download/Screenshot_uncertain.png",
        f"done:{int(partial)}:/sdcard/",
    ]
    monkeypatch.setattr(browser, "scan_lines", lambda device: iter(lines))
    report = storage_suggestions.measure(FakePhone())
    assert report.data["status"] == ("partial" if partial else "complete")
    groups = report.data["suggestions"]
    assert [(group["kind"], group["count"], group["bytes"]) for group in groups] == [
        ("large-videos", 1, large),
        ("screenshots", 1, 512),
    ]
    for group in groups:
        filtered = browser.scan(
            FakePhone(), criteria=Criteria(**group["criteria"])
        ).data
        assert (filtered["count"], filtered["bytes"]) == (
            group["count"],
            group["bytes"],
        )
    markdown = to_markdown(report)
    assert ("Incomplete coverage" in markdown) == partial
    assert "Occupied" in markdown


def test_suggestions_omit_empty_groups_even_with_gaps(monkeypatch):
    monkeypatch.setattr(browser, "scan_lines", lambda device: iter(["done:1:/sdcard/"]))
    report = storage_suggestions.measure(FakePhone())
    assert report.data["suggestions"] == []
    assert report.data["status"] == "partial"
