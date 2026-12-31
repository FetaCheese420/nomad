# NOMAD power board v4

KiCad 10 project for the simplified USB-PD power board. It is a design, not a fabricated or commissioned board. Phase 1 wiring stays in force until a board is built and measured.

v1 is [`hardware/power-board/`](../power-board/). v2 is [`hardware/power-board-v2/`](../power-board-v2/). v3 is [`hardware/power-board-v3/`](../power-board-v3/). Those folders stay unchanged. Open `nomad-power-board-v4.kicad_pro` in KiCad 10.0.x. The PCB is placed and not routed. The owner routes it.

Every owner-specified choice and every agent choice is in [`DECISIONS.md`](DECISIONS.md). Read that file before changing a value.

Author: FetaCheese420.

## What this board does

An Anker 737 feeds one USB-C receptacle. CH224A requests 20 V. Q1 stays off until that contract exists, so the buck capacitors are not on VBUS at attach. The Pi rail is 5.12 V at 5 A on a second USB-C receptacle. The motor rail is 6.0 V for a Cytron MDD3A and is off until GPIO17 is high. Three INA226 devices measure the 20 V input, the Pi rail, and the motor rail.

Out of scope: PD source chip, eFuse, input back-to-back FET, motor polarity diode, watchdog, and E-STOP.

## Requirements trace

| ID | Requirement | How it is met |
| --- | --- | --- |
| 1 | One USB-C cable, request 20 V | J1, F1, D1 SMAJ22A, U1 CH224A. CFG1 is GND and CFG2/CFG3 are open. |
| 2 | 5 V / 5 A to the Pi on USB-C, advertise 3 A | U2 TPS56637 at 5.118 V. R24 and C17 are the series feedforward network. J2 Rp resistors are 10 kΩ. Set `PSU_MAX_CURRENT=5000`. |
| 3 | 6 V motor rail, current-limited by the buck | U3 LMR33630. Peak current limit is 3.85 A minimum. |
| 4 | Input OVP turns Q1 off | Q7, DZ1 BZX84C24, R70, R71. |
| 5 | Pi output OVP | Q8, Q9, U7 TL431AIDBZR. Trip window is about 5.40 V to 5.87 V. |
| 6 | GPIO17 enables the motor rail, default off | R32 1.00 kΩ and R33 10.0 kΩ. |
| 7 | Three status LEDs | D10 from `VIN_20`, D11 from the Pi rail, D12 from the motor rail. |
| 8 | Sense all three rails | U4, U5, U6 INA226 at 0x40, 0x41, and 0x44. Shared ALERT on GPIO24. |
| 9 | Pi inlet above 4.63 V at 5 A | Drop budget below. Worst case is 4.672 V. |
| 10 | About 72 × 48 mm, 4 layers | Outline is 72 × 48 mm. Stack is JLC04161H-7628. |

## Power flow

```mermaid
flowchart LR
  bank["Anker 737"] --> j1["J1 USB-C sink"]
  j1 --> f1["F1 5 A"]
  f1 --> tvs["D1 SMAJ22A"]
  tvs --> pd["U1 CH224A 20 V"]
  pd --> q1["Q1 soft-start"]
  q1 --> ovpIn["Input OVP"]
  q1 --> senseIn["RS1 and U4"]
  senseIn --> piBuck["U2 5.12 V"]
  senseIn --> motBuck["U3 6.0 V"]
  piBuck --> piOvp["Q8 Pi OVP"]
  piOvp --> j2["J2 Pi USB-C"]
  motBuck --> j3["J3 MDD3A"]
  gpio["J4 GPIO17"] --> motBuck
```

## Pi inlet drop budget

The Pi 5 undervoltage warning is 4.63 V. The budget uses the 5.032 V rail minimum, 15 mΩ of copper, and 40 mΩ of short 5 A cable. Those copper and cable figures are the same budgets v3 used. They are not measurements.

Series parts on the Pi path:

| Element | Resistance used | Drop at 5 A |
| --- | --- | --- |
| Q8 DMP4015SSS | 15 mΩ maximum at -4.5 V | 0.075 V |
| RS2 | 2 mΩ | 0.010 V |
| Copper | 15 mΩ | 0.075 V |
| Cable | 40 mΩ | 0.200 V |
| Total | 72 mΩ | 0.360 V |

Worst-case inlet: 5.032 - 0.360 = 4.672 V. Margin to 4.63 V is 0.042 V.

AO4407A was not used for Q8. The AOS datasheet does not publish an RDS(on) maximum at -4.5 V or -5 V. The guaranteed maxima are 17 mΩ at -6 V and 13 mΩ at -10 V. DMP4015SSS publishes 15 mΩ maximum at -4.5 V. The Q8 gate is pulled to about 5.1 V below the source, so the -4.5 V maximum is the bound used here. Heating still has to be measured. See D-21.

## Trip windows

Input OVP, 25 °C, BZX84C24 grade C at 5 mA: VZ 22.80 V to 25.60 V. With VEB about 0.6 V to 0.7 V, trip is about 23.4 V to 26.3 V. At -40 °C the +22 mV/K coefficient lowers VZ minimum by about 1.43 V. The low-current knee is unverified. See D-12.

Pi OVP uses TL431AIDBZR because a 5.1 V zener window can fall through the 5.204 V rail maximum when hot. Conservative TL431 window: 5.397 V to 5.866 V. Rail maximum is 5.204 V. The 6.0 V ceiling is the Pi 4 inlet absolute maximum. The Pi 5 datasheet does not publish that limit. See D-20.

## Sensing

INA226 common-mode and bus ranges are 0 V to 36 V, independent of VS. A 20 V contract and a 28 V PDO are inside that range. SMAJ22A VC is 35.5 V, just under 36 V. See D-33 and D-34.

| Rail | Shunt | Full-scale check | Address |
| --- | --- | --- | --- |
| Input | RS1 10 mΩ | 5 A × 10 mΩ = 50 mV | U4 0x40 |
| Pi | RS2 2 mΩ | 5 A × 2 mΩ = 10 mV | U5 0x41 |
| Motor | RS3 5 mΩ | 4.6 A × 5 mΩ = 23 mV | U6 0x44 |

INA226 shunt range is ±81.92 mV. Pi current LSB is 1.25 mA and offset is about ±5 mA.

## J4 pinout

| J4 pin | Signal | Pi 5 |
| --- | --- | --- |
| 1 | 3V3 | header pin 1 |
| 2 | GND | header GND |
| 3 | SDA | GPIO2, header pin 3 |
| 4 | SCL | GPIO3, header pin 5 |
| 5 | GPIO17 enable | header pin 11 |
| 6 | ALERT | GPIO24, header pin 18 |

The board does not put more than 3.3 V on SDA, SCL, GPIO17, or ALERT. Those nets stay on the Pi 3.3 V domain. Do not drive GPIO17 high while J1 is unpowered. LMR33630 EN absolute maximum is VIN + 0.3 V. See D-32.

## BOM

`bom.csv` has 71 parts. The extended total is 15.4785 USD, about 14.52 EUR at the same 0.9379 EUR/USD rate used for v3. PCB and shipping are excluded. Several passives are estimates. `jlc-cpl.csv` is the placement file. Rotation is the KiCad orientation.

## Bring-up

1. Inspect the unpowered board. Confirm J4 pinout with a meter.
2. Leave the Pi and the MDD3A disconnected. Power J1 from a current-limited 5 V source. `VIN_20` must stay near 0 V. D10 must stay off.
3. Power J1 from the Anker 737. `VIN_PD` must be 20 V. D10 must light. `+5V1_PI` must be about 5.12 V. D11 must light.
4. Connect the Pi through a short 5 A cable. Set `PSU_MAX_CURRENT=5000`. Confirm `i2cdetect` shows 0x40, 0x41, and 0x44.
5. Leave GPIO17 low. `+6V` must stay off. Drive GPIO17 high. D12 must light and `+6V` must be about 6.0 V.
6. Load the Pi rail at 5 A and measure the Pi inlet. It must stay above 4.63 V after the board is warm.
7. Raise `+5V1_PRE` and confirm the Pi OVP opens between the rail maximum and 6.0 V.
8. Raise `VIN_PD` with a current-limited supply and confirm input OVP turns Q1 off above 21 V and below the buck limits.

## Accepted risks

- Q1 body diode can back-feed J1 if `VIN_20` is still up after the cable is removed.
- SMAJ22A can clamp at 35.5 V, above the CH224A 32 V absolute maximum.
- GPIO17 high on an unpowered board can exceed the LMR33630 EN rating.
- J3 has no polarity protection.
- The PCB is placed, not routed. Placement packs courtyards. Routing still has to keep the Pi path inside 15 mΩ and Kelvin-connect the shunts.
- Items that could not be verified are listed at the end of [`DECISIONS.md`](DECISIONS.md).

## Checks

```bash
kicad-cli sch erc --severity-error --exit-code-violations \
  hardware/power-board-v4/nomad-power-board-v4.kicad_sch
kicad-cli pcb drc --severity-error --exit-code-violations \
  hardware/power-board-v4/nomad-power-board-v4.kicad_pcb
python3 scripts/check_kicad_footprints.py
python3 scripts/check_usb_c_orientation.py
```

Unconnected items are warnings because the board is not routed.
