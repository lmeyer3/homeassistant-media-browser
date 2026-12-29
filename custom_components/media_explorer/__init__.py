"""Media Explorer: a media browser panel with thumbnails, previews and sorting."""

from datetime import timedelta
from pathlib import Path

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .api import (
    ThumbnailView,
    ws_browse,
    ws_delete,
    ws_delete_forever,
    ws_folder_info,
    ws_latest,
    ws_pin,
    ws_resolve,
    ws_set_folder,
    ws_set_last,
    ws_set_progress,
    ws_star,
    ws_trash_delete,
    ws_trash_list,
    ws_trash_restore,
    ws_user_data,
)
from .const import (
    DATA_CACHE,
    DATA_DATES,
    DATA_LATEST,
    DATA_TRASH,
    DATA_USERS,
    DOMAIN,
    PANEL_URL,
    STATIC_URL,
)
from .dates import PhotoDates
from .latest import LatestFiles
from .thumbnails import ThumbnailCache
from .trash import Trash
from .user_data import UserData

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register everything that can only be registered once per HA run."""
    cache = hass.data[DATA_CACHE] = ThumbnailCache(hass)
    trash = hass.data[DATA_TRASH] = Trash(hass, cache)
    await trash.async_load()
    dates = hass.data[DATA_DATES] = PhotoDates(hass)
    await dates.async_load()
    hass.data[DATA_LATEST] = LatestFiles(hass)
    users = hass.data[DATA_USERS] = UserData(hass)
    await users.async_load()
    hass.http.register_view(ThumbnailView(hass, cache))
    websocket_api.async_register_command(hass, ws_browse)
    websocket_api.async_register_command(hass, ws_delete)
    websocket_api.async_register_command(hass, ws_delete_forever)
    websocket_api.async_register_command(hass, ws_folder_info)
    websocket_api.async_register_command(hass, ws_latest)
    websocket_api.async_register_command(hass, ws_pin)
    websocket_api.async_register_command(hass, ws_resolve)
    websocket_api.async_register_command(hass, ws_set_folder)
    websocket_api.async_register_command(hass, ws_set_last)
    websocket_api.async_register_command(hass, ws_set_progress)
    websocket_api.async_register_command(hass, ws_star)
    websocket_api.async_register_command(hass, ws_trash_delete)
    websocket_api.async_register_command(hass, ws_trash_list)
    websocket_api.async_register_command(hass, ws_trash_restore)
    websocket_api.async_register_command(hass, ws_user_data)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False)]
    )
    hass.async_create_background_task(cache.async_prune(), f"{DOMAIN} prune thumbnails")
    hass.async_create_background_task(trash.async_expire(), f"{DOMAIN} expire trash")
    async_track_time_interval(
        hass,
        trash.async_expire,
        timedelta(days=1),
        name=f"{DOMAIN} expire trash",
        cancel_on_shutdown=True,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Add the sidebar panel and the dashboard card."""
    integration = await async_get_integration(hass, DOMAIN)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="media-explorer-panel",
        sidebar_title="Media Explorer",
        sidebar_icon="mdi:image-multiple",
        module_url=f"{STATIC_URL}/panel.js?v={integration.version}",
    )
    # Loads the card on every page, so nobody has to add it as a resource
    card_url = f"{STATIC_URL}/card.js?v={integration.version}"
    frontend.add_extra_js_url(hass, card_url)
    entry.async_on_unload(lambda: frontend.remove_extra_js_url(hass, card_url))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove the sidebar panel."""
    frontend.async_remove_panel(hass, PANEL_URL)
    return True
