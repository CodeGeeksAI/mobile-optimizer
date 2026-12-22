"""Classify by shared-storage paths and apply the same criteria to every view."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, replace
from pathlib import PurePosixPath

from mobopt.android.file_dates import check_dates
from mobopt.android.files import CATEGORY_EXTENSIONS, IMAGES, category_of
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
    "photo",
    "camera-photo",
    "chat-photo",
    "photo-or-screenshot",
    "media",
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


CHAT_IMAGES = {
    "whatsapp": "whatsapp images",
    "whatsapp-business": "whatsapp business images",
    "telegram": "telegram images",
}
PHOTO_FORMATS = {"jpg", "jpeg", "heic", "heif", "dng"}
CAMERA_NAME = re.compile(r"(?:(?:img|pxl|mvimg|dsc)[_-]?\d+(?:[-_]\d+)*|\d{8}_\d{6})")
WHATSAPP_NAME = re.compile(r"img-\d{8}-wa\d+")
PHOTO_EVIDENCE = {
    "camera-name": "Camera folder and camera filename",
    "camera-capture": "Camera folder and capture metadata",
    "chat-folder": "Chat image folder and photo format",
    "chat-name": "WhatsApp media folder and app filename",
    "capture-name": "Capture metadata and camera filename",
    "screen-folder": "Screenshots folder",
    "screen-hint": "Screenshot hint outside a Screenshots collection",
    "unknown": "Insufficient evidence of photo origin",
}
PHOTO_NOTE = (
    "Photos use JPEG, HEIC, HEIF or DNG with camera or chat evidence. "
    "Elsewhere both a camera filename and capture metadata are required. "
    "No visual content is recognized."
)


def photo_evidence(origin, folders, relative, filename, captured):
    if origin == "screenshots":
        return "screen-folder"
    if re.search(r"screen[ _-]?shot", filename) or "screenshots" in folders:
        return "screen-hint"
    name = PurePosixPath(filename)
    if name.suffix[1:] not in PHOTO_FORMATS:
        return "unknown"
    if origin in CHAT_IMAGES:
        if relative in ((CHAT_IMAGES[origin],), (CHAT_IMAGES[origin], "sent")):
            return "chat-folder"
        if not relative and origin != "telegram" and WHATSAPP_NAME.fullmatch(name.stem):
            return "chat-name"
        return "unknown"
    if WHATSAPP_NAME.fullmatch(name.stem):
        return "unknown"
    camera_name = CAMERA_NAME.fullmatch(name.stem)
    if origin == "camera":
        if camera_name:
            return "camera-name"
        if captured:
            return "camera-capture"
    elif camera_name and captured:
        return "capture-name"
    return "unknown"


def classify(path: str, *, captured: bool = False) -> dict:
    # /sdcard/… and /storage/ABCD-EF01/… are the two supported scan roots.
    parts = PurePosixPath(path.casefold()).parts
    folders = parts[3:-1] if parts[1] == "storage" else parts[2:-1]
    filename = parts[-1]
    primary = category_of(path)
    base = BASE_CATEGORY[primary]
    categories = [base]
    if base in {"image", "video", "audio"}:
        categories.append("media")
    uncertain = []
    relative = ()
    origin = "shared"
    for prefix, source in MESSAGING_ROOTS:
        if folders[: len(prefix)] == prefix:
            origin = source
            relative = folders[len(prefix) :]
            categories.append("messaging-media")
            break
    if origin == "shared" and folders:
        if folders[0] in {"download", "downloads"}:
            origin = "downloads"
            categories.append("download")
        elif folders[:2] == ("dcim", "camera") and base in {"image", "video"}:
            origin = "camera"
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
    result = dict(
        category=primary, origin=origin, categories=categories, uncertain=uncertain
    )
    if base == "image":
        evidence = photo_evidence(origin, folders, relative, filename, captured)
        result["photo_evidence"] = evidence
        if evidence == "screen-hint":
            uncertain.append("screenshot")
        if origin != "screenshots":
            target = uncertain if evidence in {"unknown", "screen-hint"} else categories
            target.append("photo")
            if origin == "camera":
                target.append("camera-photo")
            if origin in CHAT_IMAGES:
                target.append("chat-photo")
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
    return result


def extension(path: str) -> str:
    return PurePosixPath(path).suffix.removeprefix(".").casefold()


class MatchTotals:
    """Count only accepted identities, after any ranking and limit."""

    def __init__(self, extensions=()):
        self.count = self.bytes = 0
        self.formats = {key: {"count": 0, "bytes": 0} for key in extensions}

    def add(self, file):
        self.count += 1
        self.bytes += file["size"]
        if self.formats:
            group = self.formats[extension(file["path"])]
            group["count"] += 1
            group["bytes"] += file["size"]

    def report(self):
        data = {"count": self.count, "bytes": self.bytes}
        if self.formats:
            data["formats"] = {key: group.copy() for key, group in self.formats.items()}
        return data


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
    extensions: tuple[str, ...] = ()
    review_media: bool = False

    @property
    def may_include_images(self):
        if self.category not in {None, "image", "media", "messaging-media", "download"}:
            return False
        return not self.extensions or not CATEGORY_EXTENSIONS[IMAGES].isdisjoint(
            self.extensions
        )

    @property
    def limit(self):
        return self.largest or self.latest

    def before_ranking(self):
        # "Move the two largest images" must review the very same two as
        # "Copy the two largest images" then "Move them". Never fill a
        # position vacated by an uncertain image with a different file.
        if self.review_media and self.category == "image" and self.largest:
            return replace(self, review_media=False)
        return self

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
        if type(self.review_media) is not bool:
            raise OptimizerError("use a boolean for media review")
        if not isinstance(self.extensions, (list, tuple)) or any(
            not isinstance(value, str) or not re.fullmatch(r"\.?\w[\w+-]{0,254}", value)
            for value in self.extensions
        ):
            raise OptimizerError(
                "provide a list of final file extensions, e.g. pdf, zip"
            )
        suffixes = (value.removeprefix(".").casefold() for value in self.extensions)
        object.__setattr__(self, "extensions", tuple(dict.fromkeys(suffixes)))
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
        if not self.review_media:
            del fields["review_media"]
        if self.extensions:
            fields["extensions"] = list(self.extensions)
        else:
            del fields["extensions"]
        if self.largest is None:
            del fields["largest"]
        if self.latest is None:
            del fields["latest"]
        return fields

    def match(self, path: str, size: int, classified: dict) -> str:
        if self.extensions and extension(path) not in self.extensions:
            return "excluded"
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
        if self.category == "photo-or-screenshot":
            if "screenshot" in classified["categories"]:
                return "match"
            category = "photo"
        else:
            category = self.category
        if category is None or category in classified["categories"]:
            if self.review_media and "photo" in classified["uncertain"]:
                return "uncertain"
            return "match"
        if category in classified["uncertain"]:
            return "uncertain"
        return "excluded"
