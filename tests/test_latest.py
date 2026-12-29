"""Tests for the latest files, which the dashboard card shows."""

import os

import pytest
import voluptuous as vol

from custom_components.media_explorer.api import ws_browse, ws_delete, ws_latest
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
