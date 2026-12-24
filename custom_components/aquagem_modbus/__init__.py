"""Integrate Aquagem inverter pool pumps over Modbus into Home Assistant."""

from __future__ import annotations

import logging

from homeassistant.components.modbus import async_get_unit
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from aquagem_modbus import Aquagem

from .const import CONF_UNIT, PLATFORMS
from .coordinator import AquagemDataUpdateCoordinator
from .helpers import create_modbus_params

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Aquagem (Modbus) from a config entry.

    A failed first refresh raises ``ConfigEntryNotReady`` (handled by
    ``async_config_entry_first_refresh``), so Home Assistant retries the setup
    with backoff instead of surfacing an error to the user.
    """
    data = entry.data
    unit = async_get_unit(hass, entry, create_modbus_params(data), data[CONF_UNIT])
    coordinator = AquagemDataUpdateCoordinator(hass, entry, Aquagem(unit))
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload an Aquagem (Modbus) config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
