"""The Remootio integration."""
from __future__ import annotations

import asyncio
import logging

from aiohttp import ClientSession
from aioremootio import ConnectionOptions, RemootioClient

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import (
    CONF_API_AUTH_KEY,
    CONF_API_SECRET_KEY,
    CONF_SERIAL_NUMBER,
    DOMAIN,
    REMOOTIO_CLIENT,
    REMOOTIO_SESSION,
)
from .exceptions import (
    UnsupportedRemootioApiVersionError,
    UnsupportedRemootioDeviceError,
)
from .utils import close_client, create_client

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.COVER]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Remootio from a config entry."""

    _LOGGER.debug("Doing async_setup_entry. entry [%s]", entry.as_dict())

    connection_options: ConnectionOptions = ConnectionOptions(
        entry.data[CONF_HOST],
        entry.data[CONF_API_SECRET_KEY],
        entry.data[CONF_API_AUTH_KEY],
    )
    serial_number: str = entry.data[CONF_SERIAL_NUMBER]

    try:
        remootio_client, session = await create_client(
            hass, connection_options, _LOGGER, serial_number
        )
    except (
        UnsupportedRemootioDeviceError,
        UnsupportedRemootioApiVersionError,
        AssertionError,
    ):
        raise
    except Exception as err:
        if asyncio.current_task().cancelling():
            raise asyncio.CancelledError from err
        raise ConfigEntryNotReady(
            f"Remootio at {entry.data[CONF_HOST]} not reachable: {err!r}"
        ) from err

    hass_data = hass.data.setdefault(DOMAIN, {}).setdefault(entry.entry_id, {})
    hass_data[REMOOTIO_CLIENT] = remootio_client
    hass_data[REMOOTIO_SESSION] = session

    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        hass_data = hass.data[DOMAIN].pop(entry.entry_id)
        await close_client(
            hass_data.pop(REMOOTIO_CLIENT, None), hass_data.pop(REMOOTIO_SESSION)
        )
        raise

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""

    _LOGGER.debug(
        "Doing async_unload_entry. entry [%s] hass.data[%s][%s] [%s]",
        entry.as_dict(),
        DOMAIN,
        entry.entry_id,
        hass.data.get(DOMAIN, {}).get(entry.entry_id, {}),
    )

    platforms_unloaded = await hass.config_entries.async_unload_platforms(
        entry, PLATFORMS
    )

    if platforms_unloaded and DOMAIN in hass.data.keys():
        hass_data = hass.data[DOMAIN].pop(entry.entry_id, {})
        remootio_client: RemootioClient | None = hass_data.pop(REMOOTIO_CLIENT, None)
        session: ClientSession | None = hass_data.pop(REMOOTIO_SESSION, None)
        if session is not None:
            await close_client(remootio_client, session)

    return platforms_unloaded
