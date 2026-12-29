"""Keep deleted files and folders in a hidden trash for a while.

A trash sits on the same drive as the files in it, so deleting and restoring
only rename. Nothing is ever copied between drives, where a failure halfway
could lose files. Usually that is the top of the media folder:

    .media_explorer~trash/<id>.json      where the item was, and since when
    .media_explorer~trash/.<id>/<name>   the item itself

Every user can open any path in a media folder with Home Assistant's own media
commands, which only leave hidden names out of listings. They refuse paths with
a "~" though, however someone got to know them. The dots and random IDs are the
second line of defence.
"""

import asyncio
from collections.abc import Iterator
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
import errno
from itertools import count
import json
import logging
import os
from pathlib import Path
import re
import shutil
import time
from typing import Any
from uuid import uuid4

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, LOCAL_PREFIX
from .library import (
    FolderContents,
    InvalidMediaId,
    ProtectedFolder,
    check_location,
    inspect_folder,
    media_type,
    parse_id,
)
from .thumbnails import ThumbnailCache

_LOGGER = logging.getLogger(__name__)

TRASH_DIR = ".media_explorer~trash"  # The ~ is what keeps other users out
TRASH_MAX_AGE = 30 * 86400  # The panel's texts mention the 30 days
VALID_ID = re.compile(r"[0-9a-f]{32}")


class NoSpace(Exception):
    """The drive is too full to put anything in the trash."""


@dataclass
class TrashItem:
    """A deleted file or folder."""

    trash_id: str
    base: Path  # The folder the trash is in
    location: str  # Where the item was, relative to the base
    is_folder: bool
    deleted: float

    @property
    def content(self) -> Path:
        """Return where the item is now."""
        return self.base / TRASH_DIR / f".{self.trash_id}" / Path(self.location).name


class Trash:
    """The trashes of all media folders."""

    def __init__(self, hass: HomeAssistant, cache: ThumbnailCache) -> None:
        """Initialize the trash."""
        self._hass = hass
        self._cache = cache
        self._lock = asyncio.Lock()
        # Media IDs of further folders with a trash, such as mounted drives
        self._store: Store[list[str]] = Store(hass, 1, f"{DOMAIN}.trash")
        self._extra: list[str] = []

    async def async_load(self) -> None:
        """Load where to look for trashes."""
        self._extra = await self._store.async_load() or []

    async def async_inspect(self, media_id: str) -> FolderContents:
        """Return what deleting a folder would remove, or refuse it."""
        root, location = self._parse(media_id, True)
        return await self._hass.async_add_executor_job(
            lambda: inspect_folder(root / location, self._protected())
        )

    async def async_delete(self, media_id: str, is_folder: bool) -> str:
        """Move a media file or a folder to the trash and return its trash ID.

        Raises NoSpace if the drive is too full even for that.
        """
        root, location = self._parse(media_id, is_folder)
        async with self._lock:
            trash_id, base = await self._hass.async_add_executor_job(
                self._delete, root, location, is_folder
            )
            if base:
                dir_id, _ = parse_id(self._hass.config.media_dirs, media_id)
                extra = f"{LOCAL_PREFIX}/{dir_id}/{base}"
                if extra not in self._extra:
                    self._extra.append(extra)
                    await self._store.async_save(self._extra)
        return trash_id

    async def async_delete_forever(self, media_id: str, is_folder: bool) -> None:
        """Delete a media file or a folder without the trash."""
        root, location = self._parse(media_id, is_folder)
        async with self._lock:
            await self._hass.async_add_executor_job(
                self._delete_forever, root / location, is_folder
            )

    async def async_list(self) -> list[dict[str, Any]]:
        """List everything in the trash, latest first."""
        return await self._hass.async_add_executor_job(self._list, self._bases())

    async def async_restore(self, trash_id: str, new_name: bool) -> str:
        """Move an item back to where it was and return its name.

        If the name is taken, this fails or, with new_name, picks a free one.
        """
        async with self._lock:
            return await self._hass.async_add_executor_job(
                lambda: _restore(_find(self._bases(), trash_id), new_name)
            )

    async def async_purge(self, trash_id: str) -> None:
        """Delete an item for good."""
        async with self._lock:
            await self._hass.async_add_executor_job(
                lambda: _purge(_find(self._bases(), trash_id), self._protected())
            )

    async def async_expire(self, _now: datetime | None = None) -> None:
        """Delete what has been in the trash for too long."""
        oldest = time.time() - TRASH_MAX_AGE
        for item in await self.async_list():
            if item["deleted"] >= oldest:
                continue
            try:
                await self.async_purge(item["id"])
            except FileNotFoundError:
                continue  # Restored or deleted in the meantime
            except (ProtectedFolder, OSError) as err:
                _LOGGER.warning(
                    "Could not remove %s from the trash: %r", item["title"], err
                )

    def _parse(self, media_id: str, is_folder: bool) -> tuple[Path, str]:
        media_dirs = self._hass.config.media_dirs
        dir_id, location = parse_id(media_dirs, media_id)
        location = "/".join(part for part in location.split("/") if part)
        if is_folder and not location:
            raise ProtectedFolder
        return Path(media_dirs[dir_id]), location

    def _bases(self) -> list[tuple[str, Path]]:
        """Return the name and path of every folder that may have a trash."""
        media_dirs = self._hass.config.media_dirs
        bases = [(dir_id, Path(path)) for dir_id, path in media_dirs.items()]
        for media_id in self._extra:
            try:
                dir_id, location = parse_id(media_dirs, media_id)
            except InvalidMediaId:  # No longer configured
                continue
            bases.append((f"{dir_id}/{location}", Path(media_dirs[dir_id], location)))
        return bases

    def _protected(self) -> list[str]:
        """Return paths that must survive deleting a folder (blocking)."""
        media_dirs = self._hass.config.media_dirs
        trashes = [
            str(path / TRASH_DIR)
            for name, path in self._bases()
            if "/" in name and (path / TRASH_DIR).exists()
        ]
        return [self._hass.config.config_dir, *media_dirs.values(), *trashes]

    def _delete(self, root: Path, location: str, is_folder: bool) -> tuple[str, str]:
        files = self._check(root / location, is_folder)
        keys = self._cache.keys(files)
        result = _move_to_trash(root, location, is_folder)
        self._cache.forget(keys)
        return result

    def _delete_forever(self, source: Path, is_folder: bool) -> None:
        keys = {
            file: key
            for file in self._check(source, is_folder)
            for key in self._cache.keys([file])
        }
        try:
            _remove(source)
        finally:
            # Deleting a folder may stop halfway
            self._cache.forget(key for file, key in keys.items() if not file.exists())

    def _check(self, source: Path, is_folder: bool) -> list[Path]:
        """Return the media files that would go, or refuse it."""
        if is_folder:
            return inspect_folder(source, self._protected()).media
        if source.is_file():
            return [source]
        raise FileNotFoundError(source)

    @staticmethod
    def _list(bases: list[tuple[str, Path]]) -> list[dict[str, Any]]:
        items: dict[str, dict[str, Any]] = {}  # Media folders can overlap
        for name, base in bases:
            for item in _read_trash(base):
                parent, _, title = f"{name}/{item.location}".rpartition("/")
                result = {
                    "id": item.trash_id,
                    "title": title,
                    "folder": parent,
                    "type": "folder",
                    "deleted": item.deleted,
                }
                if not item.is_folder:
                    kind = media_type(title)
                    result["type"] = kind[0] if kind else "other"
                    with suppress(OSError):
                        result["size"] = item.content.stat().st_size
                items.setdefault(item.trash_id, result)
        return sorted(items.values(), key=lambda item: item["deleted"], reverse=True)


def _move_to_trash(root: Path, location: str, is_folder: bool) -> tuple[str, str]:
    """Rename into the topmost trash that is possible without copying.

    Returns the trash ID and where the trash is, relative to the root.
    """
    parts = location.split("/")
    device = (root / location).parent.stat().st_dev
    error: OSError | None = None
    for depth in range(len(parts)):
        base = root.joinpath(*parts[:depth])
        if base.stat().st_dev != device:
            continue
        item = TrashItem(
            uuid4().hex, base, "/".join(parts[depth:]), is_folder, time.time()
        )
        try:
            _move_in(item, root / location)
        except FileNotFoundError:
            raise
        except OSError as err:
            if err.errno in (errno.ENOSPC, errno.EDQUOT):
                raise NoSpace from err
            # Not writable, or another drive after all, such as a bind mount
            error = err
        else:
            return item.trash_id, "/".join(parts[:depth])
    assert error  # The item's own folder is always tried
    raise error


def _move_in(item: TrashItem, source: Path) -> None:
    try:
        item.content.parent.mkdir(parents=True)
        # First, so that nothing is ever in the trash without its origin
        with open(_info_path(item), "x", encoding="utf-8") as file:
            json.dump(
                {
                    "location": item.location,
                    "folder": item.is_folder,
                    "deleted": item.deleted,
                },
                file,
            )
            file.flush()
            os.fsync(file.fileno())
        source.rename(item.content)
    except OSError:
        # Network shares can report an error for a rename that went through
        if os.path.lexists(item.content):
            return
        _forget(item)
        raise


class ParentTaken(Exception):
    """There is a file where the folder of an item was."""


def _restore(item: TrashItem, new_name: bool) -> str:
    target = item.base / item.location
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except (FileExistsError, NotADirectoryError) as err:
        raise ParentTaken from err  # Another name for the item would not help
    stem, suffix = (target.name, "") if item.is_folder else (target.stem, target.suffix)
    for number in count(2):
        try:
            _restore_to(item, target)
            break
        except FileExistsError:
            if not new_name:
                raise
            target = target.with_name(f"{stem} ({number}){suffix}")
    _forget(item)
    return target.name


def _restore_to(item: TrashItem, target: Path) -> None:
    """Move an item out of the trash, but never over something else."""
    if os.path.lexists(target):
        raise FileExistsError(target)
    if item.content.is_dir() and not item.content.is_symlink():
        item.content.rename(target)  # Fails if there is a file or a filled folder
    else:
        # Renaming would replace a file that appears right now, so claim the name
        target.touch(exist_ok=False)
        try:
            item.content.replace(target)
        except OSError:
            if os.path.lexists(item.content):
                if target.stat().st_size == 0:
                    target.unlink()
                raise


def _purge(item: TrashItem, protected: list[str]) -> None:
    if item.content.is_dir() and not item.content.is_symlink():
        inspect_folder(item.content, protected)  # Something may be mounted inside
    _remove(item.content)
    _forget(item)


def _remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()


def _info_path(item: TrashItem) -> Path:
    return item.base / TRASH_DIR / f"{item.trash_id}.json"


def _forget(item: TrashItem) -> None:
    """Clean up after an item that is no longer in the trash."""
    with suppress(OSError):
        item.content.parent.rmdir()
    with suppress(OSError):
        _info_path(item).unlink()
    with suppress(OSError):
        (item.base / TRASH_DIR).rmdir()  # Only works if it is empty


def _find(bases: list[tuple[str, Path]], trash_id: str) -> TrashItem:
    for _, base in bases:
        if item := _read_item(base, trash_id):
            return item
    raise FileNotFoundError(trash_id)


def _read_trash(base: Path) -> Iterator[TrashItem]:
    try:
        names = os.listdir(base / TRASH_DIR)
    except OSError:  # Nothing deleted yet, or the drive is not there
        return
    for name in names:
        if name.endswith(".json") and (item := _read_item(base, name[:-5])):
            yield item


def _read_item(base: Path, trash_id: str) -> TrashItem | None:
    if not VALID_ID.fullmatch(trash_id):
        return None
    try:
        info = json.loads((base / TRASH_DIR / f"{trash_id}.json").read_bytes())
        # Anyone with access to the drive can edit it
        check_location(info["location"])
        item = TrashItem(
            trash_id,
            base,
            info["location"],
            bool(info["folder"]),
            float(info["deleted"]),
        )
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not Path(item.location).name or not os.path.lexists(item.content):
        return None
    return item
