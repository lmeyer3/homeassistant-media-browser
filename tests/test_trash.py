"""Tests for deleting, restoring and expiring."""

import errno
import json
import os
from pathlib import Path
import time

from aiohttp import web
import pytest

from custom_components.media_explorer import library, trash as trash_module
from custom_components.media_explorer.api import (
    ws_browse,
    ws_delete,
    ws_delete_forever,
    ws_folder_info,
    ws_trash_delete,
    ws_trash_list,
    ws_trash_restore,
)
from custom_components.media_explorer.const import DATA_CACHE, DATA_TRASH
from custom_components.media_explorer.trash import TRASH_DIR, TRASH_MAX_AGE, Trash
from homeassistant.components.media_player import BrowseError
from homeassistant.components.media_source.const import DOMAIN
from homeassistant.components.media_source.error import Unresolvable
from homeassistant.components.media_source.local_source import (
    LocalMediaView,
    LocalSource,
)
from homeassistant.components.media_source.models import MediaSourceItem


async def _trash(client):
    return (await client.call(ws_trash_list))["items"]


def _tree(folder: Path) -> set[str]:
    return {str(path.relative_to(folder)) for path in folder.rglob("*")}


def test_delete_and_restore_file(run, media, root) -> None:
    """A file comes back unchanged, and no trash folder is left behind."""
    before = _tree(media)

    async def test(client):
        cache = client.hass.data[DATA_CACHE]
        cache._dir.mkdir(parents=True)
        (thumbnail := cache._dir / cache._key(media / "sub/c.mp3")).touch()
        result = await client.call(ws_delete, media_id=f"{root}/sub/c.mp3")
        assert not (media / "sub/c.mp3").exists()
        assert not thumbnail.exists()
        [item] = await _trash(client)
        assert item.pop("deleted") == pytest.approx(time.time(), abs=60)
        assert item == {
            "id": result["trash_id"],
            "title": "c.mp3",
            "folder": "local/sub",
            "type": "audio",
            "size": 5,
        }
        result = await client.call(ws_trash_restore, trash_id=item["id"])
        assert result == {"name": "c.mp3"}
        assert (media / "sub/c.mp3").read_bytes() == b"xxxxx"
        assert (media / "sub/c.mp3").stat().st_mtime == 1004
        assert _tree(media) == before
        again = await client.call(ws_trash_restore, trash_id=item["id"])
        assert again == "not_found"

    run(test)


def test_delete_and_restore_folder(run, media, root) -> None:
    """A folder keeps hidden files and links, and link targets are not touched."""
    (media / "sub" / ".secret").touch()
    (media / "sub" / "link").symlink_to(media / "a.jpg")
    before = _tree(media)

    async def test(client):
        info = await client.call(ws_folder_info, media_id=f"{root}/sub")
        assert info == {"is_link": False, "files": 4, "other": 2}
        await client.call(ws_delete, media_id=f"{root}/sub/", folder=True)
        assert not (media / "sub").exists()
        [item] = await _trash(client)
        assert (item["title"], item["type"]) == ("sub", "folder")
        await client.call(ws_trash_restore, trash_id=item["id"])
        assert _tree(media) == before

        await client.call(ws_delete, media_id=f"{root}/sub", folder=True)
        [item] = await _trash(client)
        assert await client.call(ws_trash_delete, trash_id=item["id"]) is None
        assert await _trash(client) == []
        assert (media / "a.jpg").exists()
        assert not (media / TRASH_DIR).exists()

    run(test)


def test_links(run, media, root) -> None:
    """Only the link moves and is purged, never what it points to."""
    (media / "folder").symlink_to("sub")
    (media / "file.jpg").symlink_to("a.jpg")

    async def test(client):
        await client.call(ws_delete, media_id=f"{root}/folder", folder=True)
        await client.call(ws_delete, media_id=f"{root}/file.jpg")
        for item in await _trash(client):
            await client.call(ws_trash_restore, trash_id=item["id"])
        assert (media / "folder").readlink() == Path("sub")
        assert (media / "file.jpg").readlink() == Path("a.jpg")
        await client.call(ws_delete, media_id=f"{root}/folder", folder=True)
        await client.call(ws_delete, media_id=f"{root}/file.jpg")
        for item in await _trash(client):
            await client.call(ws_trash_delete, trash_id=item["id"])
        assert (media / "sub" / "c.mp3").exists()
        assert (media / "a.jpg").exists()

    run(test)


def test_trash_is_not_listed(run, media, root) -> None:
    """Neither a folder nor "Include subfolders" shows the trash."""

    async def test(client):
        await client.call(ws_delete, media_id=f"{root}/sub/c.mp3")
        for recursive in (False, True):
            result = await client.call(ws_browse, media_id=root, recursive=recursive)
            assert result["items"]
            assert all("trash" not in item["id"] for item in result["items"])
            assert all(item["title"] != "c.mp3" for item in result["items"])
        hidden = f"{root}/{TRASH_DIR}"
        assert await client.call(ws_browse, media_id=hidden) == "invalid_format"
        gone = await client.call(ws_delete, media_id=hidden, folder=True)
        assert gone == "invalid_format"

    run(test)


@pytest.mark.parametrize("taken_by", ["file", "folder", "link"])
@pytest.mark.parametrize("name", ["a.jpg", "sub"])
def test_restore_never_overwrites(run, media, root, name, taken_by) -> None:
    """If the name is taken, both stay as they are."""

    async def test(client):
        await client.call(ws_delete, media_id=f"{root}/{name}", folder=name == "sub")
        if taken_by == "file":
            (media / name).write_text("new")
        elif taken_by == "folder":
            (media / name).mkdir()
        else:
            (media / name).symlink_to("missing")
        [item] = await _trash(client)
        result = await client.call(ws_trash_restore, trash_id=item["id"])
        assert result == "already_exists"
        assert await _trash(client) == [item]
        if taken_by == "file":
            assert (media / name).read_text() == "new"

    run(test)


def test_restore_recreates_parent_folder(run, media, root) -> None:
    """The folder a file was in may be gone by now."""

    async def test(client):
        await client.call(ws_delete, media_id=f"{root}/sub/deep/d.png")
        await client.call(ws_delete, media_id=f"{root}/sub", folder=True)
        folder, file = await _trash(client)
        await client.call(ws_trash_restore, trash_id=file["id"])
        assert (media / "sub/deep/d.png").exists()
        # Restoring the file has made a new folder with the old name
        result = await client.call(ws_trash_restore, trash_id=folder["id"])
        assert result == "already_exists"
        result = await client.call(
            ws_trash_restore, trash_id=folder["id"], new_name=True
        )
        assert result == {"name": "sub (2)"}
        assert _tree(media / "sub") == {"deep", "deep/d.png"}
        assert _tree(media / "sub (2)") == {"deep", "c.mp3"}
        assert await _trash(client) == []

    run(test)


def test_restore_under_free_name(run, media, root) -> None:
    """Taken names are skipped, whatever has them, and stay as they are."""
    (media / "a (2).jpg").mkdir()
    (media / "a (3).jpg").symlink_to("missing")
    (media / "sub.v1").mkdir()

    async def test(client):
        await client.call(ws_delete, media_id=f"{root}/a.jpg")
        await client.call(ws_delete, media_id=f"{root}/sub.v1", folder=True)
        folder, file = await _trash(client)
        (media / "a.jpg").write_text("new")
        (media / "sub.v1").write_text("a file")
        result = await client.call(ws_trash_restore, trash_id=file["id"], new_name=True)
        assert result == {"name": "a (4).jpg"}
        assert (media / "a (4).jpg").read_bytes() == b"x"
        assert (media / "a.jpg").read_text() == "new"
        assert (media / "a (3).jpg").is_symlink()
        result = await client.call(
            ws_trash_restore, trash_id=folder["id"], new_name=True
        )
        assert result == {"name": "sub.v1 (2)"}
        assert (media / "sub.v1").read_text() == "a file"

    run(test)


def test_new_name_is_only_used_if_needed(run, media, root) -> None:
    """The old name is preferred."""

    async def test(client):
        await client.call(ws_delete, media_id=f"{root}/a.jpg")
        [item] = await _trash(client)
        result = await client.call(ws_trash_restore, trash_id=item["id"], new_name=True)
        assert result == {"name": "a.jpg"}

    run(test)


@pytest.mark.parametrize("new_name", [False, True])
def test_file_in_place_of_parent_folder(run, media, root, new_name) -> None:
    """Another name does not help then, and must not be tried forever."""

    async def test(client):
        for name in ("sub/c.mp3", "sub/deep/d.png"):
            await client.call(ws_delete, media_id=f"{root}/{name}")
        items = await _trash(client)
        (media / "sub").rename(media / "elsewhere")
        (media / "sub").write_text("a file")
        for item in items:
            result = await client.call(
                ws_trash_restore, trash_id=item["id"], new_name=new_name
            )
            assert result == "parent_taken"
        assert await _trash(client) == items

    run(test)


def _failing_rename(monkeypatch, fails, code=errno.EIO) -> None:
    for name in ("rename", "replace"):
        real = getattr(Path, name)

        def _rename(self, target, real=real):
            if fails(self, Path(target)):
                raise OSError(code, os.strerror(code))
            return real(self, target)

        monkeypatch.setattr(Path, name, _rename)


def test_failed_moves_lose_nothing(run, media, root, monkeypatch) -> None:
    """The item stays where it is, and nothing half done is left behind."""
    before = _tree(media)

    async def test(client):
        with monkeypatch.context() as patch:
            _failing_rename(patch, lambda *_: True)
            for name, folder in (("a.jpg", False), ("sub", True)):
                result = await client.call(
                    ws_delete, media_id=f"{root}/{name}", folder=folder
                )
                assert result == "delete_failed"
        assert _tree(media) == before
        assert await _trash(client) == []

        await client.call(ws_delete, media_id=f"{root}/a.jpg")
        [item] = await _trash(client)
        with monkeypatch.context() as patch:
            _failing_rename(patch, lambda *_: True)
            result = await client.call(ws_trash_restore, trash_id=item["id"])
            assert result == "delete_failed"
        assert not (media / "a.jpg").exists()
        await client.call(ws_trash_restore, trash_id=item["id"])
        assert _tree(media) == before

    run(test)


def test_rename_that_only_seems_to_fail(run, media, root, monkeypatch) -> None:
    """Some network shares report an error after the fact."""
    real = Path.rename

    def _rename(self, target):
        real(self, target)
        raise FileNotFoundError(self)

    async def test(client):
        with monkeypatch.context() as patch:
            patch.setattr(Path, "rename", _rename)
            await client.call(ws_delete, media_id=f"{root}/a.jpg")
        [item] = await _trash(client)
        await client.call(ws_trash_restore, trash_id=item["id"])
        assert (media / "a.jpg").exists()

    run(test)


def test_other_drive_has_its_own_trash(run, media, root, monkeypatch) -> None:
    """Items never move between drives, and the trash is found after a restart."""
    sub = media / "sub"

    def crosses(source, target):
        return source.is_relative_to(sub) != target.is_relative_to(sub)

    async def test(client):
        hass = client.hass
        with monkeypatch.context() as patch:
            _failing_rename(patch, crosses, errno.EXDEV)
            await client.call(ws_delete, media_id=f"{root}/sub/deep/d.png")
            assert not (media / TRASH_DIR).exists()
            assert (sub / TRASH_DIR).exists()
            hass.data[DATA_TRASH] = Trash(hass, hass.data[DATA_CACHE])
            assert await _trash(client) == []
            await hass.data[DATA_TRASH].async_load()
            [item] = await _trash(client)
            assert item["folder"] == "local/sub/deep"
            # It would take the trash along
            result = await client.call(ws_delete, media_id=f"{root}/sub", folder=True)
            assert result == "protected_folder"
            await client.call(ws_trash_restore, trash_id=item["id"])
        assert (sub / "deep/d.png").exists()
        await client.call(ws_delete, media_id=f"{root}/sub", folder=True)
        assert not sub.exists()

    run(test)


def test_expires_after_a_while(run, media, root) -> None:
    """Only what has been in the trash for long enough is deleted for good."""

    async def test(client):
        await client.call(ws_delete, media_id=f"{root}/a.jpg")
        await client.call(ws_delete, media_id=f"{root}/sub", folder=True)
        folder, file = await _trash(client)
        info = media / TRASH_DIR / f"{folder['id']}.json"
        data = json.loads(info.read_text())
        info.write_text(json.dumps({**data, "deleted": time.time() - TRASH_MAX_AGE - 9}))
        await client.hass.data[DATA_TRASH].async_expire()
        assert await _trash(client) == [file]
        assert not (media / TRASH_DIR / f".{folder['id']}").exists()

    run(test)


@pytest.mark.parametrize(
    "info",
    [
        '{"location": "../evil.jpg", "folder": false, "deleted": 1}',
        '{"location": "/evil.jpg", "folder": false, "deleted": 1}',
        '{"location": ".evil.jpg", "folder": false, "deleted": 1}',
        '{"location": "", "folder": false, "deleted": 1}',
        '{"location": "a.jpg"}',
        "[]",
        "",
    ],
)
def test_ignores_damaged_items(run, media, root, info) -> None:
    """A manipulated trash must not reach outside the media folder."""

    async def test(client):
        result = await client.call(ws_delete, media_id=f"{root}/a.jpg")
        trash_id = result["trash_id"]
        (media / TRASH_DIR / f"{trash_id}.json").write_text(info)
        assert await _trash(client) == []
        await client.hass.data[DATA_TRASH].async_expire()
        assert (media / TRASH_DIR / f".{trash_id}" / "a.jpg").exists()
        for bad in (trash_id, "../a", "", f"../{TRASH_DIR}/{trash_id}"):
            assert await client.call(ws_trash_restore, trash_id=bad) == "not_found"
            assert await client.call(ws_trash_delete, trash_id=bad) == "not_found"

    run(test)


def test_administrators_only(run, media, root) -> None:
    """Other users can neither delete nor see or change the trash."""

    async def test(client):
        await client.call(ws_delete, media_id=f"{root}/a.jpg")
        [item] = await _trash(client)
        client.user.is_admin = False
        for command, message in (
            (ws_delete, {"media_id": f"{root}/b.mp4"}),
            (ws_delete_forever, {"media_id": f"{root}/b.mp4"}),
            (ws_folder_info, {"media_id": f"{root}/sub"}),
            (ws_trash_list, {}),
            (ws_trash_restore, {"trash_id": item["id"]}),
            (ws_trash_delete, {"trash_id": item["id"]}),
        ):
            assert await client.call(command, **message) == "unauthorized"
        assert (media / "b.mp4").exists()
        assert (media / TRASH_DIR / f".{item['id']}" / "a.jpg").exists()

    run(test)


@pytest.mark.parametrize("delete", [ws_delete, ws_delete_forever])
def test_refuses_what_must_stay(run, media, root, delete) -> None:
    """Only media files, and folders without protected paths, can be deleted."""

    async def test(client):
        for name, folder, error in (
            ("", True, "protected_folder"),
            ("/", True, "protected_folder"),
            ("/notes.txt", False, "not_supported"),
            ("/sub", False, "not_supported"),
            ("/missing.jpg", False, "not_found"),
            ("/a.jpg", True, "not_found"),
            ("/../a.jpg", False, "invalid_format"),
        ):
            result = await client.call(delete, media_id=root + name, folder=folder)
            assert result == error
        client.hass.config.media_dirs["other"] = str(media / "sub" / "deep")
        for folder in ("sub", "sub/deep"):
            result = await client.call(
                delete, media_id=f"{root}/{folder}", folder=True
            )
            assert result == "protected_folder"
        assert (media / "sub" / "deep" / "d.png").exists()

    run(test)


def test_refuses_other_file_systems(run, media, root, monkeypatch) -> None:
    """A network share mounted somewhere below is never moved."""
    real_stat = os.stat

    def fake_stat(path, *args, **kwargs):
        result = real_stat(path, *args, **kwargs)
        if str(path).endswith("deep"):
            values = list(result)
            values[2] += 1  # st_dev
            return os.stat_result(values)
        return result

    async def test(client):
        monkeypatch.setattr(library.os, "stat", fake_stat)
        result = await client.call(ws_delete, media_id=f"{root}/sub", folder=True)
        assert result == "protected_folder"

    run(test)


def test_refuses_mounts_of_the_same_drive(run, media, root, monkeypatch) -> None:
    """Bind mounts look like normal folders, also to purging."""

    async def test(client):
        with monkeypatch.context() as patch:
            patch.setattr(library, "_mount_points", lambda: [media / "sub" / "deep"])
            result = await client.call(ws_delete, media_id=f"{root}/sub", folder=True)
            assert result == "protected_folder"
        await client.call(ws_delete, media_id=f"{root}/sub", folder=True)
        [item] = await _trash(client)
        mounted = media / TRASH_DIR / f".{item['id']}" / "sub" / "deep"
        with monkeypatch.context() as patch:
            patch.setattr(library, "_mount_points", lambda: [mounted])
            result = await client.call(ws_trash_delete, trash_id=item["id"])
            assert result == "protected_folder"
        assert (mounted / "d.png").exists()

    run(test)


def test_reads_mount_points(monkeypatch) -> None:
    """Spaces in mount points are escaped by the kernel."""
    line = "36 35 98:0 / /media/my\\040nas rw,noatime - ext4 /dev/sda rw\n"
    monkeypatch.setattr(Path, "read_text", lambda *_, **__: line)
    assert library._mount_points() == [Path("/media/my nas")]


def test_core_media_source_refuses_the_trash(run, media, root) -> None:
    """Users could otherwise browse and open deleted files with core's commands."""

    async def test(client):
        hass = client.hass
        await client.call(ws_delete, media_id=f"{root}/a.jpg")
        await client.call(ws_delete, media_id=f"{root}/sub", folder=True)
        source = LocalSource(hass, DOMAIN, "", hass.config.media_dirs, "/media")
        view = LocalMediaView(hass, source)

        def item(path):
            return MediaSourceItem(hass, DOMAIN, f"local/{path}", None)

        # The checks below would pass for any path if these did not work
        assert (await source.async_browse_media(item(""))).children
        assert (await source.async_resolve_media(item("b.mp4"))).url
        await view._validate_media_path("local", "b.mp4")

        paths = [path for path in _tree(media) if path.startswith(TRASH_DIR)]
        assert any(path.endswith("a.jpg") for path in paths)
        assert any(path.endswith("sub/deep/d.png") for path in paths)
        for path in (path for name in paths for path in (name, f"./{name}")):
            with pytest.raises(BrowseError):
                await source.async_browse_media(item(path))
            with pytest.raises(Unresolvable):
                await source.async_resolve_media(item(path))
            with pytest.raises(web.HTTPBadRequest):
                await view._validate_media_path("local", path)
        # Should core ever allow the ~, hidden names still do not get listed
        listing = source._browse_media("local", TRASH_DIR)
        assert listing.children == []

    run(test)


@pytest.mark.parametrize("code", [errno.ENOSPC, errno.EDQUOT])
@pytest.mark.parametrize("fails", ["mkdir", "open"])
def test_full_drive(run, media, root, monkeypatch, fails, code) -> None:
    """Nothing is deleted for good unless that is asked for explicitly."""
    before = _tree(media)

    def _full(*_, **__):
        raise OSError(code, os.strerror(code))

    async def test(client):
        cache = client.hass.data[DATA_CACHE]
        cache._dir.mkdir(parents=True)
        (thumbnail := cache._dir / cache._key(media / "sub/deep/d.png")).touch()
        if fails == "mkdir":
            monkeypatch.setattr(Path, "mkdir", _full)
        else:  # There is space for the folder, but not for the file in it
            monkeypatch.setattr(trash_module.os, "fsync", _full)
        items = ((f"{root}/a.jpg", False), (f"{root}/sub", True))
        for media_id, folder in items:
            result = await client.call(ws_delete, media_id=media_id, folder=folder)
            assert result == "no_space"
        assert _tree(media) == before
        assert thumbnail.exists()
        for media_id, folder in items:
            result = await client.call(
                ws_delete_forever, media_id=media_id, folder=folder
            )
            assert result == {"trash_id": None}
        assert _tree(media) == {"b.mp4", ".hidden.jpg", "notes.txt"}
        assert not thumbnail.exists()
        assert await _trash(client) == []

    run(test)


def test_delete_forever_keeps_link_targets(run, media, root) -> None:
    """Without the trash, too, only the link goes."""
    (media / "folder").symlink_to("sub")

    async def test(client):
        await client.call(ws_delete_forever, media_id=f"{root}/folder", folder=True)
        assert not (media / "folder").is_symlink()
        assert (media / "sub" / "c.mp3").exists()

    run(test)


def test_other_errors_do_not_offer_deleting_forever(
    run, media, root, monkeypatch
) -> None:
    """A read-only drive, for example, is just an error."""
    _failing_rename(monkeypatch, lambda *_: True, errno.EROFS)

    async def test(client):
        result = await client.call(ws_delete, media_id=f"{root}/a.jpg")
        assert result == "delete_failed"

    run(test)
