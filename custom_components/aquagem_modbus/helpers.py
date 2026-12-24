"""Helpers shared by the setup and the config flow of the Aquagem Modbus integration."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from modbus_connection import ModbusSerialParams, ModbusTcpParams

from .const import CONF_CONNECTION, CONF_DEVICE, CONF_HOST, CONF_PORT, CONF_TCP

if TYPE_CHECKING:
    from homeassistant.components.modbus.connection import ModbusParams


def error_detail(err: BaseException) -> str:
    """The detail message for an error raised by the ``aquagem-modbus`` library.

    The library's top-level message duplicates the translated text shown in
    the UI, so the cause (the raw transport or validation error) carries the
    detail worth displaying.
    """
    return str(err.__cause__ or err)


def create_modbus_params(data: Mapping[str, Any]) -> ModbusParams:
    """Build the Modbus connection parameters from the stored config entry data.

    The serial line settings of the pump are fixed, so only the device is
    configured for a serial connection.
    """
    if data[CONF_CONNECTION] == CONF_TCP:
        return ModbusTcpParams(host=data[CONF_HOST], port=data[CONF_PORT])
    return ModbusSerialParams(device=data[CONF_DEVICE])
