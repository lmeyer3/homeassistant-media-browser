"""Remember things for each user, on all their devices."""

import time
from typing import Any

from homeassistant.auth import EVENT_USER_REMOVED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import DOMAIN

SAVE_DELAY = 30  # Spares the SD card; Home Assistant also saves when it stops
# Looking again after a shorter break continues the same visit
VISIT_BREAK = 30 * 60
# Those changed longest ago are forgotten first
MAX_FOLDERS = 500
# Favourites are never dropped silently, so there is an error instead
MAX_PINS = 100
MAX_STARS = 10000
MAX_PROGRESS = 5000
# Stopping this early is not worth resuming, and this late counts as watched
RESUME_MIN_SECONDS = 3
WATCHED_SHARE = 0.95


class TooManyFavourites(Exception):
    """The user has to remove a favourite first."""


class UserData:
    """Per-user data in Home Assistant's storage."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the storage."""
        self._store: Store[dict[str, dict[str, Any]]] = Store(
            hass, 1, f"{DOMAIN}.users"
        )
        self._users: dict[str, dict[str, Any]] = {}
        hass.bus.async_listen(EVENT_USER_REMOVED, self._user_removed)

    async def async_load(self) -> None:
        """Load the data of all users."""
        self._users = await self._store.async_load() or {}

    @callback
    def visit(self, user_id: str) -> float:
        """Note that the user is here, and return when the last visit ended."""
        now = time.time()
        user = self._users.setdefault(user_id, {})
        # On the very first visit nothing is new
        seen = user.get("seen", now)
        if "new_since" not in user or now - seen > VISIT_BREAK:
            user["new_since"] = seen
        user["seen"] = now
        self._save()
        return user["new_since"]

    @callback
    def get(self, user_id: str) -> dict[str, Any]:
        """Return the last folder and the settings of each folder."""
        user = self._users.get(user_id, {})
        return {"last": user.get("last", []), "folders": user.get("folders", {})}

    @callback
    def set_last(self, user_id: str, trail: list[dict[str, str]]) -> None:
        """Remember the folder the user is in, with the way to it."""
        self._users.setdefault(user_id, {})["last"] = trail
        self._save()

    @callback
    def set_folder(self, user_id: str, media_id: str, settings: dict[str, Any]) -> None:
        """Remember changed view settings of a folder."""
        folders = self._users.setdefault(user_id, {}).setdefault("folders", {})
        folders[media_id] = {**folders.pop(media_id, {}), **settings}
        while len(folders) > MAX_FOLDERS:
            del folders[next(iter(folders))]
        self._save()

    @callback
    def pins(self, user_id: str) -> list[dict[str, str]]:
        """Return the ID and title of the pinned folders."""
        return self._users.get(user_id, {}).get("pins", [])

    @callback
    def stars(self, user_id: str) -> set[str]:
        """Return the IDs of the starred files."""
        return set(self._users.get(user_id, {}).get("stars", []))

    @callback
    def pin(self, user_id: str, media_id: str, title: str, pinned: bool) -> None:
        """Pin or unpin a folder."""
        pins = [pin for pin in self.pins(user_id) if pin["id"] != media_id]
        if pinned:
            if len(pins) >= MAX_PINS:
                raise TooManyFavourites
            pins.append({"id": media_id, "title": title})
        self._users.setdefault(user_id, {})["pins"] = pins
        self._save()

    @callback
    def star(self, user_id: str, media_id: str, starred: bool) -> None:
        """Star or unstar a file."""
        stars = self._users.setdefault(user_id, {}).setdefault("stars", [])
        if media_id in stars:
            if not starred:
                stars.remove(media_id)
        elif starred:
            if len(stars) >= MAX_STARS:
                raise TooManyFavourites
            stars.append(media_id)
        self._save()

    @callback
    def progress(
        self, user_id: str, media_id: str, mtime: float | None
    ) -> dict[str, Any] | None:
        """Return how far the user has watched a video."""
        entry = self._users.get(user_id, {}).get("progress", {}).get(media_id)
        # Another video can have taken the name, such as the latest recording
        if entry is None or entry["mtime"] != mtime:
            return None
        return {key: entry[key] for key in ("position", "duration", "watched")}

    @callback
    def set_progress(
        self,
        user_id: str,
        media_id: str,
        position: float,
        duration: float,
        mtime: float | None,
    ) -> None:
        """Remember where the user stopped a video, and if they saw the end."""
        before = self.progress(user_id, media_id, mtime)
        ended = position >= duration * WATCHED_SHARE
        watched = ended or bool(before and before["watched"])
        if ended or position < RESUME_MIN_SECONDS:
            position = 0
        videos = self._users.setdefault(user_id, {}).setdefault("progress", {})
        videos.pop(media_id, None)
        if position or watched:
            videos[media_id] = {
                "position": position,
                "duration": duration,
                "watched": watched,
                "mtime": mtime,
            }
        while len(videos) > MAX_PROGRESS:
            del videos[next(iter(videos))]
        self._save()

    @callback
    def _save(self) -> None:
        self._store.async_delay_save(lambda: self._users, SAVE_DELAY)

    @callback
    def _user_removed(self, event: Event) -> None:
        if self._users.pop(event.data["user_id"], None) is not None:
            self._save()
