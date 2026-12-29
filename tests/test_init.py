"""Tests for setting up the integration."""

import asyncio
import json
from types import SimpleNamespace

from custom_components.media_explorer import async_setup
from custom_components.media_explorer.api import ws_delete, ws_trash_list
from custom_components.media_explorer.trash import TRASH_DIR, TRASH_MAX_AGE

DAY = 86400


async def _set_up(hass) -> None:
    async def register_static_paths(_):
        pass

    hass.http = SimpleNamespace(
        register_view=lambda _: None,
        async_register_static_paths=register_static_paths,
    )
    assert await async_setup(hass, {})
    await hass.async_block_till_done(wait_background_tasks=True)


async def _delete(client, media, media_id, age) -> str:
    """Delete a file and pretend that was some time ago."""
    trash_id = (await client.call(ws_delete, media_id=media_id))["trash_id"]
    info = media / TRASH_DIR / f"{trash_id}.json"
    data = json.loads(info.read_text())
    info.write_text(json.dumps({**data, "deleted": data["deleted"] - age}))
    return trash_id


async def _ids(client) -> set[str]:
    return {item["id"] for item in (await client.call(ws_trash_list))["items"]}


def _daily_timers() -> list[asyncio.TimerHandle]:
    """Return the timers that are due in a day."""
    loop = asyncio.get_running_loop()
    return [
        timer
        for timer in loop._scheduled
        if not timer.cancelled() and abs(timer.when() - loop.time() - DAY) < 60
    ]


def test_expires_at_startup(run, media, root) -> None:
    """What got too old while Home Assistant was off goes right away."""

    async def test(client):
        await _delete(client, media, f"{root}/a.jpg", TRASH_MAX_AGE + 60)
        recent = await _delete(client, media, f"{root}/b.mp4", TRASH_MAX_AGE - DAY)
        await _set_up(client.hass)
        assert await _ids(client) == {recent}

    run(test)


def test_expires_daily(run, media, root) -> None:
    """It is checked again every day, until Home Assistant stops."""

    async def test(client):
        hass = client.hass
        assert _daily_timers() == []
        await _set_up(hass)
        for name in ("a.jpg", "b.mp4"):  # Two days in a row
            old = await _delete(client, media, f"{root}/{name}", TRASH_MAX_AGE + 60)
            assert await _ids(client) == {old}
            [timer] = _daily_timers()
            timer._run()
            timer.cancel()
            await hass.async_block_till_done(wait_background_tasks=True)
            assert await _ids(client) == set()
        assert len(_daily_timers()) == 1
        await hass.async_stop(force=True)
        assert _daily_timers() == []

    run(test)
