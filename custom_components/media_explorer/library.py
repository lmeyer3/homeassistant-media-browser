"""Read local media folders, including the metadata core's media source omits.

Everything here does blocking I/O and must run in the executor.
"""

from collections.abc import Iterator, Mapping
import mimetypes
import os
from pathlib import Path
from typing import Any

from homeassistant.util import raise_if_invalid_path

from .const import LOCAL_PREFIX

MEDIA_TYPES = ("image", "video", "audio")
MAX_RECURSIVE_ITEMS = 5000


class InvalidMediaId(ValueError):
    """The media ID does not point inside a configured media folder."""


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
    try:
        raise_if_invalid_path(location)
    except ValueError as err:
        raise InvalidMediaId("Invalid path") from err
    # Hidden files are never listed, so do not hand them out by ID either.
    if location.startswith("/") or "\0" in location or any(
        part.startswith(".") for part in location.split("/")
    ):
        raise InvalidMediaId("Invalid path")
    return dir_id, location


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


def list_recursive(path: Path, media_id: str) -> tuple[list[dict[str, Any]], bool]:
    """List all files below a folder, and if older ones had to be left out."""
    items: list[dict[str, Any]] = []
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
                items.append(item)
        except OSError:  # Unreadable subfolder: show the rest
            if folder_id == root:
                raise
    if len(items) <= MAX_RECURSIVE_ITEMS:
        return items, False
    items.sort(key=lambda item: item["mtime"], reverse=True)
    return items[:MAX_RECURSIVE_ITEMS], True
