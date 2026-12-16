"""Exceptions for the Remootio integration."""
from homeassistant.exceptions import HomeAssistantError


class UnsupportedRemootioDeviceError(HomeAssistantError):
    """Error to indicate unsupported Remootio device."""


class UnsupportedRemootioApiVersionError(UnsupportedRemootioDeviceError):
    """Error to indicate unsupported Remootio API version."""


class RemootioNotConnectedError(HomeAssistantError):
    """Error to indicate the Remootio device didn't complete the connection."""
