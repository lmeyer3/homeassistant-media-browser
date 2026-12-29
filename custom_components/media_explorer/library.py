"""Read local media folders, including the metadata core's media source omits.

Everything here does blocking I/O and must run in the executor.
"""

from collections.abc import Container, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
import heapq
import mimetypes
import os
from pathlib import Path
import re
from typing import Any

from homeassistant.util import raise_if_invalid_path

from .const import LOCAL_PREFIX

MEDIA_TYPES = ("image", "video", "audio")
MAX_RECURSIVE_ITEMS = 5000


class InvalidMediaId(ValueError):
    """The media ID does not point inside a configured media folder."""


class ProtectedFolder(Exception):
    """The folder must not be deleted."""


@dataclass
class FolderContents:
    """What deleting a folder would remove."""

    is_link: bool = False
    media: list[Path] = field(default_factory=list)
    other: int = 0


def is_local(media_id: str) -> bool:
    """Return if the ID belongs to Home Assistant's local media folders."""
    return media_id == LOCAL_PREFIX or media_id.startswith(f"{LOCAL_PREFIX}/")


def parse_id(media_dirs: Mapping[str, str], media_id: str) -> tuple[str, str]:
    """Split a local media ID into its media dir name and relative location."""
    if not is_local(media_id):
        raise InvalidMediaId("Not a local media ID")
    dir_id, _, location = media_id[len(LOCAL_PREFIX) + 1 :].partition("/")
    if dir_id not in media_dirs:
        raise InvalidMediaId("Unknown media folder")
    check_location(location)
    return dir_id, location


def check_location(location: str) -> None:
    """Raise if a relative path leaves its media folder or is hidden."""
    try:
        raise_if_invalid_path(location)
    except ValueError as err:
        raise InvalidMediaId("Invalid path") from err
    # Hidden files are never listed, so do not hand them out by ID either.
    if location.startswith("/") or "\0" in location or any(
        part.startswith(".") for part in location.split("/")
    ):
        raise InvalidMediaId("Invalid path")


def media_type(name: str) -> tuple[str, str] | None:
    """Return (type, mime type) if the file name is one Home Assistant serves."""
    mime, _ = mimetypes.guess_type(name)
    if not mime or (kind := mime.split("/")[0]) not in MEDIA_TYPES:
        return None
    return kind, mime


def _scan(path: str, media_id: str) -> Iterator[tuple[dict[str, Any], os.DirEntry]]:
    with os.scandir(path) as entries:
        for entry in entries:
            if entry.name.startswith("."):
                continue
            try:
                is_dir = entry.is_dir()
                kind = None if is_dir else media_type(entry.name)
                if not is_dir and (kind is None or not entry.is_file()):
                    continue
                stat = entry.stat()
            except OSError:  # Broken link, or removed while scanning
                continue
            item: dict[str, Any] = {
                "id": f"{media_id}/{entry.name}",
                "title": entry.name,
                "type": "folder",
                "mtime": stat.st_mtime,
            }
            if kind:
                item.update(type=kind[0], mime=kind[1], size=stat.st_size)
            yield item, entry


def list_folder(path: Path, media_id: str) -> list[dict[str, Any]]:
    """List the direct children of a folder."""
    return [item for item, _ in _scan(str(path), media_id.rstrip("/"))]


def is_media_file(path: Path) -> bool:
    """Return if this is an existing file that would be listed."""
    return media_type(path.name) is not None and path.is_file()


def missing_folders(folders: Mapping[str, Path]) -> set[str]:
    """Return the IDs of the folders that do not exist."""
    return {media_id for media_id, path in folders.items() if not path.is_dir()}


def _walk(path: Path, media_id: str) -> Iterator[dict[str, Any]]:
    """Yield all files below a folder."""
    root = media_id.rstrip("/")
    pending = [(str(path), root)]
    seen: set[tuple[int, int]] = set()
    while pending:
        folder, folder_id = pending.pop()
        try:
            stat = os.stat(folder)
            # Guard against symlink loops
            if (stat.st_dev, stat.st_ino) in seen:
                continue
            seen.add((stat.st_dev, stat.st_ino))
            for item, entry in _scan(folder, folder_id):
                if item["type"] == "folder":
                    pending.append((entry.path, item["id"]))
                    continue
                item["folder"] = folder_id[len(root) + 1 :]
                yield item
        except OSError:  # Unreadable subfolder: show the rest
            if folder_id == root:
                raise


def list_recursive(
    path: Path, media_id: str, keep: Container[str] = ()
) -> tuple[list[dict[str, Any]], bool]:
    """List all files below a folder, and if older ones had to be left out.

    Files with an ID in keep are never left out.
    """
    items = list(_walk(path, media_id))
    if len(items) <= MAX_RECURSIVE_ITEMS:
        return items, False
    items.sort(key=lambda item: (item["id"] in keep, item["mtime"]), reverse=True)
    return items[:MAX_RECURSIVE_ITEMS], True


def latest_files(
    folders: Mapping[str, Path], count: int, kind: str, recursive: bool
) -> list[dict[str, Any]]:
    """Return the newest files of one type, or "all", in the folders by ID."""

    def _files() -> Iterator[dict[str, Any]]:
        for media_id, path in folders.items():
            try:
                yield from _walk(path, media_id) if recursive else list_folder(
                    path, media_id
                )
            except OSError:  # One of several media folders is not there
                if len(folders) == 1:
                    raise

    kinds = MEDIA_TYPES if kind == "all" else (kind,)
    files = (item for item in _files() if item["type"] in kinds)
    return heapq.nlargest(count, files, key=lambda item: item["mtime"])


def _mount_points() -> list[Path]:
    """Return where drives and shares are mounted, as far as the system tells."""
    try:
        text = Path("/proc/self/mountinfo").read_text(errors="surrogateescape")
    except OSError:  # Not Linux
        return []
    return [
        # Spaces and the like are written as octal numbers
        Path(re.sub(r"\\([0-7]{3})", lambda code: chr(int(code[1], 8)), fields[4]))
        for line in text.splitlines()
        if len(fields := line.split(" ")) > 4
    ]


def inspect_folder(path: Path, protected: Iterable[str]) -> FolderContents:
    """Return what deleting a folder would remove, or refuse it.

    Raises ProtectedFolder if it holds a protected path or another file system,
    such as a mounted network share.
    """
    if not path.is_dir():
        raise NotADirectoryError(path)
    if path.is_symlink():
        return FolderContents(is_link=True)  # Only the link would go
    real = path.resolve()
    if any(Path(other).resolve().is_relative_to(real) for other in protected):
        raise ProtectedFolder
    # A folder of the same drive can be mounted too, which st_dev does not show
    if any(mount.is_relative_to(real) for mount in _mount_points()):
        raise ProtectedFolder
    device = path.parent.stat().st_dev

    def _raise(err: OSError) -> None:
        raise err  # Do not understate what is inside

    contents = FolderContents()
    for folder, _, files in os.walk(path, onerror=_raise):
        if os.stat(folder).st_dev != device:
            raise ProtectedFolder
        for name in files:
            if name.startswith(".") or media_type(name) is None:
                contents.other += 1
            else:
                contents.media.append(Path(folder, name))
    return contents
