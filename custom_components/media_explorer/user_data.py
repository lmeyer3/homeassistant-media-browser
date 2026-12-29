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
    def _save(self) -> None:
        self._store.async_delay_save(lambda: self._users, SAVE_DELAY)

    @callback
    def _user_removed(self, event: Event) -> None:
        if self._users.pop(event.data["user_id"], None) is not None:
            self._save()
