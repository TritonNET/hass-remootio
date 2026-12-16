"""Utility methods for the Remootio integration."""
from __future__ import annotations

import asyncio
import logging
from logging import Logger

from aioremootio import ConnectionOptions, LoggerConfiguration, RemootioClient
from aioremootio.enums import State
from aiohttp import ClientSession, ClientTimeout

from homeassistant import core

from .const import (
    EXPECTED_MINIMUM_API_VERSION,
    REMOOTIO_DELAY,
    REMOOTIO_SOCKET_TIMEOUT,
    REMOOTIO_TERMINATE_TIMEOUT,
    REMOOTIO_TIMEOUT,
)
from .exceptions import (
    RemootioNotConnectedError,
    UnsupportedRemootioApiVersionError,
    UnsupportedRemootioDeviceError,
)

_LOGGER = logging.getLogger(__name__)


def _create_session() -> ClientSession:
    # No total timeout: aiohttp's timer would outlive a closed session. Setup is bounded by REMOOTIO_TIMEOUT.
    return ClientSession(
        timeout=ClientTimeout(
            total=None,
            sock_connect=REMOOTIO_SOCKET_TIMEOUT,
            sock_read=REMOOTIO_SOCKET_TIMEOUT,
        )
    )


async def _wait_for_connected(remootio_client: RemootioClient) -> bool:
    while not (remootio_client.connected and remootio_client.said_hello):
        await asyncio.sleep(REMOOTIO_DELAY)

    return remootio_client.connected


async def _check_api_version(remootio_client: RemootioClient) -> None:
    """Check whether the by the given client represented Remootio device uses a supported API version."""
    api_version: int | None = remootio_client.api_version
    if api_version is None:
        raise RemootioNotConnectedError
    if api_version < EXPECTED_MINIMUM_API_VERSION:
        raise UnsupportedRemootioApiVersionError


async def _check_sensor_installed(
    remootio_client: RemootioClient, raise_error: bool = True
) -> None:
    """Check whether the by the given client represented Remootio device has a sensor installed."""
    if remootio_client.state == State.NO_SENSOR_INSTALLED:
        if raise_error:
            raise UnsupportedRemootioDeviceError

        _LOGGER.error(
            "Your Remootio device isn't supported, possibly because it hasn't a sensor installed. Host [%s]",
            remootio_client.host,
        )


async def close_client(
    remootio_client: RemootioClient | None, session: ClientSession
) -> None:
    """Terminate the given client and close its session, which closes the websocket even if terminating fails."""
    try:
        if remootio_client is not None:
            async with asyncio.timeout(REMOOTIO_TERMINATE_TIMEOUT):
                await remootio_client.terminate()
    except Exception:
        _LOGGER.debug("Failed to terminate Remootio client", exc_info=True)
    finally:
        await session.close()


async def get_serial_number(
    hass: core.HomeAssistant, connection_options: ConnectionOptions, logger: Logger
) -> str:
    """Connect to a Remootio device based on the given connection options and retrieve its serial number."""
    result: str = ""
    session = _create_session()
    remootio_client: RemootioClient | None = None

    try:
        async with asyncio.timeout(REMOOTIO_TIMEOUT):
            remootio_client = RemootioClient(
                connection_options,
                session,
                LoggerConfiguration(logger=logger),
            )
            await remootio_client

            if await _wait_for_connected(remootio_client):
                await _check_sensor_installed(remootio_client)
                await _check_api_version(remootio_client)

                result = remootio_client.serial_number
    finally:
        await close_client(remootio_client, session)

    return result


async def create_client(
    hass: core.HomeAssistant,
    connection_options: ConnectionOptions,
    logger: Logger,
    expected_serial_number: str | None = None,
) -> tuple[RemootioClient, ClientSession]:
    """Create an Remootio client based on the given data, together with the session it uses."""
    session = _create_session()
    remootio_client: RemootioClient | None = None

    try:
        async with asyncio.timeout(REMOOTIO_TIMEOUT):
            remootio_client = RemootioClient(
                connection_options,
                session,
                LoggerConfiguration(logger=logger),
            )
            await remootio_client

            if await _wait_for_connected(remootio_client):
                await _check_sensor_installed(remootio_client, False)
                await _check_api_version(remootio_client)

                if expected_serial_number is not None:
                    serial_number: str = remootio_client.serial_number
                    assert (
                        expected_serial_number == serial_number
                    ), f"Serial number of the Remootio device isn't the expected. Actual [{serial_number}] Expected [{expected_serial_number}]"
    except BaseException:
        await close_client(remootio_client, session)
        raise

    return remootio_client, session
