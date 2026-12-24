"""Number platform for the Aquagem Modbus integration.

Exposes the pump's capacity setpoint as a slider/box number entity, reading
the command register and writing it back over Modbus. Valid values are
30..100 in steps of 5 percent; 0 (off) is handled by the power switch.
"""

from __future__ import annotations

from typing import Final, override

from homeassistant.components.number import (
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfRatio
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from aquagem_modbus.const import CAPACITY_STEP, MAX_CAPACITY, MIN_CAPACITY

from .coordinator import AquagemDataUpdateCoordinator
from .entity import AquagemEntity

CAPACITY: Final = NumberEntityDescription(
    key="capacity",
    translation_key="capacity",
    native_unit_of_measurement=UnitOfRatio.PERCENTAGE,
    native_min_value=MIN_CAPACITY,
    native_max_value=MAX_CAPACITY,
    native_step=CAPACITY_STEP,
    mode=NumberMode.SLIDER,
)


class CapacityNumber(AquagemEntity, NumberEntity):
    """The pump's capacity setpoint, writable over Modbus."""

    entity_description = CAPACITY

    def __init__(self, coordinator: AquagemDataUpdateCoordinator) -> None:
        """Initialize the capacity number."""
        super().__init__(coordinator)

    @property
    @override
    def available(self) -> bool:
        """Unavailable until a usable value has been reported."""
        return super().available and self.native_value is not None

    @property
    @override
    def unique_id(self) -> str:
        """One unique id per connection, derived from the config entry's."""
        return (
            f"{self.coordinator.config_entry.unique_id or ''}"
            f":{self.entity_description.key}"
        )

    @property
    @override
    def native_value(self) -> float | None:
        """The capacity setpoint, or ``None`` when the pump reported none.

        Returns ``None`` when the command register reads 0 (pump off); the
        capacity setpoint only has meaning while the pump is running.
        """
        command = self.coordinator.settings.command
        if command is None or command == 0:
            return None
        return float(command)

    @override
    async def async_set_native_value(self, value: float) -> None:
        """Write the capacity setpoint to the pump."""
        await self._async_write(
            lambda: self.coordinator.settings.async_write_capacity(int(value))
        )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Aquagem Modbus number entities from a config entry."""
    del hass
    coordinator: AquagemDataUpdateCoordinator = entry.runtime_data
    async_add_entities([CapacityNumber(coordinator)])
