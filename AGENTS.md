# AGENTS.md

This file guides AI coding agents (and humans) working in this repository.

## Project Overview

A [Home Assistant](https://www.home-assistant.io/) **custom integration** that connects
**Aquagem inverter pool pumps** to Home Assistant over **Modbus** (TCP or serial). It is
distributed via HACS (`hacs.json`) and lives in `custom_components/aquagem_modbus/`.

The integration is a thin wrapper around the PyPI library **`aquagem-modbus`** (pinned
to `==0.1.0` in `manifest.json` and `pyproject.toml`). All Modbus protocol knowledge
lives in the library; this repo only does Home Assistant wiring.

- Domain: `aquagem_modbus`
- iot_class: `local_polling` (30 s poll, `UPDATE_INTERVAL` in `const.py`)
- Quality scale target: **bronze** (see `custom_components/aquagem_modbus/quality_scale.yaml`)
- Codeowner: `@ringods`

## Repository Layout

```
custom_components/aquagem_modbus/   # The integration
  __init__.py        # async_setup_entry / async_unload_entry, PLATFORMS list
  config_flow.py     # User flow: menu → tcp | serial, probes device before creating entry
  const.py           # DOMAIN, defaults, poll interval
  coordinator.py     # AquagemDataUpdateCoordinator: polls Aquagem device
  entity.py          # AquagemEntity base: shared device info, write/error handling
  helpers.py         # create_modbus_params(), error_detail()
  sensor.py          # Sensor platform (operating_state, running_capacity, power, energy, ...)
  binary_sensor.py   # Binary sensor platform (fault_active + 16 individual fault flags)
  switch.py          # Switch platform (pump power on/off)
  number.py          # Number platform (capacity setpoint 30-100%)
  manifest.json      # HA manifest: dependencies (modbus, usb), requirements
  quality_scale.yaml # HA quality-scale rule tracker
  translations/en.json  # English translations
tests/
  conftest.py        # HA test fixtures + MockModbusConnection wiring
  test_config_flow.py
  test_const.py
  test_init.py
  test_sensor.py
  test_binary_sensor.py
  test_switch.py
  test_number.py
pyproject.toml       # uv project (package = false); dev group pins homeassistant
mise.toml            # Python 3.14.2
hacs.json            # HACS metadata
```

## Toolchain & Commands

- **Package manager: `uv`**. Run everything through it (e.g. `uv run python ...`).
- **Python 3.14.2**, pinned by `mise.toml` (mise manages the interpreter).
- The dev dependency group pins `homeassistant==2026.10.2`, `pytest`, and
  `pytest-homeassistant-custom-component` (HA's test plugin stack, incl.
  `pytest-asyncio`, `syrupy`, `respx`). It is built against the same HA version.
- pytest is configured in `pyproject.toml` under `[tool.pytest.ini_options]`
  (`testpaths = ["tests"]`, `asyncio_mode = "auto"` — required by
  `pytest-asyncio`).
- Run the test suite with:

```sh
uv run pytest -v
```

## Architecture (how the pieces fit)

1. **Config flow** (`config_flow.py`): user picks `tcp` or `serial` in a menu step.
   - TCP: host + port (default 502) + Modbus unit ID (default 170 / 0xAA, range 1–247).
   - Serial: port only — the pump's line settings are **fixed** (constants in the
     `aquagem-modbus` library; don't make them user-configurable).
   - Before creating the entry, the flow **probes the device** via
     `homeassistant.components.modbus.async_get_temporary_unit` and distinguishes
     connection errors ("link down") from a silent unit ("link up, no Modbus
     answer") from a non-Aquagem device.
   - The pump has **no serial number**, so duplicate detection uses
     the connection settings (connection type + endpoint + unit ID) as the
     unique ID via `unique_id_for()`.

2. **Setup** (`__init__.py`): builds `ModbusSerialParams`/`ModbusTcpParams` via
   `helpers.create_modbus_params`, gets a `ModbusUnit` from HA's built-in `modbus`
   component with `async_get_unit`, wraps it in `Aquagem(unit)` from the
   `aquagem-modbus` library, creates the coordinator, does a first refresh, stores
   it in `entry.runtime_data`, and forwards to `PLATFORMS`.

3. **Coordinator** (`coordinator.py`): `DataUpdateCoordinator[Status]`.
   The library polls **independent blocks** (`status`, `readings`, `diagnostics`,
   `settings`) and returns an `UpdateReport` with `updated` / `failed` sets.
   The `status` block is read once at setup (identity); the other blocks are
   re-polled every update interval. Partial block failure is **not**
   `UpdateFailed` — entities degrade individually.

4. **Entities** (`entity.py`): `AquagemEntity` (a `CoordinatorEntity`) carries the
   shared `DeviceInfo`. The pump reports no model name or firmware version in its
   identity block, so the registry entry uses fixed manufacturer ("Aquagem") and
   model ("Inverter Pool Pump") strings. Unique ID = `<entry_unique_id>:<entity_key>`.
   Writes go through `_async_write` which maps library exceptions to HA
   `HomeAssistantError` and then requests a refresh.

5. **Sensors** (`sensor.py`): each sensor is an entity description with a
   `value_fn: Callable[[AquagemDataUpdateCoordinator], float | int | str | None]`.
   Sensors: `operating_state` (enum), `running_capacity` (%), `power` (W),
   `energy` (kWh, optional V1.5), `mode_code` (optional V1.5),
   `software_version` (optional V1.5).

6. **Binary sensors** (`binary_sensor.py`): `fault_active` plus one binary sensor
   per fault bit in the `FaultFlag` enum (16 total).

7. **Switch** (`switch.py`): `pump_power` reads `operating_state` for on/off state.
   Turn ON writes the last-known capacity (or 50% default) to the command register;
   turn OFF writes 0.

8. **Number** (`number.py`): `capacity` reads/writes the command register (3001).
   Range 30–100% in 5% steps. Unavailable when the command register reads 0 (off).

## The `aquagem-modbus` library (installed, read it in `.venv` when unsure)

```python
from aquagem_modbus import Aquagem, AquagemError, AquagemConnectionError
```

- `Aquagem(unit: ModbusUnit)` with sub-components (each a "block"):
  `status` (read once for identity), `readings`, `diagnostics` (optional V1.5),
  `settings`.
- `await pump.async_update() -> UpdateReport` (all blocks),
  plus `async_update_status()` / `async_update_readings()` / `async_update_settings()`.
- Exception hierarchy: `AquagemError` (base), `AquagemConnectionError` (transport
  down), `AquagemTimeoutError` (silent device), `AquagemRefusedError` (device
  refused), `NotAnAquagemDeviceError` (wrong device type).
- `Status` exposes `operating_state` (OperatingState enum), `faults` (FaultFlag),
  `fault_active` (bool).
- `Readings` exposes `running_capacity` (int %), `power` (int W).
- `Diagnostics` (optional) exposes `energy` (float kWh), `mode_code` (int),
  `software_version` (int).
- `Settings` exposes `command` (int) and `async_write_capacity(percent)` /
  `async_turn_off()`.

## Testing Conventions

Tests are plain pytest with `pytest-homeassistant-custom-component` (HA test
fixtures, `MockConfigEntry`, `enable_custom_integrations`). Key fixtures in
`tests/conftest.py`:

- **`mock_connection`** — a `MockModbusConnection` whose unit register map is
  parametrized via `register_image` (pass `@pytest.mark.parametrize("register_image", [...], indirect=True)`).
- **`init_integration`** — creates the mock config entry and sets it up.
- **`mock_get_unit` / `mock_temporary_unit`** — patch `async_get_unit` /
  `async_get_temporary_unit` so the integration talks to the mock.
- The integration must be loadable from `custom_components/`
  (`auto_enable_custom_integrations` fixture is autouse).
- Snapshots use `HomeAssistantSnapshotExtension` (syrupy).

When writing tests, patch **`custom_components.aquagem_modbus`** paths.

## Code Conventions

- **Strict typing**; use `@override` for all overridden methods/properties
  (the codebase is written for Python 3.14 — `type` aliases, `@dataclass(kw_only=True, frozen=True)`).
- Constants in `const.py`, typed `Final` where appropriate.
- Every HA error raised to the UI uses `translation_domain=DOMAIN` and a
  `translation_key` that **must exist in `translations/en.json`**.
- Use `helpers.error_detail(err)` (`str(err.__cause__ or err)`) for
  `translation_placeholders` — the library's top-level message duplicates the
  translated text.
- Docstrings on modules, classes, and public methods; keep them short and
  factual.
- `manifest.json` is the source of truth for HA metadata; keep `requirements`
  and `pyproject.toml` dependencies in sync when bumping `aquagem-modbus`.
- Bump the version in `manifest.json` on changes.
