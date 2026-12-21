"""Classify by shared-storage paths and apply the same criteria to every view."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import PurePosixPath

from mobopt.android.file_dates import check_dates
from mobopt.android.files import category_of
from mobopt.errors import OptimizerError

SOURCES = (
    "camera",
    "screenshots",
    "screen-recordings",
    "whatsapp",
    "whatsapp-business",
    "telegram",
    "downloads",
    "shared",
)
CATEGORIES = (
    "image",
    "camera-photo",
    "screenshot",
    "screen-recording",
    "video",
    "messaging-media",
    "download",
    "document",
    "audio",
    "apk",
    "archive",
    "other",
)
BASE_CATEGORY = {
    "Images": "image",
    "Videos": "video",
    "Documents": "document",
    "Audio": "audio",
    "App installers": "apk",
    "Archives": "archive",
    "Other": "other",
}
MESSAGING_ROOTS = (
    (("android", "media", "com.whatsapp", "whatsapp", "media"), "whatsapp"),
    (("whatsapp", "media"), "whatsapp"),
    (
        ("android", "media", "com.whatsapp.w4b", "whatsapp business", "media"),
        "whatsapp-business",
    ),
    (("whatsapp business", "media"), "whatsapp-business"),
    (("android", "media", "org.telegram.messenger", "telegram"), "telegram"),
    (("telegram",), "telegram"),
)
SCREEN_RECORDINGS = {"screen recordings", "screenrecordings", "screen recorder"}


def classify(path: str) -> dict:
    # /sdcard/… and /storage/ABCD-EF01/… are the two supported scan roots.
    parts = PurePosixPath(path.casefold()).parts
    folders = parts[3:-1] if parts[1] == "storage" else parts[2:-1]
    filename = parts[-1]
    primary = category_of(path)
    base = BASE_CATEGORY[primary]
    categories = [base]
    uncertain = []
    origin = "shared"
    for prefix, source in MESSAGING_ROOTS:
        if folders[: len(prefix)] == prefix:
            origin = source
            categories.append("messaging-media")
            break
    if origin == "shared" and folders:
        if folders[0] in {"download", "downloads"}:
            origin = "downloads"
            categories.append("download")
        elif folders[:2] == ("dcim", "camera") and base in {"image", "video"}:
            origin = "camera"
            if base == "image":
                categories.append("camera-photo")
        else:
            root = folders[0]
            screen_folder = (
                folders[1]
                if root in {"dcim", "pictures", "movies"} and len(folders) > 1
                else root
            )
            if screen_folder == "screenshots" and base == "image":
                origin = "screenshots"
                categories.append("screenshot")
            if (
                screen_folder.replace("_", " ").replace("-", " ") in SCREEN_RECORDINGS
                and base == "video"
            ):
                origin = "screen-recordings"
                categories.append("screen-recording")
    # A name alone is a hint, even when the file is in Downloads or a chat folder.
    if (
        base == "image"
        and origin != "screenshots"
        and filename.startswith("screenshot")
    ):
        uncertain.append("screenshot")
    if (
        base == "video"
        and origin != "screen-recordings"
        and (
            filename.replace(" ", "")
            .replace("_", "")
            .replace("-", "")
            .startswith("screenrecord")
        )
    ):
        uncertain.append("screen-recording")
    return dict(
        category=primary, origin=origin, categories=categories, uncertain=uncertain
    )


@dataclass(frozen=True)
class Criteria:
    source: str | None = None
    category: str | None = None
    name: str = ""
    exact_name: bool = False
    min_bytes: int | None = None
    max_bytes: int | None = None

    date_from: str | None = None
    date_to: str | None = None
    date_basis: str = "auto"
    exclude_month: int | None = None
    exclude_year: int | None = None
    largest: int | None = None
    latest: int | None = None

    @property
    def limit(self):
        return self.largest or self.latest

    def rank(self, file):
        if self.latest:
            # Date evidence takes precedence. Break same-day ties by time.
            evidence = file["date"]
            stamp = file["modified"] * 1000
            if evidence["source"] in {"capture", "acquisition"}:
                stamp = file.get("captured_ms", stamp)
            elif evidence["source"] == "download-record":
                stamp = file.get("downloaded_ms", stamp)
            return -int(evidence["day"].replace("-", "")), -stamp, file["path"]
        return -file["size"], file["path"]

    def __post_init__(self):
        if self.largest is not None and self.latest is not None:
            raise OptimizerError("choose either largest or latest")
        for limit in (self.largest, self.latest):
            if limit is not None and (type(limit) is not int or not 1 <= limit <= 9999):
                raise OptimizerError("choose a file count from 1 through 9999")
        check_dates(self.date_from, self.date_to, self.date_basis)
        if self.exclude_year is not None and (
            type(self.exclude_year) is not int or not 1 <= self.exclude_year <= 9999
        ):
            raise OptimizerError("choose a valid calendar year to exclude")
        if self.exclude_month is not None and (
            type(self.exclude_month) is not int or not 1 <= self.exclude_month <= 12
        ):
            raise OptimizerError("choose a month from 1 through 12 to exclude")
        if self.source is not None and self.source not in SOURCES:
            raise OptimizerError("choose an available file source")
        if self.category is not None and self.category not in CATEGORIES:
            raise OptimizerError("choose an available file category")
        if not isinstance(self.name, str) or type(self.exact_name) is not bool:
            raise OptimizerError("provide a filename and a boolean exact-name setting")
        for bound in (self.min_bytes, self.max_bytes):
            if bound is not None and (type(bound) is not int or not 0 <= bound < 2**64):
                raise OptimizerError("size bounds must be nonnegative whole bytes")
        if (
            self.min_bytes is not None
            and self.max_bytes is not None
            and self.min_bytes > self.max_bytes
        ):
            raise OptimizerError("minimum size must be at most the maximum size")

    def report(self) -> dict:
        fields = asdict(self)
        if self.largest is None:
            del fields["largest"]
        if self.latest is None:
            del fields["latest"]
        return fields

    def match(self, path: str, size: int, classified: dict) -> str:
        if self.min_bytes is not None and size < self.min_bytes:
            return "excluded"
        if self.max_bytes is not None and size > self.max_bytes:
            return "excluded"
        if self.name:
            name = self.name.casefold()
            filename = PurePosixPath(path.casefold()).name
            if self.exact_name:
                exact = filename == name or (
                    not PurePosixPath(name).suffix
                    and PurePosixPath(filename).stem == name
                )
                if not exact:
                    return "excluded"
            elif name not in filename:
                return "excluded"
        if self.source is not None and self.source != classified["origin"]:
            return "excluded"
        if self.category is None or self.category in classified["categories"]:
            return "match"
        if self.category in classified["uncertain"]:
            return "uncertain"
        return "excluded"
