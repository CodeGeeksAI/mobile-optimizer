"""Files in the phone's shared storage: listing, classifying, deleting."""

from __future__ import annotations

import shlex
import re
from dataclasses import dataclass
from pathlib import PurePosixPath

from mobopt.android.adb import AdbError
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


def _listing_command(root: str) -> str:
    return (
        f"find {shlex.quote(as_folder(root))} -type f "
        f"-exec stat -c '{STAT_FORMAT}' {{}} +"
    )


def _file_record(line: str) -> PhoneFile | None:
    fields = line.split("\t", 2)
    if len(fields) == 3 and fields[0].isdigit() and fields[1].isdigit():
        return PhoneFile(int(fields[0]), int(fields[1]), fields[2])
    return None


def list_files(device, root: str = SHARED_STORAGE) -> list[PhoneFile]:
    """Every file under `root` with its size and modification time."""
    output = device.shell(
        _listing_command(root), timeout=LIST_TIMEOUT_SECONDS, tolerate_failure=True
    )
    return [record for line in output.splitlines() if (record := _file_record(line))]


def scan_files(device, root: str) -> tuple[list[PhoneFile], str]:
    """Read file sizes and distinguish a partial scan from an empty collection."""
    root = as_folder(root)
    # Keep Android diagnostics and find's exit status in the listing. An adb
    # transport failure still aborts the measurement instead of returning files.
    command = _listing_command(root) + r""" 2>&1; printf '\nfind exit %s\n' "$?" """
    output = device.shell(command, timeout=LIST_TIMEOUT_SECONDS)
    listing, _, status = output.rstrip("\n").rpartition("\n")
    scanned = []
    incomplete = status != "find exit 0"
    for line in listing.rstrip("\n").splitlines():
        record = _file_record(line)
        if record and record.path.startswith(root):
            scanned.append(record)
        else:
            incomplete = True
    if incomplete:
        return scanned, "partial" if scanned else "unavailable"
    return scanned, "complete"


def require_shared_path(path: str) -> str:
    """Refuse any path outside shared storage before it reaches `rm`."""
    inside = path.startswith(SHARED_STORAGE_PREFIXES)
    if not inside or ".." in PurePosixPath(path).parts:
        raise OptimizerError(f"refusing to touch a path outside shared storage: {path}")
    return path


def regular_file_condition(path: str) -> str:
    """Return a shell test that excludes links below the public storage root."""
    # The /sdcard entry itself is a platform symlink.
    parts = PurePosixPath(require_shared_path(path)).parts
    checks = [
        f"[ ! -L {shlex.quote(str(PurePosixPath(*parts[:index])))} ]"
        for index in range(3, len(parts) + 1)
    ]
    checks.append(f"[ -f {shlex.quote(path)} ]")
    return " && ".join(checks)


# Keep the platform symlink /sdcard, pin the physical parent below it and
# operate on a single relative name. Never descend into a folder for deletion.
def technical_probe(folder: bool) -> str:
    check = (
        '[ -d "$name" ] && empty=$(find "$name" -maxdepth 0 -empty -print) '
        '&& [ "$empty" = "$name" ]'
        if folder
        else '[ -f "$name" ] && hash=$(sha256sum < "$name")'
    )
    return f"""technical_item() (
    cd -P /sdcard && root=$(pwd -P) || exit 1
    hash=
    parent=${{1%/*}}
    name=./${{1##*/}}
    cd -P "./${{parent#/sdcard}}" && [ "$(pwd -P)" = "$root${{parent#/sdcard}}" ] || exit 1
    [ ! -L "$name" ] && {check} || exit 1
    identity=$(stat -c '%s:%Y:%d:%i:%Z' "$name") || exit 1
    evidence="$identity:${{hash%% *}}"
"""


def technical_batches(items):
    batch, length = [], 0
    for item in items:
        # Keep the whole shell script below the adb argument limit.
        size = len(shlex.quote(item["path"]).encode()) + 180
        if batch and length + size > 6000:
            yield batch
            batch, length = [], 0
        batch.append(item)
        length += size
    if batch:
        yield batch


def technical_snapshot(device, items, *, folder):
    """Keep content and stat evidence local to the measured cleanup plan."""
    for batch in technical_batches(items):
        commands = [technical_probe(folder) + '    echo "$evidence"\n)']
        for item in batch:
            path = shlex.quote(require_shared_path(item["path"]))
            commands.append(f"technical_item {path} || echo unavailable")
        try:
            rows = device.shell("\n".join(commands), timeout=7200).splitlines()
        except AdbError:
            continue
        if len(rows) == len(batch):
            for item, row in zip(batch, rows):
                item["evidence"] = row


def remove_paths(
    device,
    paths: list[str],
    remove_command: str,
    *,
    expected: dict | None = None,
    technical: list[dict] | None = None,
) -> list[str]:
    """Remove paths permanently; return the ones that are still there."""
    if technical is not None:
        from mobopt.android.cleanup import generated_thumbnail, tidy_folder

        folder = remove_command == REMOVE_EMPTY_FOLDER
        allowed = tidy_folder if folder else generated_thumbnail
        if (
            expected is not None
            or remove_command not in {REMOVE_FILE, REMOVE_EMPTY_FOLDER}
            or paths != [item["path"] for item in technical]
            or not all(allowed(require_shared_path(path)) for path in paths)
        ):
            raise OptimizerError("choose generated previews or empty folders only")
        # rmdir also enforces emptiness at the instant of removal.
        script = (
            technical_probe(folder)
            + f"""    [ "$evidence" = "$2" ] &&
    [ ! -L "$name" ] && {remove_command} "$name" && [ ! -e "$name" ]
)"""
        )
        commands = [script]
        for item in technical:
            path = shlex.quote(item["path"])
            evidence = shlex.quote(item["evidence"])
            commands.append(
                f"technical_item {path} {evidence} && echo removed || echo refused"
            )
        rows = device.shell("\n".join(commands), timeout=7200).splitlines()
        if len(rows) != len(paths) or set(rows) - {"removed", "refused"}:
            raise AdbError("removal unconfirmed; reconnect and scan again")
        return [path for path, row in zip(paths, rows) if row == "refused"]
    if expected is not None:
        # Selected-file operations require evidence for exactly one public file.
        # Check again in the same shell as rm to minimize the replacement window.
        from mobopt.android.browser import public_path

        path = expected.get("path")
        digest, identity = expected.get("digest"), expected.get("identity")
        if (
            remove_command != REMOVE_FILE
            or paths != [path]
            or not isinstance(path, str)
            or not public_path(path)
            or not isinstance(digest, str)
            or not re.fullmatch(r"[a-f0-9]{64}", digest)
            or not isinstance(identity, str)
            or not re.fullmatch(r"[0-9]+(:[0-9]+){4}", identity)
        ):
            raise OptimizerError(
                "refusing removal without exact reviewed file evidence"
            )
        quoted = shlex.quote(require_shared_path(path))
        check = regular_file_condition(path)
        command = (
            f"if {check} && hash=$(sha256sum {quoted}) "
            f'&& [ "${{hash%% *}}" = "{digest}" ] '
            f"&& {check} "
            f"""&& [ "$(stat -c '%s:%Y:%d:%i:%Z' {quoted})" = "{identity}" ] """
            f"&& {remove_command} {quoted} && [ ! -e {quoted} ]; "
            "then echo removed; else echo refused; fi"
        )
        result = device.shell(command, timeout=7200).strip()
        if result not in {"removed", "refused"}:
            raise AdbError(
                "removal unconfirmed; reconnect this phone and check the archive"
            )
        return [] if result == "removed" else [path]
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
