"""Switch platform for the Aquagem Modbus integration.

Exposes the pump's power state as a switch. The switch reads the operating
state register for its on/off state; turning it on writes the last-known
capacity (or a default) to the command register, turning it off writes 0.
"""

from __future__ import annotations

from typing import Final, override

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from aquagem_modbus import OperatingState

from .coordinator import AquagemDataUpdateCoordinator
from .entity import AquagemEntity

DEFAULT_CAPACITY: Final = 50
"""Capacity to write when turning the pump on with no prior capacity known."""

PUMP_POWER: Final = SwitchEntityDescription(
    key="pump_power",
    translation_key="pump_power",
)


class PumpPowerSwitch(AquagemEntity, SwitchEntity):
    """The pump's power state, writable over Modbus.

    The command register (3001) is both the on/off control and the capacity
    setpoint: 0 turns the pump off, 30..100 sets the running capacity. This
    switch remembers the last non-zero capacity it saw and restores it when
    turned back on.
    """

    entity_description = PUMP_POWER

    def __init__(self, coordinator: AquagemDataUpdateCoordinator) -> None:
        """Initialize the pump power switch."""
        super().__init__(coordinator)
        # Seed from the current command value; the coordinator's first refresh
        # happened before this entity was created, so _handle_coordinator_update
        # has not run yet.
        command = self._command
        self._last_capacity: int = (
            command if command is not None and command > 0 else DEFAULT_CAPACITY
        )

    @override
    def _handle_coordinator_update(self) -> None:
        """Track the last non-zero capacity on every coordinator refresh."""
        command = self._command
        if command is not None and command > 0:
            self._last_capacity = command
        super()._handle_coordinator_update()

    @property
    @override
    def available(self) -> bool:
        """Unavailable until a usable value has been reported."""
        return super().available and self._operating_state is not None

    @property
    @override
    def unique_id(self) -> str:
        """One unique id per connection, derived from the config entry's."""
        return (
            f"{self.coordinator.config_entry.unique_id or ''}"
            f":{self.entity_description.key}"
        )

    @property
    def _operating_state(self) -> OperatingState | None:
        """The raw operating state, or ``None`` when not reported."""
        return self.coordinator.status.operating_state

    @property
    def _command(self) -> int | None:
        """The raw command register value, or ``None`` when not reported."""
        return self.coordinator.settings.command

    @property
    @override
    def is_on(self) -> bool | None:
        """Whether the pump is running."""
        state = self._operating_state
        if state is None:
            return None
        return state == OperatingState.RUNNING

    @override
    async def async_turn_on(self, **kwargs: object) -> None:
        """Turn the pump on at the last-known capacity."""
        await self._async_write(
            lambda: self.coordinator.settings.async_write_capacity(self._last_capacity)
        )

    @override
    async def async_turn_off(self, **kwargs: object) -> None:
        """Turn the pump off."""
        await self._async_write(lambda: self.coordinator.settings.async_turn_off())


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Aquagem Modbus switch entities from a config entry."""
    del hass
    coordinator: AquagemDataUpdateCoordinator = entry.runtime_data
    async_add_entities([PumpPowerSwitch(coordinator)])
