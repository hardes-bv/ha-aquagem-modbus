"""Binary sensor platform for the Aquagem Modbus integration.

Exposes the pump's running state and fault flags as binary sensors: one
``running`` sensor for the pump-on state, one overall ``fault_active``
sensor plus one sensor per individual fault bit in the fault word.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, override

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from aquagem_modbus import FaultFlag

from .coordinator import AquagemDataUpdateCoordinator
from .entity import AquagemEntity


@dataclass(kw_only=True, frozen=True)
class FaultEntityDescription(BinarySensorEntityDescription):
    """A binary sensor description for a fault flag, plus how to read it."""

    value_fn: Callable[[AquagemDataUpdateCoordinator], bool | None]


def _running(coordinator: AquagemDataUpdateCoordinator) -> bool | None:
    """Whether the pump is running."""
    return coordinator.status.running


def _fault_active(coordinator: AquagemDataUpdateCoordinator) -> bool | None:
    """Whether any fault flag is set."""
    return coordinator.status.fault_active


def _make_fault_fn(
    flag: FaultFlag,
) -> Callable[[AquagemDataUpdateCoordinator], bool | None]:
    """Build a value function for one fault flag."""

    def _value(coordinator: AquagemDataUpdateCoordinator) -> bool | None:
        faults = coordinator.status.faults
        if faults is None:
            return None
        return bool(faults & flag)

    return _value


RUNNING: Final = FaultEntityDescription(
    key="running",
    translation_key="running",
    device_class=BinarySensorDeviceClass.RUNNING,
    value_fn=_running,
)

FAULT_ACTIVE: Final = FaultEntityDescription(
    key="fault_active",
    translation_key="fault_active",
    device_class=BinarySensorDeviceClass.PROBLEM,
    value_fn=_fault_active,
)

# One binary sensor per fault bit in the fault word (register 2001).
FAULT_DESCRIPTIONS: Final = tuple(
    FaultEntityDescription(
        key=f"fault_{flag.name.lower()}",
        translation_key=f"fault_{flag.name.lower()}",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=_make_fault_fn(flag),
    )
    for flag in FaultFlag
)

BINARY_SENSOR_DESCRIPTIONS: Final = (RUNNING, FAULT_ACTIVE, *FAULT_DESCRIPTIONS)


class AquagemBinarySensor(AquagemEntity, BinarySensorEntity):
    """A fault flag of the pump, exposed as a binary sensor."""

    entity_description: FaultEntityDescription

    def __init__(
        self,
        coordinator: AquagemDataUpdateCoordinator,
        description: FaultEntityDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator)
        self.entity_description = description

    @property
    @override
    def available(self) -> bool:
        """Unavailable until a usable value has been reported."""
        return super().available and self.is_on is not None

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
    def is_on(self) -> bool | None:
        """Whether the fault flag is set, or ``None`` when not reported."""
        return self.entity_description.value_fn(self.coordinator)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Aquagem Modbus binary sensors from a config entry."""
    del hass
    coordinator: AquagemDataUpdateCoordinator = entry.runtime_data
    async_add_entities(
        [
            AquagemBinarySensor(coordinator, description)
            for description in BINARY_SENSOR_DESCRIPTIONS
        ]
    )
