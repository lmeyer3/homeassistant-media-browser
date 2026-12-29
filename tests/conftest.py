"""Shared fixtures: temporary media folders and a bare Home Assistant."""

import asyncio
import os
from types import SimpleNamespace

import pytest

from custom_components.media_explorer.const import (
    DATA_CACHE,
    DATA_DATES,
    DATA_LATEST,
    DATA_TRASH,
    DATA_USERS,
    LOCAL_PREFIX,
)
from custom_components.media_explorer.dates import PhotoDates
from custom_components.media_explorer.latest import LatestFiles
from custom_components.media_explorer.thumbnails import ThumbnailCache
from custom_components.media_explorer.trash import Trash
from custom_components.media_explorer.user_data import UserData
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import Unauthorized


@pytest.fixture
def media(tmp_path):
    """Create a small media folder."""
    (tmp_path / "sub" / "deep").mkdir(parents=True)
    for index, name in enumerate(
        ["a.jpg", "b.mp4", ".hidden.jpg", "notes.txt", "sub/c.mp3", "sub/deep/d.png"]
    ):
        file = tmp_path / name
        file.write_bytes(b"x" * (index + 1))
        os.utime(file, (1000 + index, 1000 + index))
    return tmp_path


class Client:
    """Runs WebSocket commands as a user, with the media folder as "local"."""

    def __init__(self, hass, user_id="anna", is_admin=True) -> None:
        """Initialize the client."""
        self.hass = hass
        self.user = SimpleNamespace(id=user_id, is_admin=is_admin)
        self.refresh_token_id = None

    async def call(self, command, **message):
        """Return the result, or the error code."""
        answer = asyncio.get_running_loop().create_future()
        connection = SimpleNamespace(
            user=self.user,
            send_result=lambda _, result=None: answer.set_result(result),
            send_error=lambda _, code, text: answer.set_result(code),
            async_handle_exception=lambda _, err: answer.set_exception(err),
        )
        schema = command._ws_schema
        message = {"id": 1, "type": command._ws_command, **message}
        try:
            command(self.hass, connection, schema(message) if schema else message)
        except Unauthorized:
            return "unauthorized"
        return await answer


@pytest.fixture
def run(media, tmp_path_factory):
    """Run an async test function with a client."""

    def _run(test):
        async def _main():
            hass = HomeAssistant(str(tmp_path_factory.mktemp("config")))
            hass.config.media_dirs = {"local": str(media)}
            cache = hass.data[DATA_CACHE] = ThumbnailCache(hass)
            trash = hass.data[DATA_TRASH] = Trash(hass, cache)
            await trash.async_load()
            hass.data[DATA_LATEST] = LatestFiles(hass)
            hass.data[DATA_DATES] = PhotoDates(hass)
            hass.data[DATA_USERS] = UserData(hass)
            try:
                await test(Client(hass))
            finally:
                await hass.async_stop(force=True)

        asyncio.run(_main())

    return _run


@pytest.fixture
def root() -> str:
    """Return the media ID of the media folder."""
    return f"{LOCAL_PREFIX}/local"
