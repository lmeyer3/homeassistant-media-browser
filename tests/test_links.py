"""Tests for links to files and folders, which the panel opens by browsing."""

import pytest

from custom_components.media_explorer import library
from custom_components.media_explorer.api import (
    ws_browse,
    ws_delete,
    ws_resolve,
    ws_trash_restore,
)
from custom_components.media_explorer.const import LOCAL_PREFIX
from custom_components.media_explorer.trash import TRASH_DIR


@pytest.fixture(params=[True, False], ids=["admin", "user"])
def is_admin(request) -> bool:
    """Run a test as administrator and as normal user."""
    return request.param


def test_link_to_file(run, media, root, is_admin) -> None:
    """Files are told apart from folders, also with special characters."""
    (media / "sub" / "1 #?%20ä.jpg").touch()

    async def test(client):
        client.user.is_admin = is_admin
        for name in ("a.jpg", "a.jpg/", "sub/c.mp3", "sub/1 #?%20ä.jpg"):
            assert await client.call(ws_browse, media_id=f"{root}/{name}") == "is_file"
        result = await client.call(ws_browse, media_id=f"{root}/sub")
        assert result["title"] == "sub"

    run(test)


def test_link_to_nothing(run, root, is_admin) -> None:
    """Files that are not listed do not exist, whatever they are."""

    async def test(client):
        client.user.is_admin = is_admin
        for name in ("gone.jpg", "sub/gone", "notes.txt", "a.jpg/b.jpg"):
            code = await client.call(ws_browse, media_id=f"{root}/{name}")
            assert code == "not_found"

    run(test)


def test_link_outside_media_folders(run, media, root, is_admin) -> None:
    """Links are refused before anything is looked up."""
    (media.parent / "secret.jpg").touch()

    async def test(client):
        client.user.is_admin = is_admin
        for media_id in (
            f"{root}/../secret.jpg",
            f"{root}/sub/../../secret.jpg",
            f"{root}/{media.parent}/secret.jpg",
            f"{root}/.hidden.jpg",
            f"{LOCAL_PREFIX}/other/a.jpg",
        ):
            for command in (ws_browse, ws_resolve):
                assert await client.call(command, media_id=media_id) == "invalid_format"

    run(test)


def test_link_to_deleted_file(run, media, root, is_admin) -> None:
    """Neither the old link nor one into the trash opens a deleted file."""

    async def test(client):
        link = f"{root}/a.jpg"
        trash_id = (await client.call(ws_delete, media_id=link))["trash_id"]
        client.user.is_admin = is_admin
        assert await client.call(ws_browse, media_id=link) == "not_found"
        content = media / TRASH_DIR / f".{trash_id}" / "a.jpg"
        assert content.is_file()
        for path in (content, content.parent, content.parent.parent):
            media_id = f"{root}/{path.relative_to(media)}"
            for command in (ws_browse, ws_resolve):
                assert await client.call(command, media_id=media_id) == "invalid_format"
        client.user.is_admin = True
        await client.call(ws_trash_restore, trash_id=trash_id)
        assert await client.call(ws_browse, media_id=link) == "is_file"

    run(test)


def test_linked_file_is_never_cut_off(run, root, monkeypatch) -> None:
    """The viewer needs the file even if there are too many newer ones."""
    monkeypatch.setattr(library, "MAX_RECURSIVE_ITEMS", 2)

    async def test(client):
        async def titles(**message):
            result = await client.call(
                ws_browse, media_id=root, recursive=True, **message
            )
            return [item["title"] for item in result["items"]]

        assert await titles() == ["d.png", "c.mp3"]
        assert await titles(file=f"{root}/a.jpg") == ["a.jpg", "d.png"]
        # Asking for a file does not make it appear
        assert await titles(file=f"{root}/.hidden.jpg") == ["d.png", "c.mp3"]

    run(test)


def test_only_media_folder_is_missing(run, media, root) -> None:
    """The panel then shows the top level, for which it needs this answer."""

    async def test(client):
        client.hass.config.media_dirs = {"local": str(media / "offline")}
        for media_id in (LOCAL_PREFIX, f"{LOCAL_PREFIX}/", root, f"{root}/a.jpg"):
            assert await client.call(ws_browse, media_id=media_id) == "not_found"

    run(test)
