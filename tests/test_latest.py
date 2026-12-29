"""Tests for the latest files, which the dashboard card shows."""

import asyncio
import os
import time

import pytest
import voluptuous as vol

from custom_components.media_explorer import latest, library
from custom_components.media_explorer.api import (
    ws_browse,
    ws_delete,
    ws_delete_forever,
    ws_latest,
    ws_trash_restore,
)
from custom_components.media_explorer.const import DATA_USERS, LOCAL_PREFIX
from custom_components.media_explorer.trash import TRASH_DIR


async def _titles(client, **message):
    result = await client.call(ws_latest, **message)
    return [item["title"] for item in result["items"]]


def test_latest_files(run, root) -> None:
    """The newest files come first; folder, number and type can be chosen."""

    async def test(client):
        client.user.is_admin = False
        assert await _titles(client) == ["d.png", "c.mp3", "b.mp4", "a.jpg"]
        assert await _titles(client, media_id=root, count=2) == ["d.png", "c.mp3"]
        assert await _titles(client, media_id=f"{root}/") == await _titles(client)
        assert await _titles(client, media_id=root, recursive=False) == [
            "b.mp4",
            "a.jpg",
        ]
        assert await _titles(client, media_id=root, kind="image") == ["d.png", "a.jpg"]
        assert await _titles(client, media_id=f"{root}/sub", kind="video") == []
        item = (await client.call(ws_latest, media_id=f"{root}/sub"))["items"][0]
        assert item["id"] == f"{root}/sub/deep/d.png"
        assert item["folder"] == "deep"

    run(test)


def test_all_media_folders(run, media, tmp_path_factory) -> None:
    """Without a folder all are searched, even if one is not there."""
    other = tmp_path_factory.mktemp("other")
    (other / "new.jpg").touch()
    os.utime(other / "new.jpg", (9000, 9000))

    async def test(client):
        dirs = client.hass.config.media_dirs
        dirs |= {"other": str(other), "gone": str(media / "gone")}
        assert await _titles(client, count=2) == ["new.jpg", "d.png"]
        gone = f"{LOCAL_PREFIX}/gone"
        assert await client.call(ws_latest, media_id=gone) == "not_found"

    run(test)


def test_refuses_other_paths(run, media, root) -> None:
    """The same checks apply as everywhere else."""
    (media.parent / "secret.jpg").touch()

    async def test(client):
        for media_id, code in {
            f"{root}/..": "invalid_format",
            f"{root}/sub/../..": "invalid_format",
            f"{root}/{media.parent}": "invalid_format",
            f"{root}/.hidden": "invalid_format",
            f"{root}/{TRASH_DIR}": "invalid_format",
            f"{LOCAL_PREFIX}/other": "invalid_format",
            "media-source://camera": "invalid_format",
            "": "invalid_format",
            f"{root}/gone": "not_found",
            f"{root}/a.jpg": "not_found",
        }.items():
            for recursive in (True, False):
                message = {"media_id": media_id, "recursive": recursive}
                assert await client.call(ws_latest, **message) == code

    run(test)


def test_leaves_out_the_trash(run, root) -> None:
    """Deleted files do not show, nor do those of a deleted folder."""

    async def test(client):
        await client.call(ws_delete, media_id=f"{root}/b.mp4")
        await client.call(ws_delete, media_id=f"{root}/sub", folder=True)
        assert await _titles(client) == ["a.jpg"]
        assert await _titles(client, media_id=root, recursive=False) == ["a.jpg"]

    run(test)


def test_is_no_visit(run, root) -> None:
    """A dashboard that is always open must not make new files old."""

    async def test(client):
        await client.call(ws_latest)
        await client.call(ws_browse, media_id=root, visit=False)
        assert client.hass.data[DATA_USERS]._users == {}
        await client.call(ws_browse, media_id=root)
        assert "seen" in client.hass.data[DATA_USERS]._users["anna"]

    run(test)


@pytest.mark.parametrize("change", [{"count": 0}, {"count": 51}, {"kind": "folder"}])
def test_rejects_invalid_options(run, change) -> None:
    """The number of files is limited."""

    async def test(client):
        with pytest.raises(vol.Invalid):
            await client.call(ws_latest, **change)

    run(test)


@pytest.mark.parametrize("order", [("local", "inner"), ("inner", "local")])
@pytest.mark.parametrize("recursive", [True, False])
def test_overlapping_media_folders(run, media, order, recursive) -> None:
    """A file shows once, even if it is in two media folders."""
    paths = {"local": str(media), "inner": str(media / "sub"), "same": str(media)}

    async def test(client):
        dirs = {name: paths[name] for name in (*order, "same")}
        client.hass.config.media_dirs = dirs
        titles = await _titles(client, recursive=recursive)
        expected = ["a.jpg", "b.mp4", "c.mp3", "d.png"]
        assert sorted(titles) == (expected if recursive else expected[:3])

    run(test)


@pytest.fixture
def scans(monkeypatch):
    """Count how often media folders are read."""
    started = []
    walk = library._walk

    def _walk(path, media_id, *args):
        started.append(media_id)
        time.sleep(0.05)
        return walk(path, media_id, *args)

    monkeypatch.setattr(library, "_walk", _walk)
    return started


def test_shares_scans(run, root, scans) -> None:
    """Cards and users with the same folder share one scan."""

    async def test(client):
        ben = type(client)(client.hass, "ben", is_admin=False)
        results = await asyncio.gather(
            _titles(client),
            _titles(ben, count=1),
            _titles(ben, kind="video"),
        )
        assert results == [["d.png", "c.mp3", "b.mp4", "a.jpg"], ["d.png"], ["b.mp4"]]
        assert len(scans) == 1

    run(test)


def test_scans_again_after_a_while(run, media, scans, monkeypatch) -> None:
    """New files appear with the next scan, also for other cards."""
    now = [1000.0]
    monkeypatch.setattr(latest.time, "monotonic", lambda: now[0])

    async def test(client):
        await _titles(client)
        (media / "new.jpg").touch()
        now[0] += latest.MAX_AGE - 1
        assert (await _titles(client))[0] == "d.png"
        assert len(scans) == 1
        now[0] += 1
        assert (await _titles(client))[0] == "new.jpg"
        assert len(scans) == 2

    run(test)


def test_shared_results_leave_out_deleted_files(run, media, root, scans) -> None:
    """Neither the trash nor another program leaves them on the card."""

    async def test(client):
        assert await _titles(client, count=2) == ["d.png", "c.mp3"]
        result = await client.call(ws_delete, media_id=f"{root}/sub/deep/d.png")
        assert await _titles(client, count=2) == ["c.mp3", "b.mp4"]
        await client.call(ws_trash_restore, trash_id=result["trash_id"])
        assert await _titles(client, count=2) == ["d.png", "c.mp3"]
        (media / "sub" / "c.mp3").unlink()
        assert await _titles(client, count=2) == ["d.png", "b.mp4"]
        await client.call(ws_delete_forever, media_id=f"{root}/sub", folder=True)
        assert await _titles(client) == ["b.mp4", "a.jpg"]

    run(test)


def test_deleting_during_a_scan(run, root, scans) -> None:
    """What the scan had already found is neither shown nor remembered."""

    async def test(client):
        running = asyncio.create_task(_titles(client))
        await asyncio.sleep(0.01)
        await client.call(ws_delete, media_id=f"{root}/a.jpg")
        assert "a.jpg" not in await running
        assert "a.jpg" not in await _titles(client)
        assert len(scans) == 2

    run(test)


def test_shared_results_check_paths_first(run, media, root, scans) -> None:
    """A remembered result does not open the way to anything else."""

    async def test(client):
        await _titles(client)
        await _titles(client, media_id=root)
        for name in ("..", ".hidden", TRASH_DIR):
            code = await client.call(ws_latest, media_id=f"{root}/{name}")
            assert code == "invalid_format"
        client.hass.config.media_dirs = {"other": str(media)}
        assert await client.call(ws_latest, media_id=root) == "invalid_format"

    run(test)


def test_failed_scans_are_not_remembered(run, media, root) -> None:
    """A drive that is back shows its files at once."""

    async def test(client):
        await _titles(client, media_id=root)
        media.rename(media.parent / "offline")
        try:
            codes = await asyncio.gather(
                *(client.call(ws_latest, media_id=root) for _ in range(3))
            )
            assert codes == ["not_found"] * 3
        finally:
            (media.parent / "offline").rename(media)
        assert len(await _titles(client, media_id=root)) == 4

    run(test)
