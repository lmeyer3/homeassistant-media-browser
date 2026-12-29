"""Share the latest files between dashboard cards.

Dashboards can stay open all day in many places, and each scan reads a whole
folder tree. Callers check paths and access before they ask.
"""

import asyncio
from collections.abc import Iterable, Mapping
import heapq
from itertools import islice
from pathlib import Path
import time
from typing import Any

from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .library import MEDIA_TYPES, walk_folders

MAX_COUNT = 50
# A little less than the time between two looks of a card, so that a single
# card always gets a new result
MAX_AGE = 55

type _Key = tuple[tuple[tuple[str, Path], ...], bool]
type _Files = dict[str, list[tuple[Path, dict[str, Any]]]]  # By type, or "all"


class LatestFiles:
    """The newest files of the folders that cards show."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize without results."""
        self._hass = hass
        self._results: dict[_Key, tuple[float, _Files]] = {}
        self._running: dict[_Key, asyncio.Task[_Files]] = {}
        self._outdated: set[_Key] = set()

    async def async_get(
        self, folders: Mapping[str, Path], count: int, kind: str, recursive: bool
    ) -> list[dict[str, Any]]:
        """Return the newest files of one type, or "all", in the folders by ID."""
        key = (tuple(folders.items()), recursive)
        cached = self._results.get(key)
        if cached and time.monotonic() - cached[0] < MAX_AGE:
            files = list(islice(cached[1][kind], count))
            shown = await self._hass.async_add_executor_job(_existing, files, count)
            if len(shown) == len(files):
                return shown
            # Something is gone, so there is room for older files
            if self._results.get(key) is cached:
                del self._results[key]
        files = (await self._async_scan(key))[kind]
        return await self._hass.async_add_executor_job(_existing, files, count)

    @callback
    def clear(self) -> None:
        """Forget all results, as files were deleted or restored."""
        self._results.clear()
        self._outdated.update(self._running)

    async def _async_scan(self, key: _Key) -> _Files:
        if (task := self._running.get(key)) is None:
            # Not eager: a fast scan could end before it is noted as running
            task = self._hass.async_create_background_task(
                self._async_run(key), f"{DOMAIN} latest files", eager_start=False
            )
            self._running[key] = task
        # A dashboard that is closed must not cancel it for the others
        return await asyncio.shield(task)

    async def _async_run(self, key: _Key) -> _Files:
        try:
            files = await self._hass.async_add_executor_job(_scan, *key)
            now = time.monotonic()
            self._results = {
                other: result
                for other, result in self._results.items()
                if now - result[0] < MAX_AGE
            }
            if key not in self._outdated:
                self._results[key] = (now, files)
            return files
        finally:
            self._outdated.discard(key)
            del self._running[key]


def _scan(folders: tuple[tuple[str, Path], ...], recursive: bool) -> _Files:
    found: _Files = {kind: [] for kind in MEDIA_TYPES}
    for path, item in walk_folders(dict(folders), recursive):
        found[item["type"]].append((path, item))
    files = {kind: _newest(items) for kind, items in found.items()}
    files["all"] = _newest(item for items in files.values() for item in items)
    return files


def _newest(
    files: Iterable[tuple[Path, dict[str, Any]]],
) -> list[tuple[Path, dict[str, Any]]]:
    return heapq.nlargest(MAX_COUNT, files, key=lambda file: file[1]["mtime"])


def _existing(
    files: Iterable[tuple[Path, dict[str, Any]]], count: int
) -> list[dict[str, Any]]:
    """Leave out what was deleted since the scan, also by other programs."""
    return list(islice((item for path, item in files if path.is_file()), count))
