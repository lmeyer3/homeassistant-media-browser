"""Tests for reading local media folders."""

import os
from types import SimpleNamespace

import pytest

from custom_components.media_explorer import library
from custom_components.media_explorer.const import LOCAL_PREFIX
from custom_components.media_explorer.thumbnails import ThumbnailCache

ROOT = f"{LOCAL_PREFIX}/local"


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


@pytest.fixture
def hass_cache(tmp_path_factory):
    """Create a thumbnail cache outside the media folder."""
    base = tmp_path_factory.mktemp("config")
    config = SimpleNamespace(path=lambda *parts: str(base.joinpath(*parts)))
    return ThumbnailCache(SimpleNamespace(config=config))


@pytest.mark.parametrize(
    "media_id",
    [
        f"{ROOT}/../secret.jpg",
        f"{ROOT}/sub/../../secret.jpg",
        f"{ROOT}//etc/passwd",
        f"{ROOT}/.hidden.jpg",
        f"{ROOT}/.storage/image.jpg",
        f"{ROOT}/a\0.jpg",
        f"{LOCAL_PREFIX}/other/a.jpg",
        LOCAL_PREFIX,
        "media-source://media_sourcefoo/local",
        "",
    ],
)
def test_rejects_ids_outside_media_folders(media_id) -> None:
    """IDs come from the client and must never leave the media folders."""
    with pytest.raises(library.InvalidMediaId):
        library.parse_id({"local": "/media"}, media_id)


def test_parses_valid_ids() -> None:
    """Valid IDs are split into media dir and location."""
    dirs = {"local": "/media"}
    assert library.parse_id(dirs, ROOT) == ("local", "")
    assert library.parse_id(dirs, f"{ROOT}/x/1 #?.jpg") == ("local", "x/1 #?.jpg")


def test_list_folder(media) -> None:
    """Folders and media are listed with metadata, everything else is not."""
    (media / "broken.jpg").symlink_to(media / "missing.jpg")
    items = {item["title"]: item for item in library.list_folder(media, ROOT)}
    assert set(items) == {"a.jpg", "b.mp4", "sub"}
    assert items["sub"]["type"] == "folder"
    assert items["b.mp4"] == {
        "id": f"{ROOT}/b.mp4",
        "title": "b.mp4",
        "type": "video",
        "mime": "video/mp4",
        "mtime": 1001,
        "size": 2,
    }


def test_list_recursive_survives_symlink_loop(media) -> None:
    """Each file is listed once even if a link points back up."""
    (media / "sub" / "loop").symlink_to(media)
    items, truncated = library.list_recursive(media, ROOT)
    assert sorted((i["folder"], i["title"]) for i in items) == [
        ("", "a.jpg"),
        ("", "b.mp4"),
        ("sub", "c.mp3"),
        ("sub/deep", "d.png"),
    ]
    assert not truncated


def test_list_recursive_keeps_newest(media, monkeypatch) -> None:
    """The limit drops the oldest files."""
    monkeypatch.setattr(library, "MAX_RECURSIVE_ITEMS", 2)
    items, truncated = library.list_recursive(media, ROOT)
    assert [item["title"] for item in items] == ["d.png", "c.mp3"]
    assert truncated


def test_inspect_folder_counts_hidden_files(media) -> None:
    """Files the panel does not show are reported too."""
    (media / "sub" / ".secret").touch()
    (media / "sub" / "notes.txt").touch()
    contents = library.inspect_folder(media / "sub", [str(media)])
    assert {file.name for file in contents.media} == {"c.mp3", "d.png"}
    assert contents.other == 2


def test_delete_folder(hass_cache, media) -> None:
    """The folder goes with its thumbnails, link targets stay."""
    (media / "sub" / "link").symlink_to(media / "a.jpg")
    (media / "keep").mkdir()
    (media / "keep" / "e.jpg").touch()
    (media / "sub" / "keeplink").symlink_to(media / "keep")
    hass_cache._dir.mkdir(parents=True)
    thumbnail = hass_cache._dir / hass_cache._key(media / "sub/deep/d.png")
    thumbnail.touch()
    hass_cache.delete_folder(media / "sub", [str(media)])
    assert not (media / "sub").exists()
    assert not thumbnail.exists()
    assert (media / "a.jpg").exists()
    assert (media / "keep" / "e.jpg").exists()


def test_delete_linked_folder_keeps_target(hass_cache, media) -> None:
    """Deleting a link never touches what it points to."""
    (media / "link").symlink_to(media / "sub")
    assert library.inspect_folder(media / "link", [str(media)]).is_link
    hass_cache.delete_folder(media / "link", [str(media)])
    assert not (media / "link").is_symlink()
    assert (media / "sub" / "c.mp3").exists()


@pytest.mark.parametrize("protected", ["", "sub", "sub/deep"])
def test_refuses_protected_folders(hass_cache, media, protected) -> None:
    """Folders holding a media folder or the configuration stay."""
    target = media / "sub" if protected else media
    with pytest.raises(library.ProtectedFolder):
        hass_cache.delete_folder(target, [str(media / protected)])
    assert (media / "sub" / "deep" / "d.png").exists()


def test_refuses_other_file_systems(hass_cache, media, monkeypatch) -> None:
    """A network share mounted somewhere below is never emptied."""
    real_stat = os.stat

    def fake_stat(path, *args, **kwargs):
        result = real_stat(path, *args, **kwargs)
        if str(path).endswith("deep"):
            values = list(result)
            values[2] += 1  # st_dev
            return os.stat_result(values)
        return result

    monkeypatch.setattr(library.os, "stat", fake_stat)
    with pytest.raises(library.ProtectedFolder):
        hass_cache.delete_folder(media / "sub", [str(media)])
    assert (media / "sub" / "c.mp3").exists()
