"""Tests for reading local media folders."""

import os

import pytest

from custom_components.media_explorer import library
from custom_components.media_explorer.const import LOCAL_PREFIX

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
