"""Find out when photos were taken, and remember it."""

from collections.abc import Iterable, Mapping
from datetime import datetime, tzinfo
import hashlib
from itertools import islice
import logging
import os
from pathlib import Path
import struct
from typing import Any

from PIL import ExifTags, Image, UnidentifiedImageError

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SAVE_DELAY = 30
# About 3 MB; those read first are forgotten first
MAX_DATES = 100000
MAX_EXIF_SIZE = 1024 * 1024


class PhotoDates:
    """The dates in the photos' own data, so that each file is read only once."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the storage."""
        self._hass = hass
        self._store: Store[dict[str, float | None]] = Store(hass, 1, f"{DOMAIN}.dates")
        self._dates: dict[str, float | None] = {}

    async def async_load(self) -> None:
        """Load the known dates."""
        self._dates = await self._store.async_load() or {}

    async def async_add(
        self, items: Iterable[dict[str, Any]], root: Path, root_id: str
    ) -> None:
        """Add the date taken to the listed photos below a folder that have one."""
        zone = dt_util.get_default_time_zone()
        photos = {
            _key(item, zone): item for item in items if item["type"] == "image"
        }
        unknown = {
            key: root / item["id"][len(root_id) + 1 :]
            for key, item in photos.items()
            if key not in self._dates
        }
        if unknown:
            self._dates |= await self._hass.async_add_executor_job(
                _read_all, unknown, zone
            )
        for key, item in photos.items():
            if (taken := self._dates.get(key)) is not None:
                item["taken"] = taken
        if not unknown:
            return
        for key in list(islice(self._dates, max(0, len(self._dates) - MAX_DATES))):
            del self._dates[key]
        self._store.async_delay_save(lambda: self._dates, SAVE_DELAY)


def _key(item: dict[str, Any], zone: tzinfo) -> str:
    """Return a short key that changes with the file and the time zone."""
    text = f"{item['id']}|{item['mtime']}|{item['size']}|{zone}"
    data = text.encode(errors="surrogateescape")
    return hashlib.blake2b(data, digest_size=9).hexdigest()


def _read_all(photos: Mapping[str, Path], zone: tzinfo) -> dict[str, float | None]:
    dates = {}
    for key, path in photos.items():
        try:
            dates[key] = read_taken(path, zone)
        except OSError as err:  # Tried again next time
            _LOGGER.debug("Could not read %s: %s", path, err)
    return dates


def read_taken(path: Path, zone: tzinfo) -> float | None:
    """Return when a photo was taken according to its EXIF data (blocking).

    Cameras that do not store their time zone are taken to be in the given one.
    Raises OSError if the file could not be read for now.
    """
    try:
        with Image.open(path) as image:  # Reads no more than the header
            if image.format == "PNG":
                exif = Image.Exif()
                exif.load(_png_exif(path))
            else:
                exif = image.getexif()
            exif = exif.get_ifd(ExifTags.IFD.Exif)
    except UnidentifiedImageError:  # Such as HEIC, which Pillow lacks
        return None
    except OSError as err:
        if err.errno is None:  # From Pillow, about the content
            return None
        raise
    except Exception as err:  # noqa: BLE001 - Pillow raises all sorts on bad files
        _LOGGER.debug("Pillow could not read %s: %s", path, err)
        return None
    for date, offset in (
        (ExifTags.Base.DateTimeOriginal, ExifTags.Base.OffsetTimeOriginal),
        (ExifTags.Base.DateTimeDigitized, ExifTags.Base.OffsetTimeDigitized),
    ):
        if (taken := _parse(exif.get(date), exif.get(offset), zone)) is not None:
            return taken
    return None


def _png_exif(path: Path) -> bytes:
    """Find the EXIF data in a PNG, where Pillow would decode the whole picture."""
    with path.open("rb") as file:
        file.seek(8)
        while len(head := file.read(8)) == 8:
            size, kind = struct.unpack(">I4s", head)
            if kind == b"eXIf":
                return file.read(min(size, MAX_EXIF_SIZE))
            file.seek(size + 4, os.SEEK_CUR)  # With the checksum
    return b""


def _parse(date: Any, offset: Any, zone: tzinfo) -> float | None:
    try:
        # Cameras without a set clock write zeros or spaces
        taken = datetime.strptime(str(date).strip("\0 "), "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None
    if taken.year < 1800:  # Before photography, so the clock was not set
        return None
    try:
        zone = datetime.strptime(str(offset).strip("\0 "), "%z").tzinfo or zone
    except ValueError:
        pass  # Not stored, or left empty
    return taken.replace(tzinfo=zone).timestamp()
