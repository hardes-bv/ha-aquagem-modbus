"""Sensor platform for the Aquagem Modbus integration.

Publishes the live readings from the pump's holding registers: operating
state, running capacity, power, and the optional V1.5 diagnostics (energy,
mode code, software version).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    UnitOfEnergy,
    UnitOfPower,
    UnitOfRatio,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import AquagemDataUpdateCoordinator
from .entity import AquagemEntity


@dataclass(kw_only=True, frozen=True)
class ReadingEntityDescription(SensorEntityDescription):
    """A sensor description for a live reading, plus how to read it."""

    value_fn: Callable[[AquagemDataUpdateCoordinator], float | int | str | None]


def _operating_state(coordinator: AquagemDataUpdateCoordinator) -> str | None:
    """The operating state as a lowercase enum option, or ``None``."""
    state = coordinator.status.operating_state
    return state.name.lower() if state is not None else None


def _energy(coordinator: AquagemDataUpdateCoordinator) -> float | None:
    """The energy consumption from the optional diagnostics block."""
    diagnostics = coordinator.diagnostics
    return diagnostics.energy if diagnostics is not None else None


def _mode_code(coordinator: AquagemDataUpdateCoordinator) -> int | None:
    """The mode code from the optional diagnostics block."""
    diagnostics = coordinator.diagnostics
    return diagnostics.mode_code if diagnostics is not None else None


def _software_version(coordinator: AquagemDataUpdateCoordinator) -> int | None:
    """The software version from the optional diagnostics block."""
    diagnostics = coordinator.diagnostics
    return diagnostics.software_version if diagnostics is not None else None


OPERATING_STATE: Final = ReadingEntityDescription(
    key="operating_state",
    translation_key="operating_state",
    device_class=SensorDeviceClass.ENUM,
    options=["stopped", "running"],
    value_fn=_operating_state,
)

RUNNING_CAPACITY: Final = ReadingEntityDescription(
    key="running_capacity",
    translation_key="running_capacity",
    native_unit_of_measurement=UnitOfRatio.PERCENTAGE,
    state_class=SensorStateClass.MEASUREMENT,
    value_fn=lambda coordinator: coordinator.readings.running_capacity,
)

POWER: Final = ReadingEntityDescription(
    key="power",
    translation_key="power",
    device_class=SensorDeviceClass.POWER,
    native_unit_of_measurement=UnitOfPower.WATT,
    state_class=SensorStateClass.MEASUREMENT,
    value_fn=lambda coordinator: coordinator.readings.power,
)

ENERGY: Final = ReadingEntityDescription(
    key="energy",
    translation_key="energy",
    device_class=SensorDeviceClass.ENERGY,
    native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    state_class=SensorStateClass.TOTAL_INCREASING,
    value_fn=_energy,
)

MODE_CODE: Final = ReadingEntityDescription(
    key="mode_code",
    translation_key="mode_code",
    state_class=SensorStateClass.MEASUREMENT,
    value_fn=_mode_code,
)

SOFTWARE_VERSION: Final = ReadingEntityDescription(
    key="software_version",
    translation_key="software_version",
    icon="mdi:chip",
    value_fn=_software_version,
)

READING_DESCRIPTIONS: Final = (
    OPERATING_STATE,
    RUNNING_CAPACITY,
    POWER,
    ENERGY,
    MODE_CODE,
    SOFTWARE_VERSION,
)


class AquagemSensor(AquagemEntity, SensorEntity):
    """Base for the Aquagem sensors, driven by a shared entity description."""

    entity_description: ReadingEntityDescription

    def __init__(
        self,
        coordinator: AquagemDataUpdateCoordinator,
        description: ReadingEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description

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
    def native_value(self) -> float | int | str | None:
        """The reading, or ``None`` when the pump reported none."""
        return self.entity_description.value_fn(self.coordinator)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Aquagem Modbus sensors from a config entry."""
    del hass
    coordinator: AquagemDataUpdateCoordinator = entry.runtime_data
    async_add_entities(
        [
            AquagemSensor(coordinator, description)
            for description in READING_DESCRIPTIONS
        ]
    )
