"""WebSocket commands and HTTP view used by the panel."""

from collections.abc import Awaitable, Callable
from datetime import timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

from aiohttp import web
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView
from homeassistant.components.http.auth import async_sign_path
from homeassistant.components.media_player import BrowseError, BrowseMedia
from homeassistant.components.media_source import async_browse_media
from homeassistant.core import HomeAssistant, callback

from .const import (
    DATA_DATES,
    DATA_LATEST,
    DATA_TRASH,
    DATA_USERS,
    DOMAIN,
    LOCAL_PREFIX,
)
from .dates import PhotoDates
from .latest import MAX_COUNT, LatestFiles
from .library import (
    InvalidMediaId,
    ProtectedFolder,
    is_local,
    is_media_file,
    list_folder,
    list_recursive,
    media_type,
    missing_folders,
    parse_id,
)
from .thumbnails import ThumbnailCache
from .trash import NoSpace, ParentTaken, Trash
from .user_data import TooManyFavourites, UserData

URL_EXPIRY = timedelta(hours=24)
CLASS_TO_TYPE = {"image": "image", "video": "video", "movie": "video", "music": "audio"}
# Only offers a text prompt in core's browser; there is nothing to browse
HIDDEN_SOURCES = ("media-source://tts",)
MEDIA_ID = vol.All(str, vol.Length(max=4096))


def _sign(hass: HomeAssistant, url: str) -> str:
    """Sign a URL path for the user of the current WebSocket connection."""
    # The result is unescaped, which breaks names containing # or ?
    path, _, query = async_sign_path(hass, url, URL_EXPIRY).rpartition("?")
    return f"{quote(path)}?{query}"


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/browse",
        vol.Optional("media_id", default=""): str,
        vol.Optional("recursive", default=False): bool,
        # Add when photos were taken, which has to be read from each new file
        vol.Optional("taken", default=False): bool,
        # A file that a link points to, to list it in any case
        vol.Optional("file"): str,
        # Choosing a folder for a dashboard is no visit
        vol.Optional("visit", default=True): bool,
    }
)
@websocket_api.async_response
async def ws_browse(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List a folder of any media source."""
    media_id: str = msg["media_id"]
    users: UserData = hass.data[DATA_USERS]
    # Before listing, so that nothing added meanwhile is missed next time
    new_since = users.visit(connection.user.id) if msg["visit"] else None
    stars = users.stars(connection.user.id)
    keep = stars | {msg["file"]} if "file" in msg else stars
    try:
        if is_local(media_id):
            result = await _async_browse_local(
                hass, media_id, msg["recursive"], msg["taken"], keep
            )
        else:
            result = await _async_browse_source(hass, media_id)
        pins = users.pins(connection.user.id)
        if not media_id:
            result["pins"] = await _async_check_pins(hass, pins)
    except InvalidMediaId as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
    except (FileNotFoundError, NotADirectoryError):
        # The panel opens links to files and folders alike
        if await _async_is_media_file(hass, media_id):
            connection.send_error(msg["id"], "is_file", "This is a file")
            return
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_FOUND, "Folder does not exist"
        )
    except (BrowseError, OSError) as err:
        connection.send_error(msg["id"], "browse_failed", str(err))
    else:
        for item in result["items"]:
            if item["id"] in stars:
                item["starred"] = True
            if item["type"] == "video" and (
                progress := users.progress(
                    connection.user.id, item["id"], item.get("mtime")
                )
            ):
                item["progress"] = progress
        result["pinned"] = any(pin["id"] == result["id"] for pin in pins)
        connection.send_result(msg["id"], {**result, "new_since": new_since})


async def _async_is_media_file(hass: HomeAssistant, media_id: str) -> bool:
    media_dirs = hass.config.media_dirs
    try:
        dir_id, location = parse_id(media_dirs, media_id)
    except InvalidMediaId:  # The top level, if the only media folder is missing
        return False
    path = Path(media_dirs[dir_id], location)
    return await hass.async_add_executor_job(is_media_file, path)


async def _async_check_pins(
    hass: HomeAssistant, pins: list[dict[str, str]]
) -> list[dict[str, Any]]:
    """Mark pinned folders that are gone, as far as that can be told."""
    media_dirs = hass.config.media_dirs
    folders: dict[str, Path] = {}
    missing: set[str] = set()
    for pin in pins:
        if not is_local(pin["id"]) or pin["id"] == LOCAL_PREFIX:
            continue
        try:
            dir_id, location = parse_id(media_dirs, pin["id"])
        except InvalidMediaId:  # The media folder is no longer configured
            missing.add(pin["id"])
        else:
            folders[pin["id"]] = Path(media_dirs[dir_id], location)
    missing |= await hass.async_add_executor_job(missing_folders, folders)
    return [{**pin, "missing": pin["id"] in missing} for pin in pins]


async def _async_browse_local(
    hass: HomeAssistant, media_id: str, recursive: bool, taken: bool, keep: set[str]
) -> dict[str, Any]:
    media_dirs = hass.config.media_dirs
    media_id = media_id.rstrip("/")
    if media_id == LOCAL_PREFIX:
        if len(media_dirs) != 1:
            return {
                "id": media_id,
                "title": None,
                "local": False,
                "items": [
                    {"id": f"{LOCAL_PREFIX}/{name}", "title": name, "type": "folder"}
                    for name in media_dirs
                ],
            }
        media_id = f"{LOCAL_PREFIX}/{next(iter(media_dirs))}"
    dir_id, location = parse_id(media_dirs, media_id)
    path = Path(media_dirs[dir_id], location)
    truncated = False
    if recursive:
        items, truncated = await hass.async_add_executor_job(
            list_recursive, path, media_id, keep
        )
    else:
        items = await hass.async_add_executor_job(list_folder, path, media_id)
    if taken:
        dates: PhotoDates = hass.data[DATA_DATES]
        await dates.async_add(items, path, media_id)
    return {
        "id": media_id,
        "title": path.name if location else dir_id,
        "local": True,
        "items": items,
        "truncated": truncated,
    }


async def _async_browse_source(hass: HomeAssistant, media_id: str) -> dict[str, Any]:
    media = await async_browse_media(hass, media_id or None)
    return {
        "id": media_id,
        "title": media.title,
        "local": False,
        "items": [
            _convert(hass, child)
            for child in media.children or []
            if child.media_content_id not in HIDDEN_SOURCES
        ],
    }


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/latest",
        # Without a folder, the files of all media folders
        vol.Optional("media_id", default=LOCAL_PREFIX): str,
        vol.Optional("count", default=6): vol.All(int, vol.Range(min=1, max=MAX_COUNT)),
        vol.Optional("kind", default="all"): vol.In(("all", "image", "video", "audio")),
        vol.Optional("recursive", default=True): bool,
    }
)
@websocket_api.async_response
async def ws_latest(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the newest local files, for the dashboard card.

    This is no visit, as dashboards can stay open all day.
    """
    media_dirs = hass.config.media_dirs
    media_id = msg["media_id"].rstrip("/")
    try:
        if media_id == LOCAL_PREFIX:
            folders = {
                f"{LOCAL_PREFIX}/{name}": Path(path) for name, path in media_dirs.items()
            }
        else:
            dir_id, location = parse_id(media_dirs, media_id)
            folders = {media_id: Path(media_dirs[dir_id], location)}
        latest: LatestFiles = hass.data[DATA_LATEST]
        items = await latest.async_get(
            folders, msg["count"], msg["kind"], msg["recursive"]
        )
    except InvalidMediaId as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
    except (FileNotFoundError, NotADirectoryError):
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_FOUND, "Folder does not exist"
        )
    except OSError as err:
        connection.send_error(msg["id"], "browse_failed", str(err))
    else:
        connection.send_result(msg["id"], {"items": items})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/user_data"})
@callback
def ws_user_data(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return what is remembered for the user."""
    users: UserData = hass.data[DATA_USERS]
    media_dirs = hass.config.media_dirs
    connection.send_result(
        msg["id"],
        {
            **users.get(connection.user.id),
            # A single media folder can be opened with two IDs
            "local_root": f"{LOCAL_PREFIX}/{next(iter(media_dirs))}"
            if len(media_dirs) == 1
            else LOCAL_PREFIX,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_last",
        # From the top level down, as other sources have opaque IDs
        vol.Required("trail"): vol.All(
            [{vol.Required("id"): MEDIA_ID, vol.Required("title"): MEDIA_ID}],
            vol.Length(max=100),
        ),
    }
)
@callback
def ws_set_last(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Remember the folder the user is in."""
    users: UserData = hass.data[DATA_USERS]
    users.set_last(connection.user.id, msg["trail"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_folder",
        vol.Required("media_id"): MEDIA_ID,
        vol.Required("settings"): {
            vol.Optional("sort"): vol.In(
                ("mtime", "taken", "name", "size", "type", "source")
            ),
            vol.Optional("descending"): bool,
            vol.Optional("view"): vol.In(("grid", "list")),
            vol.Optional("interval"): vol.All(int, vol.In((3, 5, 10, 30, 60))),
            vol.Optional("tile"): vol.All(int, vol.Range(min=120, max=400)),
            vol.Optional("kind"): vol.In(("all", "image", "video", "audio")),
            vol.Optional("only_starred"): bool,
            vol.Optional("recursive"): bool,
        },
    }
)
@callback
def ws_set_folder(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Remember how the user views a folder."""
    users: UserData = hass.data[DATA_USERS]
    users.set_folder(connection.user.id, msg["media_id"], msg["settings"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/pin",
        vol.Required("media_id"): vol.All(MEDIA_ID, vol.Length(min=1)),
        vol.Required("title"): MEDIA_ID,
        vol.Required("pinned"): bool,
    }
)
@callback
def ws_pin(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Pin a folder to the top level for the user, or unpin it."""
    users: UserData = hass.data[DATA_USERS]
    try:
        users.pin(connection.user.id, msg["media_id"], msg["title"], msg["pinned"])
    except TooManyFavourites:
        connection.send_error(msg["id"], "too_many", "Too many pinned folders")
    else:
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/star",
        vol.Required("media_id"): vol.All(MEDIA_ID, vol.Length(min=1)),
        vol.Required("starred"): bool,
    }
)
@callback
def ws_star(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Star a file for the user, or remove the star."""
    users: UserData = hass.data[DATA_USERS]
    try:
        users.star(connection.user.id, msg["media_id"], msg["starred"])
    except TooManyFavourites:
        connection.send_error(msg["id"], "too_many", "Too many starred files")
    else:
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_progress",
        vol.Required("media_id"): vol.All(MEDIA_ID, vol.Length(min=1)),
        vol.Required("position"): vol.All(vol.Coerce(float), vol.Range(min=0)),
        vol.Required("duration"): vol.All(
            vol.Coerce(float), vol.Range(min=0, min_included=False)
        ),
        # As listed, to notice when another video takes the name
        vol.Optional("mtime", default=None): vol.Any(None, vol.Coerce(float)),
    }
)
@callback
def ws_set_progress(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Remember how far the user has watched a video."""
    users: UserData = hass.data[DATA_USERS]
    user_id, media_id, mtime = connection.user.id, msg["media_id"], msg["mtime"]
    users.set_progress(user_id, media_id, msg["position"], msg["duration"], mtime)
    progress = users.progress(user_id, media_id, mtime)
    connection.send_result(msg["id"], {"progress": progress})


def _convert(hass: HomeAssistant, child: BrowseMedia) -> dict[str, Any]:
    thumbnail = child.thumbnail
    if thumbnail and thumbnail.startswith("/") and "authSig=" not in thumbnail:
        thumbnail = _sign(hass, thumbnail)
    kind = CLASS_TO_TYPE.get(str(child.media_class), "other")
    return {
        "id": child.media_content_id,
        "title": child.title,
        "type": "folder" if child.can_expand else kind,
        "mime": child.media_content_type,
        "thumbnail": thumbnail,
    }


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/resolve", vol.Required("media_id"): str}
)
@websocket_api.async_response
async def ws_resolve(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return a signed URL for a local file.

    Unlike core's resolve command this also handles names containing # or ?.
    """
    try:
        dir_id, location = parse_id(hass.config.media_dirs, msg["media_id"])
    except InvalidMediaId as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    if (kind := media_type(location)) is None:
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_SUPPORTED, "Not a media file"
        )
        return
    url = _sign(hass, quote(f"/media/{dir_id}/{location}"))
    connection.send_result(msg["id"], {"url": url, "mime_type": kind[1]})


@callback
def _send_delete_error(
    connection: websocket_api.ActiveConnection, msg_id: int, err: Exception
) -> None:
    """Report why something cannot be deleted or restored."""
    if isinstance(err, InvalidMediaId):
        code, text = websocket_api.ERR_INVALID_FORMAT, str(err)
    elif isinstance(err, ProtectedFolder):
        code, text = "protected_folder", "This folder is protected"
    elif isinstance(err, (FileNotFoundError, NotADirectoryError)):
        code, text = websocket_api.ERR_NOT_FOUND, "File or folder does not exist"
    elif isinstance(err, NoSpace):
        code, text = "no_space", "The drive is too full for the trash"
    elif isinstance(err, ParentTaken):
        code, text = "parent_taken", "There is a file where its folder was"
    elif isinstance(err, FileExistsError):
        code, text = "already_exists", "The name is taken"
    else:
        code, text = "delete_failed", getattr(err, "strerror", None) or str(err)
    connection.send_error(msg_id, code, text)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/folder_info", vol.Required("media_id"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_folder_info(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Tell what deleting a local folder would remove."""
    trash: Trash = hass.data[DATA_TRASH]
    try:
        contents = await trash.async_inspect(msg["media_id"])
    except (InvalidMediaId, ProtectedFolder, OSError) as err:
        _send_delete_error(connection, msg["id"], err)
        return
    connection.send_result(
        msg["id"],
        {
            "is_link": contents.is_link,
            "files": len(contents.media) + contents.other,
            "other": contents.other,
        },
    )


DELETE_SCHEMA = {
    vol.Required("media_id"): str,
    # Explicit, so that deleting a file can never take a folder along
    vol.Optional("folder", default=False): bool,
}


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/delete", **DELETE_SCHEMA}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Move a local media file, or a folder with its contents, to the trash."""
    trash: Trash = hass.data[DATA_TRASH]
    await _async_delete(hass, connection, msg, trash.async_delete)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/delete_forever", **DELETE_SCHEMA}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_delete_forever(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete without the trash, which the panel offers if the drive is full.

    A command of its own, so that ws_delete never does this by itself.
    """
    trash: Trash = hass.data[DATA_TRASH]
    await _async_delete(hass, connection, msg, trash.async_delete_forever)


async def _async_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    delete: Callable[[str, bool], Awaitable[str | None]],
) -> None:
    # Media folders may hold other files, which the panel never shows
    name = msg["media_id"].rpartition("/")[2]
    if not msg["folder"] and media_type(name) is None:
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_SUPPORTED, "Not a media file"
        )
        return
    try:
        try:
            trash_id = await delete(msg["media_id"], msg["folder"])
        finally:  # Deleting a folder may stop halfway
            hass.data[DATA_LATEST].clear()
    except (InvalidMediaId, NoSpace, ProtectedFolder, OSError) as err:
        _send_delete_error(connection, msg["id"], err)
    else:
        connection.send_result(msg["id"], {"trash_id": trash_id})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/trash/list"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_trash_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List what is in the trash."""
    trash: Trash = hass.data[DATA_TRASH]
    connection.send_result(msg["id"], {"items": await trash.async_list()})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/trash/restore",
        vol.Required("trash_id"): str,
        # If the name is taken: pick a free one instead of reporting that
        vol.Optional("new_name", default=False): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_trash_restore(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Put a deleted file or folder back where it was."""
    trash: Trash = hass.data[DATA_TRASH]
    try:
        name = await trash.async_restore(msg["trash_id"], msg["new_name"])
    except (ParentTaken, OSError) as err:
        _send_delete_error(connection, msg["id"], err)
    else:
        hass.data[DATA_LATEST].clear()
        connection.send_result(msg["id"], {"name": name})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/trash/delete", vol.Required("trash_id"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_trash_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete something in the trash for good."""
    trash: Trash = hass.data[DATA_TRASH]
    try:
        await trash.async_purge(msg["trash_id"])
    except (ProtectedFolder, OSError) as err:
        _send_delete_error(connection, msg["id"], err)
    else:
        connection.send_result(msg["id"])


class ThumbnailView(HomeAssistantView):
    """Serve thumbnails of local images and videos to logged-in users."""

    url = f"/api/{DOMAIN}/thumbnail"
    name = f"api:{DOMAIN}:thumbnail"

    def __init__(self, hass: HomeAssistant, cache: ThumbnailCache) -> None:
        """Initialize the view."""
        self._hass = hass
        self._cache = cache

    async def get(self, request: web.Request) -> web.Response:
        """Return the thumbnail for the media ID in the query."""
        media_dirs = self._hass.config.media_dirs
        try:
            dir_id, location = parse_id(media_dirs, request.query.get("id", ""))
        except InvalidMediaId as err:
            raise web.HTTPBadRequest from err
        kind = media_type(location)
        if kind is None or kind[0] == "audio" or kind[1] == "image/svg+xml":
            raise web.HTTPNotFound
        try:
            data = await self._cache.async_get(
                Path(media_dirs[dir_id], location), kind[0]
            )
        except OSError as err:
            raise web.HTTPNotFound from err
        if data is None:
            raise web.HTTPNotFound
        return web.Response(
            body=data,
            content_type="image/webp" if data[:4] == b"RIFF" else "image/jpeg",
            # The panel puts the modification time in the URL
            headers={"Cache-Control": "private, max-age=2592000, immutable"},
        )
