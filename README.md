# Home Assistant Integration for Aquagem (Modbus)

[![GitHub Release](https://img.shields.io/github/release/hardes-bv/ha-aquagem-modbus.svg)](https://github.com/hardes-bv/ha-aquagem-modbus/releases)

This integration enables monitoring and control of Aquagem inverter pool pumps in Home Assistant —
connecting locally to the devices via Modbus TCP or RTU.

## Supported devices

| Device | Status |
| --- | --- |
| DM15 / INVERsilence class pumps | Untested |

If you have one of the untested models above, please create an issue to report whether it works or not.

The device support comes from the [aquagem-modbus](https://github.com/hardes-bv/python-aquagem-modbus)
library, which Home Assistant installs from PyPI.

<!-- ha-marketplace:exclude-start -->
## Installation

Home Assistant 2026.11.0 or later: the test package this code comes from ran on 2026.11.0, and the tests run on 2026.11.0.

1. In Home Assistant, open the Marketplace (in Settings), click on `Add from link`, and paste
   `https://github.com/hardes-bv/ha-aquagem-modbus` as the Github link.
2. Install **Aquagem**, then restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Connecting the pump

The pump has an RS485 port. Wire it to
either:

- an RS485 to Modbus TCP gateway, set to **Modbus TCP to RTU**;
- or a USB RS485 adapter on the Home Assistant host.

Swap `A` and `B` if the pump does not answer. The pump answers at Modbus address 170 (0xAA) by default.

## Configuration

Go to **Settings** > **Devices & services** > **Add integration**, select
**Aquagem (Modbus)**, then choose the network or the serial port and enter the gateway
address or the adapter.

## Entities

The integration exposes the following entities:

### Sensors
- **Operating State** — running/stopped enum
- **Running Capacity** — actual running capacity in %
- **Power** — current power consumption in W
- **Energy** — total energy consumption in kWh (V1.5 firmware only)
- **Mode Code** — mode code reported by the pump (V1.5 firmware only)
- **Software Version** — software version (V1.5 firmware only)

### Binary Sensors
- **Fault Active** — whether any fault flag is set
- **16 individual fault sensors** — one per fault bit (DC voltage abnormal, phase loss, no water, etc.)

### Switch
- **Pump Power** — turn the pump on/off. Turning on restores the last-known capacity.

### Number
- **Capacity** — capacity setpoint slider (30–100% in 5% steps)

## Removal

To remove the integration, go to **Settings** > **Devices & services**, select
**Aquagem (Modbus)**, and delete it. This removes the config entry and all its
entities.

## License
This project is licensed under the Apache v2 License - see the LICENSE file for details.
