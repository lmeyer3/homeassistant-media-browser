"""Tests for the dates photos were taken."""

from datetime import UTC, datetime
import os
from zoneinfo import ZoneInfo

from PIL import Image
import pytest

from custom_components.media_explorer import dates
from custom_components.media_explorer.api import ws_browse, ws_set_folder
from custom_components.media_explorer.const import DATA_DATES
from custom_components.media_explorer.dates import PhotoDates, read_taken

BERLIN = ZoneInfo("Europe/Berlin")
ORIGINAL, DIGITIZED, OFFSET = 0x9003, 0x9004, 0x9011


def _photo(path, **tags):
    exif = Image.Exif()
    exif[0x8769] = {int(tag[1:]): value for tag, value in tags.items()}
    exif.load(exif.tobytes())  # Pillow saves a TIFF only from data it has read
    Image.new("RGB", (8, 8)).save(path, exif=exif)
    return path


def _tags(original=None, digitized=None, offset=None):
    values = {ORIGINAL: original, DIGITIZED: digitized, OFFSET: offset}
    return {f"_{tag}": value for tag, value in values.items() if value is not None}


@pytest.mark.parametrize("name", ["a.jpg", "a.png", "a.webp", "a.tif"])
def test_reads_date_taken(tmp_path, name) -> None:
    """All formats with EXIF data that Pillow knows are read."""
    path = _photo(tmp_path / name, **_tags("2019:07:14 12:00:00"))
    # Summer time in Berlin
    assert read_taken(path, BERLIN) == datetime(2019, 7, 14, 10, tzinfo=UTC).timestamp()


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        (_tags("2020:01:01 12:00:00", offset="+05:30"), (2020, 1, 1, 6, 30)),
        (_tags("2020:01:01 12:00:00", offset="   :  "), (2020, 1, 1, 11)),
        (_tags("2020:01:01 12:00:00\0"), (2020, 1, 1, 11)),
        (_tags("0000:00:00 00:00:00", "2020:01:01 12:00:00"), (2020, 1, 1, 11)),
        (_tags("1965:01:01 12:00:00"), (1965, 1, 1, 11)),
        (_tags("0000:00:00 00:00:00"), None),
        (_tags("    :  :     :  :  "), None),
        (_tags("0001:01:01 00:00:00", offset="+14:00"), None),
        (_tags("yesterday"), None),
        ({}, None),
    ],
)
def test_understands_what_cameras_write(tmp_path, tags, expected) -> None:
    """Time zones count if there is one, and nonsense does not."""
    taken = read_taken(_photo(tmp_path / "a.jpg", **tags), BERLIN)
    assert taken == (expected and datetime(*expected, tzinfo=UTC).timestamp())


@pytest.mark.parametrize("content", [b"", b"x", b"\xff\xd8\xff\xe1\x00\x10Exif\0\0MM"])
def test_broken_photos_have_no_date(tmp_path, content) -> None:
    """Files that Pillow cannot read do no harm."""
    path = tmp_path / "a.jpg"
    path.write_bytes(content)
    assert read_taken(path, BERLIN) is None


def test_browse_adds_date_taken(run, media, root) -> None:
    """Only on request, only for photos that have one, also in subfolders."""
    _photo(media / "sub" / "photo #1.jpg", **_tags("2019:07:14 12:00:00", None, "Z"))

    async def test(client):
        async def taken(**message):
            result = await client.call(ws_browse, media_id=root, **message)
            return {i["title"]: i["taken"] for i in result["items"] if "taken" in i}

        assert await taken(recursive=True) == {}
        assert await taken(taken=True) == {}
        date = datetime(2019, 7, 14, 12, tzinfo=UTC).timestamp()
        assert await taken(taken=True, recursive=True) == {"photo #1.jpg": date}
        assert (
            await client.call(ws_set_folder, media_id=root, settings={"sort": "taken"})
            is None
        )

    run(test)


def test_reads_each_photo_once(run, media, root, monkeypatch) -> None:
    """Known dates survive a restart; changed files are read again."""
    read = []

    def _read(path, zone):
        read.append(path.name)
        if path.name == "offline.jpg":
            raise OSError(5, "Input/output error")
        return read_taken(path, zone)

    monkeypatch.setattr(dates, "read_taken", _read)
    (media / "sub" / "b.jpg").write_bytes(b"x")
    (media / "sub" / "offline.jpg").write_bytes(b"x")
    photo = _photo(media / "sub" / "a.jpg", **_tags("2019:07:14 12:00:00"))

    async def test(client):
        async def browse():
            read.clear()
            result = await client.call(ws_browse, media_id=f"{root}/sub", taken=True)
            return {i["title"]: "taken" in i for i in result["items"]}, sorted(read)

        shown = {"a.jpg": True, "b.jpg": False, "c.mp3": False, "deep": False}
        shown["offline.jpg"] = False
        assert await browse() == (shown, ["a.jpg", "b.jpg", "offline.jpg"])
        # A drive that did not answer may do so next time
        assert await browse() == (shown, ["offline.jpg"])
        store = client.hass.data[DATA_DATES]
        await store._store.async_save(store._dates)
        client.hass.data[DATA_DATES] = PhotoDates(client.hass)
        await client.hass.data[DATA_DATES].async_load()
        assert await browse() == (shown, ["offline.jpg"])
        os.utime(photo, (5000, 5000))
        assert await browse() == (shown, ["a.jpg", "offline.jpg"])

    run(test)


def test_limits_remembered_dates(run, media, root, monkeypatch) -> None:
    """The storage does not grow forever, and a large folder still works."""
    monkeypatch.setattr(dates, "MAX_DATES", 2)
    for index in range(4):
        _photo(media / "sub" / f"{index}.jpg", **_tags("2019:07:14 12:00:00"))

    async def test(client):
        result = await client.call(ws_browse, media_id=f"{root}/sub", taken=True)
        assert sum("taken" in item for item in result["items"]) == 4
        assert len(client.hass.data[DATA_DATES]._dates) == 2

    run(test)
