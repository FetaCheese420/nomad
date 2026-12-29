# Architecture

Four blocks: power, compute, sensing, actuation. Lines that are not yet wired are labeled on the diagram. No current or mass (except the vendor LD19 figure) on this page is a bench measurement. Assigned RP1 PWM pins await Stage 5 continuity checks.

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true, "padding": 8}, "themeVariables": {"fontSize": "16px"}}}%%
flowchart LR
  subgraph Power
    pack["3S LiPo"]
    bank["Anker 737"]
  end
  subgraph Compute
    pi["Pi 5 4 GB"]
  end
  subgraph Sensing
    ld["LD19"]
  end
  subgraph Actuation
    mdd["MDD3A"]
    tracks["Track motors"]
  end
  pack -->|"3S + 5–7.5 A fuse"| mdd
  bank -->|"USB-C"| pi
  pi <-->|"CP2102 USB"| ld
  pi -->|"RP1 PWM 12/13/18/19"| mdd
  mdd --> tracks
```

Phase 1 uses the bank and the pack as separate sources. Phase 2 replaces the bank with a 5 V / 5 A buck fed from the same pack. Neither phase has a selected regulator for the motor terminals. See [Power and wiring](../hardware/power-wiring.md). Bench commands: [Quick reference](../quick-reference.md). Invariants and the FMEA live in the [safety case](safety-case.md). Dashboard pairing and the ASVS map live in [Dashboard security](../security.md). Settled choices are the [ADRs](../adr/index.md).

## Bill of materials

Purchased lines were ordered 2026-12-10. Prices are the figures recorded on the order. Only the MDD3A line is explicitly inclusive of shipping. See the [build log](../build-log/index.md) for the dated receiving and bring-up record.

| Item | Model | Vendor | Price | Status |
| --- | --- | --- | --- | --- |
| Chassis | ROB0128 Devastator, metal DC gear motors | BerryBase | 79.90 € | Ordered 2026-12-10; assembly not yet recorded in build log |
| Compute | RPI5-4GB, bare board | BerryBase | 123.90 € | Received; Ubuntu Server 26.04.1 installed and Stage 0 run ([2026-12-17](../build-log/index.md#2026-12-17)) |
| Case / cooling | RPI5-ARC-FA Armor Fan Case, black | BerryBase | 13.90 € | Ordered 2026-12-10; not yet fitted (Stage 1) |
| LiDAR | youyeetoo FHL-LD19 kit with adapter | Amazon.de | 72.50 € | Arrived 2026-12-12; not yet powered |
| Motor driver | Seeed Studio MAKER MDD3A | OpenELAB | 20.54 € incl. shipping | Shipped 2026-12-11; not yet powered or wired |
| Motor energy | 3S LiPo packs, already owned | — | — | On hand; not yet connected. Capacity, C-rating, connector TBD |
| Compute energy | Anker 737 power bank, already owned | — | — | On hand; boots Pi 5 via USB-C (5 V / 3 A max, 600 mA USB peripheral cap) |

Sum of the five priced lines: **310.74 €**. That is not a landed-cost total.

The case is an Armor Fan Case, not the official Raspberry Pi Active Cooler. That changes the top envelope and how the 40-pin header is reached. Mount notes are on [Mounts and CAD](../hardware/mounts-cad.md).

The Pi was ordered as a bare board. No official 27 W USB-C PSU is in the BOM. Phase 1 compute power is the Anker 737.

## Interface map

| Link | From | To | Notes |
| --- | --- | --- | --- |
| Compute power | Anker 737 USB-C | Pi 5 USB-C | 5 V / 3 A max. Firmware caps USB peripherals at 600 mA. |
| Lidar | Pi USB-A | CP2102 → LD19 ZH1.5 | 5 V, GND, TX only. `/dev/ld19`. |
| Motor power | 3S LiPo + | Fuse, then MDD3A VB+ | Pack − to VB−. Fuse is the pullable disconnect. |
| Motor PWM | GPIO 12/13/18/19 | M1A/M1B/M2A/M2B | 20 kHz RP1 PWM0. 10 kΩ pull-downs to GND. |
| Logic ground | Pi GND | MDD3A GND | Tie before any PWM wire. Confirm GND to VB− on the received board. |
| Forbidden | MDD3A 5VO | anything | 5 V / 200 mA. Leave open. |

## Power budget

Measured current is empty on purpose. Datasheet numbers are the design ceiling or the published typical, not a load test of this vehicle.

| Rail | Phase 1 source | Voltage constraint | Published current | Measured |
| --- | --- | --- | --- | --- |
| Compute | Anker 737, USB-C into the Pi | Official Pi 5 PSU is 5.1 V / 5 A. Anker 737 provides 5 V / 3 A max (Pi enforces 600 mA USB peripheral cap). Voltage under motor/SLAM load is TBD. | Supply must be able to hold 5 V. Device draw TBD. | TBD |
| Lidar | Pi 5 USB-A via CP2102 USB-UART adapter | 5 V nominal. LD19 manual: 4.5–5.5 V at P5V. | ~180 mA via USB-UART (inside 600 mA USB cap); see [pinout](../hardware/pinout-interfaces.md). In-system draw TBD. | TBD |
| Motors | 3S LiPo through 5–7.5 A inline fuse and MDD3A | Driver VB: 4–16 V. ROB0128 motors: 2–7.5 V operating, 6 V rated. Phase 1 caps PWM at 50%. Pulses are still pack voltage. | Stall 2.3 A per motor at 6 V (published). Do not reuse that figure at pack voltage. | TBD |
| Logic | Pi GPIO (RP1 PWM0: GPIOs 12, 13, 18, 19) | 3.3 V. MDD3A logic high is valid from 1.7 V. GPIO is not 5 V tolerant. | Not budgeted. | TBD |

The motor-voltage conflict is the gating power issue. Phase 1 controls it with a hard 50% duty cap, a 0.50 duty/s ramp, and a 0.5 s `cmd_vel` watchdog. A series regulator is still unselected. Detail and the pre-power-on checklist are on [Power and wiring](../hardware/power-wiring.md).

## Mass budget

Weigh the as-built vehicle. Do not add the published chassis mass to the LD19 figure and call it a total.

| Item | Measured | Published reference |
| --- | --- | --- |
| LD19 | 47 g (vendor figure on the order) | 47 g |
| LD19 adapter and cable | TBD | Not separated from the 47 g figure |
| Chassis, ROB0128 | TBD | 1.3 kg net, DFRobot / BerryBase listing |
| Pi 5 4 GB, bare | TBD | Not copied here |
| Armor Fan Case | TBD | Not copied here |
| MDD3A | TBD | Not copied here |
| Pack, bank, wire, fasteners, mounts | TBD | — |
| Vehicle | TBD | — |

## Open items

| Item | Where it closes |
| --- | --- |
| Motor-terminal voltage. Phase 1 uses the 50% duty cap. A regulator is still unselected. | [Power and wiring](../hardware/power-wiring.md) |
| MDD3A RP1 PWM0 header continuity (GPIOs 12, 13, 18, 19; pins 32, 33, 12, 35) and Pi GND pin | [Pinout](../hardware/pinout-interfaces.md) |
| LD19 adapter is USB-UART. `lsusb` ID and ZH1.5 wire colors are still open. | [Pinout](../hardware/pinout-interfaces.md) |
| `pwm-4chan-pi5` overlay is packaged at `hardware/overlays/pwm-4chan-pi5.dts`. `setup-pi5.sh` installs the `.dtbo` into `/boot/firmware/current/overlays/` on Ubuntu 26.04 and persists it under `/etc/flash-kernel/dtbs/overlays/`. Stage 5 still verifies pin mux after reboot. | [Pinout](../hardware/pinout-interfaces.md#pi-5-4-channel-rp1-pwm-overlay-and-udev-permissions), Stage 5 |
| `odom` source. Phase 1 is laser scan matching. No wheel encoders. The publisher is not in this repo. | [Software](../software/index.md) |
| Phase 2 buck part number | [Power and wiring](../hardware/power-wiring.md) |
| As-built mass and current under load | This page, after the bench work |
