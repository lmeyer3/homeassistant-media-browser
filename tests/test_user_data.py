"""Tests for what is remembered for each user."""

import pytest

from custom_components.media_explorer import user_data
from custom_components.media_explorer.api import ws_browse
from custom_components.media_explorer.const import DATA_USERS
from custom_components.media_explorer.user_data import VISIT_BREAK, UserData
from homeassistant.auth import EVENT_USER_REMOVED


@pytest.fixture
def clock(monkeypatch):
    """Control the time."""
    now = [10000.0]
    monkeypatch.setattr(user_data.time, "time", lambda: now[0])
    return now


async def _restart(client) -> None:
    """Save and load again."""
    hass = client.hass
    users = hass.data[DATA_USERS]
    await users._store.async_save(users._users)
    hass.data[DATA_USERS] = UserData(hass)
    await hass.data[DATA_USERS].async_load()


def test_new_since_last_visit(run, clock, root) -> None:
    """The time only moves on after a break."""

    async def test(client):
        async def new_since():
            return (await client.call(ws_browse, media_id=root))["new_since"]

        start = clock[0]
        assert await new_since() == start  # Nothing is new
        clock[0] += VISIT_BREAK - 1
        assert await new_since() == start
        clock[0] += VISIT_BREAK - 1
        assert await new_since() == start
        end = clock[0]
        await _restart(client)
        clock[0] = end + VISIT_BREAK + 1
        assert await new_since() == end
        clock[0] += 60
        assert await new_since() == end

    run(test)


def test_visits_are_separate(run, clock, root) -> None:
    """One user looking does not hide anything from another."""

    async def test(client):
        users = client.hass.data[DATA_USERS]
        users.visit("anna")
        users.visit("ben")
        clock[0] += 5000
        users.visit("anna")
        clock[0] += 5000
        assert users.visit("anna") == 15000
        assert users.visit("ben") == 10000

    run(test)


def test_forgets_removed_users(run, clock) -> None:
    """Nothing is kept of a deleted user."""

    async def test(client):
        users = client.hass.data[DATA_USERS]
        users.visit("anna")
        users.visit("ben")
        client.hass.bus.async_fire(EVENT_USER_REMOVED, {"user_id": "anna"})
        await client.hass.async_block_till_done()
        assert set(users._users) == {"ben"}

    run(test)
