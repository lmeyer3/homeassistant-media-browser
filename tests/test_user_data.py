"""Tests for what is remembered for each user."""

import os

import pytest
import voluptuous as vol

from custom_components.media_explorer import library, user_data
from custom_components.media_explorer.api import (
    _async_check_pins,
    ws_browse,
    ws_delete,
    ws_pin,
    ws_set_folder,
    ws_set_last,
    ws_set_progress,
    ws_star,
    ws_trash_restore,
    ws_user_data,
)
from custom_components.media_explorer.const import DATA_USERS, LOCAL_PREFIX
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


def test_remembers_last_folder(run, root) -> None:
    """The way to the folder survives a restart, for this user only."""

    async def test(client):
        assert (await client.call(ws_user_data))["last"] == []
        trail = [{"id": root, "title": "local"}, {"id": f"{root}/sub", "title": "sub"}]
        await client.call(ws_set_last, trail=trail)
        await _restart(client)
        result = await client.call(ws_user_data)
        assert result == {"last": trail, "folders": {}, "local_root": root}
        client.user.id = "ben"
        assert (await client.call(ws_user_data))["last"] == []

    run(test)


def test_remembers_settings_of_each_folder(run, root) -> None:
    """Changes add up, and other folders keep theirs."""

    async def test(client):
        sub = f"{root}/sub"
        for media_id, settings in (
            (root, {"sort": "name", "descending": False}),
            (sub, {"view": "list", "tile": 300}),
            (sub, {"kind": "video", "only_starred": True, "recursive": True}),
            (sub, {"tile": 120, "interval": 10}),
        ):
            await client.call(ws_set_folder, media_id=media_id, settings=settings)
        await _restart(client)
        assert (await client.call(ws_user_data))["folders"] == {
            root: {"sort": "name", "descending": False},
            sub: {
                "view": "list",
                "tile": 120,
                "interval": 10,
                "kind": "video",
                "only_starred": True,
                "recursive": True,
            },
        }

    run(test)


def test_limits_remembered_folders(run, monkeypatch) -> None:
    """The storage does not grow forever."""
    monkeypatch.setattr(user_data, "MAX_FOLDERS", 2)

    async def test(client):
        users = client.hass.data[DATA_USERS]
        for media_id in ("a", "b", "a", "c"):
            users.set_folder("anna", media_id, {"tile": 200})
        assert list(users.get("anna")["folders"]) == ["a", "c"]

    run(test)


@pytest.mark.parametrize(
    "settings",
    [
        {"sort": "evil"},
        {"tile": 10**9},
        {"interval": 0},
        {"kind": 1},
        {"only_new": True},
        {"other": 1},
        {"view": None},
    ],
)
def test_rejects_unknown_settings(run, root, settings) -> None:
    """Only settings the panel knows are stored."""

    async def test(client):
        with pytest.raises(vol.Invalid):
            await client.call(ws_set_folder, media_id=root, settings=settings)

    run(test)


def test_pinned_folders(run, media, root) -> None:
    """Pins show at the top level of this user, also if the folder is gone."""

    async def test(client):
        # The top level needs Home Assistant's media sources, so ask for the pins only
        async def pins():
            users = client.hass.data[DATA_USERS]
            return await _async_check_pins(client.hass, users.pins(client.user.id))

        sub = {"media_id": f"{root}/sub", "title": "sub"}
        gone = {"media_id": f"{LOCAL_PREFIX}/removed/x", "title": "x"}
        other = {"media_id": "media-source://camera", "title": "Camera"}
        for pin in (sub, sub, gone, other):
            await client.call(ws_pin, **pin, pinned=True)
        assert (await client.call(ws_browse, media_id=f"{root}/sub"))["pinned"]
        assert not (await client.call(ws_browse, media_id=root))["pinned"]
        await _restart(client)
        assert [(pin["title"], pin["missing"]) for pin in await pins()] == [
            ("sub", False),
            ("x", True),
            ("Camera", False),
        ]
        (media / "sub").rename(media / "renamed")
        assert (await pins())[0]["missing"]
        for pin in (sub, gone, gone):
            assert await client.call(ws_pin, **pin, pinned=False) is None
        assert [pin["title"] for pin in await pins()] == ["Camera"]
        client.user.id = "ben"
        assert await pins() == []

    run(test)


def test_starred_files(run, media, root) -> None:
    """Stars belong to one user and survive the trash; missing files do no harm."""

    async def test(client):
        async def starred(**message):
            result = await client.call(ws_browse, media_id=root, **message)
            return [item["title"] for item in result["items"] if item.get("starred")]

        for name in ("a.jpg", "a.jpg", "sub/c.mp3", "missing.jpg"):
            await client.call(ws_star, media_id=f"{root}/{name}", starred=True)
        await _restart(client)
        assert await starred() == ["a.jpg"]
        assert sorted(await starred(recursive=True)) == ["a.jpg", "c.mp3"]
        result = await client.call(ws_delete, media_id=f"{root}/a.jpg")
        assert await starred() == []
        await client.call(ws_trash_restore, trash_id=result["trash_id"])
        assert await starred() == ["a.jpg"]
        for name in ("a.jpg", "a.jpg", "missing.jpg"):
            await client.call(ws_star, media_id=f"{root}/{name}", starred=False)
        assert await starred() == []
        client.user.id = "ben"
        assert await starred(recursive=True) == []

    run(test)


def test_starred_files_are_never_cut_off(run, root, monkeypatch) -> None:
    """The limit for "Include subfolders" leaves out other files first."""
    monkeypatch.setattr(library, "MAX_RECURSIVE_ITEMS", 2)

    async def test(client):
        await client.call(ws_star, media_id=f"{root}/a.jpg", starred=True)
        result = await client.call(ws_browse, media_id=root, recursive=True)
        assert [item["title"] for item in result["items"]] == ["a.jpg", "d.png"]
        assert result["truncated"]

    run(test)


def test_too_many_favourites(run, root, monkeypatch) -> None:
    """Old favourites are kept rather than dropped."""
    monkeypatch.setattr(user_data, "MAX_PINS", 1)
    monkeypatch.setattr(user_data, "MAX_STARS", 1)

    async def test(client):
        for command, extra in (
            (ws_pin, {"title": "", "pinned": True}),
            (ws_star, {"starred": True}),
        ):
            assert await client.call(command, media_id="a", **extra) is None
            assert await client.call(command, media_id="b", **extra) == "too_many"
            assert await client.call(command, media_id="a", **extra) is None
        assert client.hass.data[DATA_USERS].stars("anna") == {"a"}

    run(test)


def test_remembers_progress_of_videos(run, media, root) -> None:
    """Partly and fully watched videos are marked for this user only."""

    async def test(client):
        video = f"{root}/b.mp4"

        async def listed():
            result = await client.call(ws_browse, media_id=root)
            return next(i for i in result["items"] if i["id"] == video).get("progress")

        async def watch(position):
            await client.call(
                ws_set_progress,
                media_id=video,
                position=position,
                duration=100,
                mtime=1001,
            )
            return await listed()

        assert await watch(2) is None  # Just had a look
        assert await watch(40) == {"position": 40, "duration": 100, "watched": False}
        await _restart(client)
        assert (await listed())["position"] == 40
        assert await watch(1) is None  # Started over
        assert await watch(96) == {"position": 0, "duration": 100, "watched": True}
        # Watching again does not take the mark away
        assert await watch(50) == {"position": 50, "duration": 100, "watched": True}
        assert await watch(0) == {"position": 0, "duration": 100, "watched": True}
        client.user.id = "ben"
        assert await listed() is None
        client.user.id = "anna"
        os.utime(media / "b.mp4", (2000, 2000))  # Another video with this name
        assert await listed() is None

    run(test)


def test_progress_survives_the_trash(run, root) -> None:
    """Restoring a video restores its mark."""

    async def test(client):
        video = {"media_id": f"{root}/b.mp4"}
        await client.call(
            ws_set_progress, **video, position=100, duration=100, mtime=1001
        )
        result = await client.call(ws_delete, **video)
        await client.call(ws_trash_restore, trash_id=result["trash_id"])
        items = (await client.call(ws_browse, media_id=root))["items"]
        assert [i["title"] for i in items if "progress" in i] == ["b.mp4"]

    run(test)


def test_limits_remembered_progress(run, monkeypatch) -> None:
    """The videos watched longest ago are forgotten first."""
    monkeypatch.setattr(user_data, "MAX_PROGRESS", 2)

    async def test(client):
        users = client.hass.data[DATA_USERS]
        for media_id in ("a", "b", "a", "c"):
            users.set_progress("anna", media_id, 50, 100, None)
        assert users.progress("anna", "b", None) is None
        assert users.progress("anna", "a", None)
        assert users.progress("anna", "c", None)

    run(test)


@pytest.mark.parametrize(
    "change",
    [
        {"position": -1},
        {"position": float("nan")},
        {"duration": 0},
        {"duration": None},
        {"media_id": ""},
        {"mtime": "x"},
    ],
)
def test_rejects_invalid_progress(run, change) -> None:
    """Nothing is stored that the panel could not show."""

    async def test(client):
        message = {"media_id": "a", "position": 1, "duration": 2, **change}
        with pytest.raises(vol.Invalid):
            await client.call(ws_set_progress, **message)

    run(test)
