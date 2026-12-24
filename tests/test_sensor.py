"""Tests for the Aquagem Modbus sensor platform.

The sensors publish the pump's operating state, running capacity, power, and
the optional V1.5 diagnostics (energy, mode code, software version).
"""

from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceRegistry
from modbus_connection import ModbusError
from modbus_connection.mock import MockModbusConnection
from pytest_homeassistant_custom_component.common import MockConfigEntry
from syrupy.assertion import SnapshotAssertion

from custom_components.aquagem_modbus.const import DOMAIN, unique_id_for
from tests.conftest import DEFAULT_UNIT


async def test_operating_state_value(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """The operating state sensor reports the pump state."""
    state = hass.states.get("sensor.aquagem_pump_operating_state")
    assert state is not None
    assert state.state == "running"
    assert state.attributes["friendly_name"] == "Aquagem Pump Operating State"
    assert state.attributes["device_class"] == "enum"
    assert state.attributes["options"] == ["stopped", "running"]


async def test_operating_state_snapshot(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    snapshot: SnapshotAssertion,
) -> None:
    """The operating state sensor state matches the snapshot."""
    state = hass.states.get("sensor.aquagem_pump_operating_state")
    assert state is not None
    assert state == snapshot


@pytest.mark.parametrize(
    ("entity_id", "expected_state", "unit", "device_class"),
    [
        ("sensor.aquagem_pump_running_capacity", "60", "%", None),
        ("sensor.aquagem_pump_power", "450", "W", "power"),
        ("sensor.aquagem_pump_energy", "12.345", "kWh", "energy"),
        ("sensor.aquagem_pump_mode_code", "15", None, None),
        ("sensor.aquagem_pump_software_version", "105", None, None),
    ],
)
async def test_reading_value(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    entity_id: str,
    expected_state: str,
    unit: str | None,
    device_class: str | None,
) -> None:
    """Each reading sensor reports its register value with the documented unit."""
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == expected_state
    if unit is None:
        assert "unit_of_measurement" not in state.attributes
    else:
        assert state.attributes["unit_of_measurement"] == unit
    if device_class is None:
        assert "device_class" not in state.attributes
    else:
        assert state.attributes["device_class"] == device_class


@pytest.fixture
def no_diagnostics_block(mock_connection: MockModbusConnection) -> None:
    """Make the diagnostics block (holding registers 2007..2009) refuse to answer."""
    from modbus_connection import IllegalDataAddressError

    unit = mock_connection.for_unit(DEFAULT_UNIT)
    for register in (2007, 2008, 2009):
        unit.fail_read(register, IllegalDataAddressError(), register_type="holding")


async def test_diagnostics_sensors_unavailable_when_missing(
    hass: HomeAssistant,
    no_diagnostics_block: None,
    init_integration: MockConfigEntry,
) -> None:
    """Without the V1.5 diagnostics block the optional sensors are unavailable."""
    for entity_id in (
        "sensor.aquagem_pump_energy",
        "sensor.aquagem_pump_mode_code",
        "sensor.aquagem_pump_software_version",
    ):
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == "unavailable"


@pytest.fixture
def fail_readings_block(mock_connection: MockModbusConnection) -> None:
    """Make the readings block (holding registers 2003..2004) refuse to answer."""
    mock_connection.for_unit(DEFAULT_UNIT).fail_read(
        2003, ModbusError("refused"), register_type="holding"
    )


async def test_power_unavailable_when_read_fails(
    hass: HomeAssistant,
    fail_readings_block: None,
    init_integration: MockConfigEntry,
) -> None:
    """When the readings block fails, the power sensor is unavailable."""
    state = hass.states.get("sensor.aquagem_pump_power")
    assert state is not None
    assert state.state == "unavailable"


async def test_device_info(
    hass: HomeAssistant,
    device_registry: DeviceRegistry,
    init_integration: MockConfigEntry,
) -> None:
    """The device registry is populated with static manufacturer/model."""
    entry = init_integration
    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, unique_id_for(entry.data)),
        config_entry_id=entry.entry_id,
    )
    assert device is not None
    assert device.manufacturer == "Aquagem"
    assert device.model == "Inverter Pool Pump"
    assert device.name == "Aquagem Pump"
