"""Files in the phone's shared storage: listing, classifying, deleting."""

from __future__ import annotations

import shlex
from dataclasses import dataclass
from pathlib import PurePosixPath

from mobopt.errors import OptimizerError

# /sdcard is a symbolic link: without the final slash `find` lists nothing.
SHARED_STORAGE = "/sdcard/"
# Internal shared storage and removable SD cards.
SHARED_STORAGE_PREFIXES = ("/sdcard/", "/storage/")
STAT_FORMAT = "%s\t%Y\t%n"
LIST_TIMEOUT_SECONDS = 900
REMOVE_BATCH_SIZE = 100
REMOVE_FILE = "rm -f"
REMOVE_EMPTY_FOLDER = "rmdir"
OTHER = "Other"
IMAGES = "Images"
VIDEOS = "Videos"
CATEGORY_EXTENSIONS = {
    IMAGES: {"jpg", "jpeg", "png", "heic", "heif", "gif", "webp", "dng", "bmp"},
    VIDEOS: {"mp4", "mov", "mkv", "3gp", "webm", "avi", "m4v"},
    "Audio": {"mp3", "m4a", "aac", "ogg", "opus", "wav", "flac", "amr"},
    "Documents": {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "epub"},
    "Archives": {"zip", "rar", "7z", "tar", "gz"},
    "App installers": {"apk", "xapk", "apks"},
}
CATEGORY_BY_EXTENSION = {
    extension: category
    for category, extensions in CATEGORY_EXTENSIONS.items()
    for extension in extensions
}
MEDIA_CATEGORIES = {IMAGES, VIDEOS, "Audio"}


@dataclass(frozen=True)
class PhoneFile:
    size: int
    modified: int
    path: str


def category_of(path: str) -> str:
    extension = PurePosixPath(path).suffix.lstrip(".").lower()
    return CATEGORY_BY_EXTENSION.get(extension, OTHER)


def as_folder(path: str) -> str:
    return path.rstrip("/") + "/"


def list_files(device, root: str = SHARED_STORAGE) -> list[PhoneFile]:
    """Every file under `root` with its size and modification time."""
    command = (
        f"find {shlex.quote(as_folder(root))} -type f "
        f"-exec stat -c '{STAT_FORMAT}' {{}} +"
    )
    output = device.shell(command, timeout=LIST_TIMEOUT_SECONDS, tolerate_failure=True)
    files = []
    for line in output.splitlines():
        fields = line.split("\t", 2)
        if len(fields) == 3 and fields[0].isdigit() and fields[1].isdigit():
            files.append(PhoneFile(int(fields[0]), int(fields[1]), fields[2]))
    return files


def require_shared_path(path: str) -> str:
    """Refuse any path outside shared storage before it reaches `rm`."""
    inside = path.startswith(SHARED_STORAGE_PREFIXES)
    if not inside or ".." in PurePosixPath(path).parts:
        raise OptimizerError(f"refusing to touch a path outside shared storage: {path}")
    return path


def remove_paths(device, paths: list[str], remove_command: str) -> list[str]:
    """Remove paths permanently; return the ones that are still there."""
    survivors = []
    for start in range(0, len(paths), REMOVE_BATCH_SIZE):
        batch = paths[start : start + REMOVE_BATCH_SIZE]
        quoted = " ".join(shlex.quote(require_shared_path(path)) for path in batch)
        output = device.shell(
            f"{remove_command} {quoted}; ls -d {quoted} 2>/dev/null",
            tolerate_failure=True,
        )
        survivors.extend(line for line in output.splitlines() if line)
    return survivors
