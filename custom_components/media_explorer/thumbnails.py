"""Create and cache thumbnails for local images and videos."""

import asyncio
from collections.abc import Iterable
import hashlib
import io
import logging
import os
from pathlib import Path
import shutil
import time

from PIL import Image, ImageOps

from homeassistant.components.ffmpeg import get_ffmpeg_manager
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .library import inspect_folder

_LOGGER = logging.getLogger(__name__)

WIDTH = 480
FFMPEG_TIMEOUT = 30
# Keep small boards such as a Raspberry Pi responsive
MAX_PARALLEL = 2
CACHE_MAX_BYTES = 500 * 1024 * 1024
CACHE_MAX_AGE = 90 * 86400


class ThumbnailCache:
    """On-disk thumbnail cache, keyed by path, modification time and size."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the cache."""
        self._hass = hass
        self._dir = Path(hass.config.path(".cache", DOMAIN))
        self._limit = asyncio.Semaphore(MAX_PARALLEL)
        self._running: dict[str, asyncio.Task[bytes | None]] = {}
        self._failed: set[str] = set()

    async def async_get(self, path: Path, kind: str) -> bytes | None:
        """Return the thumbnail, or None if the file cannot be previewed."""
        key, data = await self._hass.async_add_executor_job(self._lookup, path)
        if data or key in self._failed:
            return data
        if (task := self._running.get(key)) is None:
            task = self._hass.async_create_background_task(
                self._async_create(key, path, kind), f"{DOMAIN} thumbnail"
            )
            self._running[key] = task
            task.add_done_callback(lambda _: self._running.pop(key, None))
        # A client that scrolls on must not cancel it for the others
        return await asyncio.shield(task)

    def delete_media(self, path: Path) -> None:
        """Delete a media file together with its thumbnail (blocking)."""
        if not path.is_file():
            raise FileNotFoundError(path)
        key = self._key(path)
        path.unlink()
        self._forget(key)

    def delete_folder(self, path: Path, protected: Iterable[str]) -> None:
        """Delete a folder with everything in it and the thumbnails (blocking)."""
        contents = inspect_folder(path, protected)
        if contents.is_link:
            path.unlink()
            return
        keys = {}
        for file in contents.media:
            try:
                keys[file] = self._key(file)
            except OSError:  # Broken link, or already gone
                continue
        try:
            shutil.rmtree(path)
        finally:
            # Deleting may stop halfway
            for file, key in keys.items():
                if not file.exists():
                    self._forget(key)

    def _forget(self, key: str) -> None:
        try:
            (self._dir / key).unlink(missing_ok=True)
        except OSError as err:
            _LOGGER.warning("Could not delete thumbnail: %s", err)

    @staticmethod
    def _key(path: Path) -> str:
        stat = path.stat()
        return hashlib.sha256(
            f"{path}|{stat.st_mtime_ns}|{stat.st_size}|{WIDTH}".encode(
                errors="surrogateescape"
            )
        ).hexdigest()

    def _lookup(self, path: Path) -> tuple[str, bytes | None]:
        key = self._key(path)
        cached = self._dir / key
        try:
            data = cached.read_bytes()
            if time.time() - cached.stat().st_mtime > 86400:
                os.utime(cached)  # Mark as recently used, for pruning
        except OSError:
            return key, None
        return key, data

    async def _async_create(self, key: str, path: Path, kind: str) -> bytes | None:
        async with self._limit:
            data = None
            if kind == "image":
                data = await self._hass.async_add_executor_job(_image_thumbnail, path)
            if data is None:
                # Also covers image formats Pillow lacks, such as HEIC
                data = await self._async_ffmpeg(path, 1 if kind == "video" else 0)
            if data is None and kind == "video":
                data = await self._async_ffmpeg(path, 0)  # Shorter than a second
        if data is None:
            _LOGGER.debug("No thumbnail could be created for %s", path)
            self._failed.add(key)
            return None
        await self._hass.async_add_executor_job(self._store, key, data)
        return data

    def _store(self, key: str, data: bytes) -> None:
        temporary = self._dir / f"{key}.tmp"
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            temporary.write_bytes(data)
            temporary.replace(self._dir / key)
        except OSError as err:
            _LOGGER.warning("Could not cache thumbnail: %s", err)

    async def _async_ffmpeg(self, path: Path, seek: int) -> bytes | None:
        try:
            process = await asyncio.create_subprocess_exec(
                get_ffmpeg_manager(self._hass).binary,
                *("-nostdin", "-v", "error", "-threads", "1"),
                # Media files must not make ffmpeg open network connections
                *("-protocol_whitelist", "file"),
                *("-ss", str(seek), "-i", f"file:{path}"),
                *("-an", "-frames:v", "1"),
                *("-vf", f"scale='min({WIDTH},iw)':-2,format=yuvj420p"),
                *("-c:v", "mjpeg", "-q:v", "4", "-f", "image2pipe", "pipe:1"),
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
        except OSError as err:
            _LOGGER.debug("Could not start ffmpeg: %s", err)
            return None
        try:
            async with asyncio.timeout(FFMPEG_TIMEOUT):
                data, _ = await process.communicate()
        except TimeoutError:
            return None
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        return data or None

    async def async_prune(self) -> None:
        """Drop thumbnails that are old or exceed the size limit."""
        await self._hass.async_add_executor_job(self._prune)

    def _prune(self) -> None:
        if not self._dir.is_dir():
            return
        files = []
        for file in self._dir.iterdir():
            try:
                files.append((file, file.stat()))
            except OSError:
                continue
        files.sort(key=lambda item: item[1].st_mtime, reverse=True)
        total = 0
        oldest = time.time() - CACHE_MAX_AGE
        for file, stat in files:
            total += stat.st_size
            if total > CACHE_MAX_BYTES or stat.st_mtime < oldest:
                file.unlink(missing_ok=True)


def _image_thumbnail(path: Path) -> bytes | None:
    try:
        with Image.open(path) as image:
            image.draft("RGB", (WIDTH, WIDTH))  # Fast path for large JPEGs
            image.thumbnail((WIDTH * 2, WIDTH * 2))
            result = ImageOps.exif_transpose(image)
            result.thumbnail((WIDTH, WIDTH))
            has_alpha = "A" in result.getbands() or "transparency" in result.info
            result = result.convert("RGBA" if has_alpha else "RGB")
            output = io.BytesIO()
            result.save(output, "WEBP", quality=78)
            return output.getvalue()
    except Exception as err:  # noqa: BLE001 - Pillow raises all sorts on bad files
        _LOGGER.debug("Pillow could not read %s: %s", path, err)
        return None
