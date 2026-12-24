"""Tests for the Aquagem Modbus binary sensor platform.

The binary sensors expose the pump's fault flags: one overall ``fault_active``
sensor plus one sensor per individual fault bit in the fault word.
"""

from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry


async def test_fault_active_value(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """The fault active sensor reports off when no faults are set."""
    state = hass.states.get("binary_sensor.aquagem_pump_fault_active")
    assert state is not None
    assert state.state == "off"
    assert state.attributes["friendly_name"] == "Aquagem Pump Fault Active"
    assert state.attributes["device_class"] == "problem"


@pytest.mark.parametrize(
    "register_image",
    [
        {
            "holding": {
                2001: (1 << 8) | (1 << 15),  # NO_WATER | PFC_PROTECTION
                2002: 1,
                2003: 60,
                2004: 450,
                2007: 12345,
                2008: 15,
                2009: 105,
                3001: 60,
            },
        }
    ],
    indirect=True,
)
async def test_fault_active_on_when_faults_set(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """The fault active sensor reports on when any fault bit is set."""
    state = hass.states.get("binary_sensor.aquagem_pump_fault_active")
    assert state is not None
    assert state.state == "on"


@pytest.mark.parametrize(
    "register_image",
    [
        {
            "holding": {
                2001: (1 << 8) | (1 << 15),  # NO_WATER | PFC_PROTECTION
                2002: 1,
                2003: 60,
                2004: 450,
                2007: 12345,
                2008: 15,
                2009: 105,
                3001: 60,
            },
        }
    ],
    indirect=True,
)
async def test_individual_fault_sensors(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """Individual fault sensors reflect their bit in the fault word."""
    # NO_WATER is bit 8, PFC_PROTECTION is bit 15
    state_no_water = hass.states.get("binary_sensor.aquagem_pump_fault_no_water")
    assert state_no_water is not None
    assert state_no_water.state == "on"

    state_pfc = hass.states.get("binary_sensor.aquagem_pump_fault_pfc_protection")
    assert state_pfc is not None
    assert state_pfc.state == "on"

    # A fault that is NOT set
    state_phase_loss = hass.states.get("binary_sensor.aquagem_pump_fault_phase_loss")
    assert state_phase_loss is not None
    assert state_phase_loss.state == "off"


async def test_all_fault_sensors_present(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """All 16 fault flag sensors plus fault_active are created."""
    fault_sensors = [
        "fault_dc_voltage_abnormal",
        "fault_ac_current_sampling_error",
        "fault_phase_loss",
        "fault_main_drive_error",
        "fault_heatsink_sensor_error",
        "fault_heatsink_overheat",
        "fault_output_current_limit",
        "fault_input_voltage_abnormal",
        "fault_no_water",
        "fault_display_comm_error",
        "fault_display_eeprom_error",
        "fault_rtc_error",
        "fault_main_eeprom_error",
        "fault_motor_current_detection_error",
        "fault_motor_power_overload",
        "fault_pfc_protection",
    ]
    for key in fault_sensors:
        entity_id = f"binary_sensor.aquagem_pump_{key}"
        state = hass.states.get(entity_id)
        assert state is not None, f"Missing entity: {entity_id}"
        assert state.state == "off"
