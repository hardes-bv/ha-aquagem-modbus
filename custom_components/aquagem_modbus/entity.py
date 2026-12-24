"""Base entity for the Aquagem Modbus integration.

Every entity of the integration sits on the one device per config entry, so
this base carries the shared
:class:`~homeassistant.helpers.device_registry.DeviceInfo`, built from the
status the coordinator read once at setup.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Final, override

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from modbus_connection import ModbusError

from .const import DOMAIN
from .coordinator import AquagemDataUpdateCoordinator
from .helpers import error_detail

MANUFACTURER: Final = "Aquagem"
"""Manufacturer name for the device registry."""

MODEL: Final = "Inverter Pool Pump"
"""Model name for the device registry."""

DEVICE_NAME: Final = "Aquagem Pump"
"""Device name for the device registry; the pump reports no model name."""


class AquagemEntity(CoordinatorEntity[AquagemDataUpdateCoordinator], Entity):
    """Base class for the Aquagem Modbus entities.

    The device information is static: the pump reports no model name or
    firmware version in its identity block, so the registry entry uses fixed
    manufacturer and model strings.
    """

    _attr_has_entity_name = True

    async def _async_write(self, write: Callable[[], Awaitable[None]]) -> None:
        """Run a write to the device, then refresh immediately.

        Every error the ``aquagem-modbus`` library raises derives from
        ``ModbusError``; those are surfaced to the UI as a translated
        ``HomeAssistantError``. The refresh is awaited directly (not
        debounced) because the library does not update its own cache on a
        write, so the new value is only visible after a real poll.
        """
        try:
            await write()
        except ModbusError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={"error": error_detail(err)},
            ) from err
        await self.coordinator.async_refresh()

    @property
    @override
    def device_info(self) -> DeviceInfo:
        """Return the device registry information for this pump."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.config_entry.unique_id or "")},
            name=DEVICE_NAME,
            manufacturer=MANUFACTURER,
            model=MODEL,
        )
