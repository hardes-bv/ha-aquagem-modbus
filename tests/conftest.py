"""Shared fixtures for the aquagem_modbus integration tests.

Built on `pytest-homeassistant-custom-component`: the `hass` fixture boots a
real Home Assistant instance, and custom integrations are discovered via
`import custom_components` (the repository root is on `sys.path` because
`tests/` is a package).

The `mock_get_unit` / `mock_temporary_unit` fixtures patch the integration's
own imports of `homeassistant.components.modbus.async_get_unit` /
`async_get_temporary_unit`, so those names must be imported at module level in
the integration once it is implemented.

NOTE: `ModbusParams` is imported only for typing. Importing
`homeassistant.components.modbus` at runtime is deferred to the integration
itself (its setup pulls in the modbus backend), so the conftest must not do it.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, Generator, Mapping
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any, cast
from unittest import mock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from modbus_connection.mock import MockModbusConnection, MockModbusUnit
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.syrupy import (
    HomeAssistantSnapshotExtension,
)
from syrupy.assertion import SnapshotAssertion

if TYPE_CHECKING:
    from homeassistant.components.modbus.connection import ModbusParams

DOMAIN = "aquagem_modbus"
"""Integration domain; keep in sync with ``manifest.json`` until const.py exists."""

DEFAULT_UNIT = 0xAA
"""Modbus unit ID, the config flow default (170)."""

TCP_HOST = "192.168.1.50"
"""Default host for mock TCP entries."""

TCP_PORT = 502
"""Default port for mock TCP entries."""

# Config entry data keys, in the shape the config flow stores them.
CONF_CONNECTION = "connection"  # "tcp" | "serial"
CONF_HOST = "host"
CONF_PORT = "port"
CONF_UNIT = "unit"
CONF_DEVICE = "device"

type RegisterImage = Mapping[str, Mapping[int, int | bool]]


def tcp_entry_data(
    host: str = TCP_HOST,
    port: int = TCP_PORT,
    unit: int = DEFAULT_UNIT,
) -> dict[str, Any]:
    """Config entry data for a TCP connection, as stored by the config flow."""
    return {
        CONF_CONNECTION: "tcp",
        CONF_HOST: host,
        CONF_PORT: port,
        CONF_UNIT: unit,
    }


def serial_entry_data(
    device: str = "/dev/ttyUSB0",
    unit: int = DEFAULT_UNIT,
) -> dict[str, Any]:
    """Config entry data for a serial connection, as stored by the config flow."""
    return {
        CONF_CONNECTION: "serial",
        CONF_DEVICE: device,
        CONF_UNIT: unit,
    }


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Make custom integrations in ``custom_components/`` loadable in every test."""


@pytest.fixture
def snapshot(snapshot: SnapshotAssertion) -> SnapshotAssertion:
    """Snapshot assertion configured with the Home Assistant extension."""
    return snapshot.use_extension(HomeAssistantSnapshotExtension)


@pytest.fixture
def register_image(request: pytest.FixtureRequest) -> RegisterImage:
    """Register map for the mocked device: a healthy Aquagem pump, running at 60%.

    Override per test with::

        @pytest.mark.parametrize("register_image", [{...}], indirect=True)
    """
    if (param := getattr(request, "param", None)) is not None:
        return param
    return {
        "holding": {
            # Status, holding space 2001..2002
            2001: 0,  # fault word: no faults
            2002: 1,  # state word: bit 0 set = running
            # Readings, holding space 2003..2004
            2003: 60,  # running capacity in %
            2004: 450,  # power in W
            # Diagnostics (V1.5), holding space 2007..2009
            2007: 12345,  # energy, /1000 -> 12.345 kWh
            2008: 15,  # mode code
            2009: 105,  # software version
            # Settings, holding space 3001
            3001: 60,  # capacity command
        },
    }


@pytest.fixture
def mock_connection(
    mock_modbus_connection: MockModbusConnection,
    register_image: RegisterImage,
) -> MockModbusConnection:
    """A ``MockModbusConnection`` with ``register_image`` loaded on the default unit."""
    unit = mock_modbus_connection.for_unit(DEFAULT_UNIT)
    # `load_raw` is typed with `int | str` keys; our images use plain `int` keys.
    unit.load_raw(cast("Mapping[str, Mapping[int | str, int | bool]]", register_image))
    return mock_modbus_connection


@pytest.fixture
def mock_get_unit(mock_connection: MockModbusConnection) -> Generator[mock.MagicMock]:
    """Point ``async_get_unit`` at the mock connection."""

    def _async_get_unit(
        hass: HomeAssistant,
        entry: MockConfigEntry,
        params: ModbusParams,
        unit_id: int,
    ) -> MockModbusUnit:
        return mock_connection.for_unit(unit_id)

    with mock.patch(
        "custom_components.aquagem_modbus.async_get_unit",
        side_effect=_async_get_unit,
    ) as patched:
        yield patched


@pytest.fixture
def mock_temporary_unit(
    mock_connection: MockModbusConnection,
) -> Generator[mock.MagicMock]:
    """Point ``async_get_temporary_unit`` at the mock connection."""

    @asynccontextmanager
    async def _temporary_unit(
        hass: HomeAssistant,
        params: ModbusParams,
        unit_id: int,
    ) -> AsyncGenerator[MockModbusUnit]:
        yield mock_connection.for_unit(unit_id)

    # Patched on ``config_flow`` because that is where the name is imported;
    # the package ``__init__`` does not import ``async_get_temporary_unit``.
    with mock.patch(
        "custom_components.aquagem_modbus.config_flow.async_get_temporary_unit",
        side_effect=_temporary_unit,
    ) as patched:
        yield patched


@pytest.fixture
async def init_integration(
    hass: HomeAssistant,
    mock_get_unit: mock.MagicMock,
) -> AsyncGenerator[MockConfigEntry]:
    """Create a mock TCP config entry and set up the integration."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=tcp_entry_data(),
        unique_id=f"tcp:{TCP_HOST}:{TCP_PORT}:{DEFAULT_UNIT}",
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    yield entry
