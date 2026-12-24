"""Tests for the Aquagem Modbus switch platform.

The pump power switch reads the running state for its on/off state;
turning it on writes the last-known capacity to the command register, turning
it off writes 0.
"""

from __future__ import annotations

import pytest
from homeassistant.components.switch import (
    DOMAIN as SWITCH_DOMAIN,
)
from homeassistant.components.switch import (
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
)
from homeassistant.core import HomeAssistant
from modbus_connection.mock import MockModbusConnection
from pytest_homeassistant_custom_component.common import MockConfigEntry

from tests.conftest import DEFAULT_UNIT

ENTITY_ID = "switch.aquagem_pump_pump_power"
"""State id of the pump power switch on the mock pump."""


async def test_switch_value(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """The switch reports on when the pump is running."""
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == "on"
    assert state.attributes["friendly_name"] == "Aquagem Pump Pump Power"


@pytest.mark.parametrize(
    "register_image",
    [
        {
            "holding": {
                2001: 0,
                2002: 0,  # bit 0 cleared: not running
                2003: 0,
                2004: 0,
                2007: 12345,
                2008: 15,
                2009: 105,
                3001: 0,
            },
        }
    ],
    indirect=True,
)
async def test_switch_value_stopped(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """The switch reports off when the pump is stopped."""
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == "off"


async def test_switch_turn_off(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_connection: MockModbusConnection,
) -> None:
    """Turning the switch off writes 0 to the command register."""
    await hass.services.async_call(
        SWITCH_DOMAIN, SERVICE_TURN_OFF, {"entity_id": ENTITY_ID}, blocking=True
    )
    await hass.async_block_till_done()

    registers = await mock_connection.for_unit(DEFAULT_UNIT).read_holding_registers(
        3001, 1
    )
    assert registers == [0]


async def test_switch_turn_on_restores_capacity(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_connection: MockModbusConnection,
) -> None:
    """Turning the switch on restores the last-known capacity."""
    # First turn off
    await hass.services.async_call(
        SWITCH_DOMAIN, SERVICE_TURN_OFF, {"entity_id": ENTITY_ID}, blocking=True
    )
    await hass.async_block_till_done()

    registers = await mock_connection.for_unit(DEFAULT_UNIT).read_holding_registers(
        3001, 1
    )
    assert registers == [0]

    # Now turn back on; it should restore the last capacity (60)
    await hass.services.async_call(
        SWITCH_DOMAIN, SERVICE_TURN_ON, {"entity_id": ENTITY_ID}, blocking=True
    )
    await hass.async_block_till_done()

    registers = await mock_connection.for_unit(DEFAULT_UNIT).read_holding_registers(
        3001, 1
    )
    assert registers == [60]
