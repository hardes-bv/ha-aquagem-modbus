"""Tests for the Aquagem Modbus number platform.

The capacity number entity reads the command register and writes capacity
values (30..100 in steps of 5) back over Modbus.
"""

from __future__ import annotations

import pytest
from homeassistant.components.number import (
    ATTR_VALUE,
    SERVICE_SET_VALUE,
)
from homeassistant.components.number import (
    DOMAIN as NUMBER_DOMAIN,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from modbus_connection import ModbusError
from modbus_connection.mock import MockModbusConnection
from pytest_homeassistant_custom_component.common import MockConfigEntry
from syrupy.assertion import SnapshotAssertion

from tests.conftest import DEFAULT_UNIT

ENTITY_ID = "number.aquagem_pump_capacity"
"""State id of the capacity number entity on the mock pump."""


async def test_capacity_value(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """The number reports the capacity setpoint from the command register."""
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == "60.0"
    assert state.attributes["friendly_name"] == "Aquagem Pump Capacity"
    assert state.attributes["min"] == 30
    assert state.attributes["max"] == 100
    assert state.attributes["step"] == 5
    assert state.attributes["mode"] == "slider"
    assert state.attributes["unit_of_measurement"] == "%"


async def test_capacity_snapshot(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    snapshot: SnapshotAssertion,
) -> None:
    """The number state matches the snapshot."""
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state == snapshot


async def test_capacity_set_value(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_connection: MockModbusConnection,
) -> None:
    """Setting the value writes it to the command register."""
    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {"entity_id": ENTITY_ID, ATTR_VALUE: 80},
        blocking=True,
    )
    await hass.async_block_till_done()

    registers = await mock_connection.for_unit(DEFAULT_UNIT).read_holding_registers(
        3001, 1
    )
    assert registers == [80]
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == "80.0"


@pytest.mark.parametrize(
    "register_image",
    [
        {
            "holding": {
                2001: 0,
                2002: 0,  # STOPPED
                2003: 0,
                2004: 0,
                2007: 12345,
                2008: 15,
                2009: 105,
                3001: 0,  # command = 0 (off)
            },
        }
    ],
    indirect=True,
)
async def test_capacity_unavailable_when_off(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """When the command register is 0 (pump off), the capacity number is unavailable."""
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == "unavailable"


async def test_capacity_set_value_write_fails(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_connection: MockModbusConnection,
) -> None:
    """A refused write surfaces as a HomeAssistantError and changes nothing."""
    mock_connection.for_unit(DEFAULT_UNIT).fail_write(3001, ModbusError("refused"))

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            NUMBER_DOMAIN,
            SERVICE_SET_VALUE,
            {"entity_id": ENTITY_ID, ATTR_VALUE: 80},
            blocking=True,
        )

    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == "60.0"
