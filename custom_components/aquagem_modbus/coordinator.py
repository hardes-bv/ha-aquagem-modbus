"""Coordinator that polls the Aquagem pump's live readings.

The integration is a thin wrapper around the ``aquagem-modbus`` library, so this
class only bridges the library's polls onto Home Assistant's
``DataUpdateCoordinator``: the status block is read once for identity, the
readings, diagnostics (when present) and settings are re-polled every
update interval.
"""

from __future__ import annotations

import logging
from typing import override

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from modbus_connection import ModbusError

from aquagem_modbus import Aquagem
from aquagem_modbus.diagnostics import Diagnostics
from aquagem_modbus.readings import Readings
from aquagem_modbus.settings import Settings
from aquagem_modbus.status import Status

from .const import DOMAIN, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)


class AquagemDataUpdateCoordinator(DataUpdateCoordinator[Status]):
    """Poll the pump's readings and settings via the ``Aquagem`` device.

    The status block is read once at setup and never changes; the readings,
    diagnostics and settings are re-polled on every refresh. The coordinator
    data stays the static ``Status``, the live ``Readings``, ``Diagnostics``
    and ``Settings`` are exposed via :attr:`readings`, :attr:`diagnostics`
    and :attr:`settings`.
    """

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        pump: Aquagem,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self._pump = pump

    @property
    def status(self) -> Status:
        """The status block read once at setup."""
        return self._pump.status

    @property
    def readings(self) -> Readings:
        """The latest readings polled from the pump."""
        return self._pump.readings

    @property
    def diagnostics(self) -> Diagnostics | None:
        """The latest diagnostics polled from the pump, or ``None`` when absent."""
        return self._pump.diagnostics

    @property
    def settings(self) -> Settings:
        """The latest settings polled from the pump."""
        return self._pump.settings

    @override
    async def _async_update_data(self) -> Status:
        """Poll readings, diagnostics and settings; wrap transport failures.

        Partial block failures land in the library's ``UpdateReport`` and do
        not fail the refresh; the affected values simply stay ``None``.
        """
        try:
            await self._pump.async_update()
        except ModbusError as err:
            raise UpdateFailed(f"Unable to read from the pump: {err}") from err
        return self._pump.status
