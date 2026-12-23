"""Calendar dates and their evidence. Never infer message delivery from files."""

from __future__ import annotations

import re
from datetime import date
from pathlib import PurePosixPath

from mobopt.android.adb import AdbError
from mobopt.errors import OptimizerError

BASES = (
    "auto",
    "capture",
    "acquisition",
    "app-file",
    "download",
    "modified",
    "filename",
    "message",
)
MESSAGE_WARNING = "Message dates are unavailable. An app file date cannot prove when a message was received."
# Match the indexed path and size, plus mtime for MediaStore. Never join by basename.
QUERIES = (
    "content query --uri content://media/external/file --projection datetaken:_size:date_modified:_data --where 'datetaken > 0'",
    "content query --uri content://downloads/all_downloads --projection lastmod:total_bytes:status:_data --where 'status=200'",
)
ROW = re.compile(
    r"Row: [0-9]+ (?:datetaken=([0-9]+), _size=([0-9]+), date_modified=([0-9]+)|"
    r"lastmod=([0-9]+), total_bytes=([0-9]+), status=200), _data=(/.+)"
)
STAMP = re.compile(
    r"(?<![0-9])((?:19|20)[0-9]{2})([-_.]?)([0-9]{2})\2([0-9]{2})(?![0-9])"
)


def metadata_rows(device):
    for query in QUERIES:
        try:
            output = device.shell(query, timeout=12)
        except AdbError:
            # Providers may be inaccessible to adb. Unknown dates remain unknown.
            continue
        for line in output.split("\n"):
            if ROW.fullmatch(line):
                yield line


def index_row(index, line):
    row = ROW.fullmatch(line)
    if not row:
        return
    taken, size, modified, downloaded, total, path = row.groups()
    if path.startswith("/storage/emulated/0/"):
        path = "/sdcard/" + path.removeprefix("/storage/emulated/0/")
    key = path, size or total, modified
    stamp = taken or downloaded
    day = local_day(int(stamp) // 1000) if len(stamp) <= 15 else None
    value = (day, int(stamp)) if day else None
    # More than one conflicting row for this path cannot identify this file.
    index[key] = value if index.get(key, value) == value else None


def local_day(seconds):
    try:
        return date.fromtimestamp(seconds).isoformat() if seconds > 0 else None
    except (OSError, OverflowError, ValueError):
        return None


def valid_day(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value
    ):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def check_dates(start, end, basis):
    if basis == "message":
        raise OptimizerError(MESSAGE_WARNING)
    if basis not in BASES:
        raise OptimizerError("choose a supported date basis")
    if any(day is not None and not valid_day(day) for day in (start, end)):
        raise OptimizerError("provide valid calendar dates as YYYY-MM-DD")
    if start and end and start > end:
        raise OptimizerError("start date must be on or before end date")


def default_basis(classified):
    if "messaging-media" in classified["categories"]:
        return "app-file"
    if classified["origin"] == "downloads":
        return "download"
    if classified["origin"] in {"screenshots", "screen-recordings"}:
        return "acquisition"
    if classified["category"] in {"Images", "Videos"}:
        return "capture"
    return "modified"


def resolve(basis, classified, file):
    if basis == "auto":
        basis = default_basis(classified)
    if basis == "modified":
        return local_day(file["modified"]), "modified"
    if basis == "download":
        return file.get("downloaded"), "download-record"
    if basis == "app-file" and "messaging-media" not in classified["categories"]:
        return None, "missing"
    if basis in {"capture", "acquisition"}:
        if file.get("captured"):
            return file["captured"], basis
        # A chat or download filename can describe the copy, not the original.
        if default_basis(classified) not in {"capture", "acquisition"}:
            return None, "missing"
    matches = STAMP.findall(PurePosixPath(file["path"]).stem)
    if matches:
        days = {f"{year}-{month}-{day}" for year, _, month, day in matches}
        if len(days) != 1 or not valid_day(next(iter(days))):
            return None, "invalid-filename"
        return days.pop(), "filename" if basis == "filename" else f"{basis}-filename"
    if basis == "app-file":
        return local_day(file["modified"]), "app-modified"
    return None, "missing"


def evaluate(criteria, file, classified):
    match = criteria.match(file["path"], file["size"], classified)
    if match == "excluded":
        return match, None
    if not (
        criteria.date_from
        or criteria.date_to
        or criteria.date_basis != "auto"
        or criteria.exclude_month
        or criteria.exclude_year
        or criteria.latest
    ):
        # A plain format list displays modification dates. Missing timestamps
        # must not drop files when the owner didn't constrain the date.
        if criteria.extensions:
            day = local_day(file["modified"])
            return match, {"day": day, "source": "modified" if day else "missing"}
        return match, None
    day, source = resolve(criteria.date_basis, classified, file)
    # Android can index a camera photo in Downloads without a download
    # record. A library search may use its capture, never as a download date.
    if (
        criteria.category in {"photo", "image"}
        and "photo" in classified["categories"]
        and criteria.date_basis == "auto"
        and not criteria.source
        and source == "download-record"
        and not day
        and file.get("captured")
    ):
        day, source = resolve("capture", classified, file)
    evidence = {"day": day, "source": source}
    if not valid_day(day):
        return "uncertain", {
            "day": None,
            "source": "invalid-filename" if source == "invalid-filename" else "missing",
        }
    if (
        (criteria.date_from and day < criteria.date_from)
        or (criteria.date_to and day > criteria.date_to)
        or criteria.exclude_month == int(day[5:7])
        or criteria.exclude_year == int(day[:4])
    ):
        return "excluded", None
    return match, evidence
