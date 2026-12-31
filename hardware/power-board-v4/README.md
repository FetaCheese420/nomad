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
| 1 | One USB-C cable, request 20 V | J1, F1, D1 TVS2200DRVR, U1 CH224A. CFG1 is GND and CFG2/CFG3 are open. |
| 2 | 5 V / 5 A to the Pi on USB-C, advertise 3 A | U2 TPS56637 at 5.118 V. R24 and C17 are the series feedforward network. J2 Rp resistors are 10 kΩ. Set `PSU_MAX_CURRENT=5000`. |
| 3 | 6 V motor rail | U3 LMR33630. The switch current limits are peak and valley inductor limits, not a calibrated motor-current limit. |
| 4 | Input OVP turns Q1 off | Q7, DZ1 BZX84C24LT1G, R70 1.00 kΩ, R77 10.0 kΩ, R71 1.50 kΩ. |
| 5 | Pi output OVP | Q8 NTTFS015P03P8ZTWG, Q9, U7 ATL431AIDBZR. Trip window is about 5.45 V to 5.76 V. |
| 6 | GPIO17 enables the motor rail, default off | Q10, Q11, R32 10.0 kΩ, R33 100 kΩ, R34 100 kΩ, R35 20.0 kΩ, R36 100 kΩ. |
| 7 | Three status LEDs | D10 from `VIN_20`, D11 from the Pi rail, D12 from the motor rail. |
| 8 | Sense all three rails | U4, U5, U6 INA226 at 0x40, 0x41, and 0x44. Shared ALERT on GPIO24. |
| 9 | Pi inlet above 4.63 V at 5 A | Drop budget below. 25 °C worst case is 4.687 V. Hot worst case is 4.663 V. |
| 10 | About 72 × 48 mm, 4 layers | Outline is 72 × 48 mm. Stack is JLC04161H-7628. |

## Power flow

```mermaid
flowchart LR
  bank["Anker 737"] --> j1["J1 USB-C sink"]
  j1 --> f1["F1 5 A"]
  f1 --> tvs["D1 TVS2200DRVR"]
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

## Input clamp

D1 is TI TVS2200DRVR, the same part and LCSC number C523793 used on v3. Pins 1-3 and the exposed pad are GND. Pins 4-6 are `VIN_PD`. VRWM is 22 V, so the standoff is above the 21 V top of a 20 V contract. VBR is 24.6 V to 27.6 V at 1 mA.

TI SLVSED5C gives these clamp maxima:

| Condition | Clamp maximum |
| --- | --- |
| 24 A, 8/20 µs, VIN = 0 V, 27 °C | 27.7 V |
| 40 A, 8/20 µs, VIN = 0 V, 27 °C | 28.0 V |
| 35 A, 8/20 µs, VIN biased at VRWM, 125 °C | 28.35 V |

28.35 V is under the CH224A VBUS, PG, VHV, and CC absolute maximum of 32 V, the TPS56637 VIN absolute maximum of 32 V, the LMR33630 VIN absolute maximum of 38 V, the INA226 bus and common-mode range of 36 V and absolute maximum of 40 V, Q1 at 40 V, and C1 at 50 V. It is above the TPS56637 recommended maximum of 28 V. That 0.35 V excursion is recorded in D-03. INA226 U4 and both bucks sit behind Q1, so they see the clamp only after Q1 is on. Capacitance is 105 pF, so C1 plus D1 stays well under the 10 µF attach limit while Q1 is off.

D1 is a transient clamp on `VIN_PD`. IBR absolute maximum is 18 mA DC. A sustained voltage above VBR, 24.6 V minimum, cooks D1 even after Q1 opens. F1 does not open quickly at 5 A. A D1 that fails short still clamps `VIN_PD`. The Anker 737 offers 28 V only on an EPR request, and the CH224A 20 V configuration does not make that request. The input OVP sweep is done with D1 unpopulated, or with the supply limited to 10 mA or less. See D-03 and D-12.

SMAJ22A is rejected because its clamp is 35.5 V at 11.3 A, above the CH224A 32 V absolute maximum. SMAJ18A is rejected because VRWM is 18.0 V, below 21 V. SMAJ20A is rejected because VRWM is 20.0 V, below 21 V, and its clamp is 32.4 V, above 32 V.

LCSC retail stock for C523793 was 0 on 2026-12-31. JLCPCB stock was 270, at 1.8907 USD for 1 to 9 pieces. The board is assumed to be JLC-assembled.

## Pi inlet drop budget

The Pi 5 undervoltage warning is 4.63 V. The 25 °C budget uses the 5.032 V rail minimum, 15 mΩ of copper, and 40 mΩ from the J2 pads to the Pi inlet. Those figures are budgets, not measurements.

The 15 mΩ copper figure is the board copper from the buck output to the J2 pads, including the board GND return. It does not include Q8 RDS(on), RS2, or the mated USB-C contacts.

The 40 mΩ figure is the path from the J2 pads to the Pi inlet. It includes the J2 contacts, the short 5 A cable conductors, the Pi receptacle contacts, and the GND return of that cable and those contacts. Do not add USB contact maxima on top of that 40 mΩ. If a measured path from the J2 pads to the Pi inlet is above 40 mΩ, this budget does not hold.

Q8 gate is pulled to GND by R72, so the normal gate-to-source voltage is about -5.1 V. The budget uses the datasheet maximum of 12 mΩ at -4.5 V, which is the weaker of the two published points.

Series parts on the Pi path at 25 °C:

| Element | Resistance used | Drop at 5 A |
| --- | --- | --- |
| Q8 NTTFS015P03P8ZTWG | 12 mΩ maximum at -4.5 V | 0.060 V |
| RS2 | 2 mΩ | 0.010 V |
| Copper | 15 mΩ | 0.075 V |
| Cable, contacts, and return | 40 mΩ | 0.200 V |
| Total | 69 mΩ | 0.345 V |

Worst-case inlet at 25 °C: 5.032 - 0.345 = 4.687 V. Margin to 4.63 V is 0.057 V.

Hot case used here: 5 A, local ambient 40 °C, copper 40 °C above 25 °C, and Q8 thermal resistance 88 °C/W. The datasheet 47 °C/W figure is for 1 in² of 2 oz copper. This board is 1 oz outer copper, so 88 °C/W is the bound used here. The datasheet does not publish a maximum RDS(on) temperature coefficient. The hot resistance uses 0.0045 /°C as a bound. Iterating Q8 loss gives 14.5 mΩ and a junction near 72 °C. Loss is about 0.36 W. Copper at +40 °C is 15 × (1 + 0.00393 × 40) = 17.4 mΩ.

| Element | Hot resistance used | Drop at 5 A |
| --- | --- | --- |
| Q8 NTTFS015P03P8ZTWG | 14.5 mΩ | 0.073 V |
| RS2 | 2 mΩ | 0.010 V |
| Copper | 17.4 mΩ | 0.087 V |
| Cable, contacts, and return | 40 mΩ | 0.200 V |
| Total | 73.9 mΩ | 0.369 V |

Hot worst-case inlet: 5.032 - 0.369 = 4.663 V. Margin to 4.63 V is 0.033 V. The soak measurement decides.

## Q8 fault, gate, and turn-off

The Q8/Q9/U7 chain stays. Q8 is NTTFS015P03P8ZTWG, LCSC C893905. LCSC and JLC stock were 100 on 2026-12-31. The package is WDFN-8. Pins 1-3 are the source on `+5V1_PRE`. Pin 4 is the gate. Pins 5-8 and the exposed pad are the drain on `+5V1_FET`.

A shorted buck high-side switch puts about 20 V on the Q8 source. A 20 V contract can be 21 V. Until Q9 turns on, R72 holds the gate near GND, so |VGS| can reach about 21 V and |VDS| can reach about 21 V if the drain is at 0 V. NTTFS015P03P8Z is rated 30 V and VGS ±25 V. The 30 V rating covers 21 V with 9 V of margin. The ±25 V gate rating covers 21 V with 4 V of margin.

The owner target was about 5 mΩ at the actual gate voltage. No part that was in LCSC and JLC stock on 2026-12-31 met both that resistance and the fault ratings. NTTFS015 is 12 mΩ maximum at -4.5 V and 7.5 mΩ maximum at -10 V. See D-21 for the rejected parts.

Q9 turns Q8 off by pulling the gate to the source. Total gate charge is 37 nC at -4.5 V. At 1 mA, 5 mA, and 10 mA that charge takes 37 µs, 7.4 µs, and 3.7 µs. During a normal trip the Q9 base current through R73 is only a few tenths of a milliamp, so the turn-off time is tens of microseconds unless the transistor beta is high. During the 20 V fault the same resistor sees a larger voltage, and the FET ratings cover the interval before the gate reaches the source. Turn-on through R72 is about 233 µA at 5.12 V. That is acceptable for a switch that is normally on. R72 is 22 kΩ so a small Q9 leakage current moves the gate less than the old 100 kΩ pull-down did.

## Trip windows

Input OVP uses onsemi BZX84C24LT1G. R70 is 1.00 kΩ from `VIN_PD` to the zener cathode node `Q7_B`. R77 is 10.0 kΩ from `Q7_B` to the Q7 base. DZ1 cathode is on `Q7_B`. At the trip, zener current is about 0.65 mA to 0.70 mA. The datasheet publishes VZ at 1 mA and 5 mA, not at 0.65 mA. Bounding the 1 mA minimum with the 250 Ω knee gives about 22.63 V at 25 °C. Trip is about VZ + VEB, so the 25 °C window is about 23.3 V to 26.3 V.

The old 100 kΩ base resistor let Q7 turn on near a few microamps. The datasheet does not publish VZ there. The current-limit pair keeps the trip off that microamp knee.

Cold floor at -40 °C: the 1 mA minimum, the knee correction, and 22.0 mV/K give a VZ bound of about 21.20 V. That is still above 21 V before VEB is added. The trip itself is higher. Hot trip at +85 °C: 25.60 V + 22.0 mV/K × 60 K = 26.92 V, plus VEB. A 0.85 V VEB puts that near 27.77 V, under the TPS56637 28 V recommended maximum. At the 28.35 V clamp, zener current is about 5.7 mA and zener dissipation is about 128 mW. See D-12 and D-14.

The 25 °C trip window overlaps the TVS2200 VBR minimum of 24.6 V. A window entirely below 24.6 V is not feasible without a cold false trip at 21 V. BZX84C22LT1G VZ minimum at 1 mA is 20.7 V, and 20.0 mV/K over 65 K puts that near 19.4 V. The C24 window stays.

C4 discharges through R71 in about 550 µs. A fast step toward 28 V can reach `VIN_BUCK` during that interval, still under the 32 V absolute maximum. R71 stays 1.50 kΩ so Q1 |VGS| stays under 0.58 V while OVP holds Q1 off.

With Q7 saturated, R71 at 1.50 kΩ, PG at 0 V, and VCE(sat) at 0.3 V, |VGS| of Q1 stays under 0.58 V at 28.35 V in the 1% worst case. The DMP4015SSS threshold minimum is 1.5 V at 25 °C. The old 10 kΩ R71 left |VGS| near 1.4 V to 1.6 V, at that minimum. During the trip, PG has to sink about 185 µA at 28.35 V. The normal on-state PG current stays about 80 µA. At the 28.35 V clamp the normal on-state |VGS| is 11.34 V, inside ±25 V.

Pi OVP uses ATL431AIDBZR because a 5.1 V zener window can fall through the 5.204 V rail maximum when hot, and because TL431 Figure 6-4 still draws hundreds of microamps when REF is near 2.3 V. Conservative ATL431 window: 5.450 V to 5.755 V. Rail maximum is 5.204 V. The 6.0 V ceiling is the Pi 4 inlet absolute maximum. The Pi 5 datasheet does not publish that limit. R74 is 10.0 kΩ 0805, so a 28.35 V fault stays under the 125 mW rating. See D-20 and D-22.

## Motor rail current

LMR33630 high-side peak current limit is 3.85 A minimum, 4.5 A typical, and 5.05 A maximum. The low-side valley limit is 2.9 A minimum, 3.5 A typical, and 4.1 A maximum. Those figures are inductor peak and valley limits, tested open loop. They are not a calibrated motor-current limit. Using the minima, an approximate maximum output current is (2.9 + 3.85) / 2 = 3.375 A. Two motors stall at about 2.3 A each, 4.6 A together, so a dual stall reaches the switch limits and the 6 V rail sags. Firmware still caps duty at 50%. See D-25.

## Enable

GPIO17 does not connect straight to LMR33630 EN. R32 10.0 kΩ goes from GPIO17 to the Q10 base. R33 100 kΩ holds that base low when GPIO17 is low or floating. Q10 collector pulls the Q11 base through R35 20.0 kΩ. R34 100 kΩ holds the Q11 base at `VIN_BUCK` when Q10 is off. Q11 emitter is `VIN_BUCK`. Q11 collector is `EN_MOT`. R36 100 kΩ holds `EN_MOT` low when Q11 is off.

When `VIN_BUCK` is 0 V, Q11 cannot source current and R36 holds EN at 0 V, inside the EN absolute maximum of VIN + 0.3 V. When GPIO17 is high and `VIN_BUCK` is 20 V, Q11 saturates and EN sits near `VIN_BUCK`. The rail stays off when GPIO17 is low or floating. See D-30, D-31, and D-32.

## Sensing

INA226 common-mode and bus ranges are 0 V to 36 V, independent of VS. Absolute maximum is 40 V. A 20 V contract, a 28 V PDO, and the 28.35 V TVS clamp are inside the 36 V operating range. See D-33 and D-34.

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

The board does not put more than 3.3 V on SDA, SCL, GPIO17, or ALERT. Those nets stay on the Pi 3.3 V domain.

## BOM

`bom.csv` has 78 parts. The extended total is 17.6941 USD, about 16.60 EUR at the same 0.9379 EUR/USD rate used for v3. PCB and shipping are excluded. Every passive has an LCSC number. D1 and U7 are priced from JLCPCB. That costing file keeps the `TOTAL` row.

`jlc-bom.csv` is generated by `python3 scripts/export_jlc_bom.py hardware/power-board-v4/bom.csv`. It uses the JLCPCB headers `Comment,Designator,Footprint,LCSC Part #` and has no `TOTAL` row.

`jlc-cpl.csv` is generated by `python3 hardware/power-board-v4/export_jlc_cpl.py`. The script starts from `kicad-cli pcb export pos`, which already negates KiCad Y, so Mid Y is negative and matches the Gerber origin. SOIC, SSOP, TSSOP, WSON-6, and WDFN-8 add 270°. SOT-23 adds 180°. HSOP-8 stays at the native angle. J3 and J4 use the pad centroid. See D-45.

## Ordering checklist

1. Confirm `bom.csv` still lists 78 parts and the fitted LCSC numbers.
2. Upload the Gerbers, `jlc-bom.csv`, and `jlc-cpl.csv`.
3. Open the JLC 3D assembly preview before paying.
4. Check U1-U7, D1, D2, D10-D12, Q1, Q7-Q11, and DZ1 for rotation.
5. J1 and J2 use the KiCad origin. The EasyEDA head for C3020560 sits 1.32 mm closer to the signal row than that origin. If the preview shifts J1 or J2 outward by 1.32 mm, correct the CPL before ordering.
6. Q8 uses the KiCad origin. The EasyEDA head for C893905 is offset 0.735 mm toward pins 1-4. The 3D body center matches KiCad. If the preview shifts Q8 by 0.735 mm, correct the CPL before ordering.
7. Check live JLCPCB stock for U7 C134067. ATL431BIDBZR and ATL431AQDBZR are the pin-compatible alternates in D-20.

## Bring-up

1. Inspect the unpowered board. Confirm J4 pinout with a meter.
2. Leave the Pi and the MDD3A disconnected. Power J1 from a current-limited 5 V source. `VIN_20` must stay near 0 V. D10 must stay off.
3. With J1 still unpowered, drive GPIO17 high and confirm `EN_MOT` stays near 0 V. Then remove that GPIO voltage.
4. Power J1 from the Anker 737. `VIN_PD` must be 20 V. D10 must light. `+5V1_PI` must be about 5.12 V. D11 must light.
5. Scope CH224A PG and `VIN_20` from the 5 V attach through the 20 V contract. Q1 must stay off until PG asserts, and `VIN_20` must stay near 0 V during the 5 V attach.
6. Connect the Pi through a short 5 A cable. Set `PSU_MAX_CURRENT=5000`. Confirm `i2cdetect` shows 0x40, 0x41, and 0x44. Phase 1 `scripts/setup-pi5.sh` does not yet enable I2C1, install `i2c-tools`, or add the login user to the `i2c` group. ROS does not yet drive GPIO17 or read the INA226 devices or GPIO24. Those stay a documented TODO until a board is commissioned.
7. Leave GPIO17 low. `+6V` must stay off. Drive GPIO17 high. D12 must light and `+6V` must be about 6.0 V.
8. Load the Pi rail at 5 A. After a thermal soak, with the board and cable warm, measure the Pi inlet. It must stay above 4.63 V. Also measure Q8 drop, the board copper drop, and the drop from the J2 pads to the Pi inlet. Realistic Pi load is under 3 A. The board still has to survive this 5 A step.
9. Raise `+5V1_PRE` and confirm the Pi OVP opens between the rail maximum and 6.0 V. At the normal 5.12 V rail, confirm Q8 |VGS| stays near 5.1 V. The 6.0 V figure is the Pi 4 ceiling. The Pi 5 datasheet does not publish an inlet absolute maximum.
10. Leave D1 unpopulated, or limit the supply to 10 mA or less. Raise `VIN_PD` and confirm input OVP turns Q1 off above 21 V and below the buck limits. During the trip, measure Q1 |VGS| and confirm it stays well below 1.0 V. Measure PG current while OVP holds Q1 off. A supply that can push more than 18 mA into a populated D1 will cook D1 once `VIN_PD` passes VBR.
11. Repeat the input OVP sweep cold, at or below 0 °C if a chamber is available, and again near -40 °C if it is available. Keep D1 unpopulated, or keep the supply at 10 mA or less. The cold trip must stay above 21 V. Hold 21 V cold and confirm Q1 stays on.
12. Command both motors to stall at 50% duty. Confirm the motor rail sags or hiccups and the Pi rail stays up. This checks the switch limits. It does not calibrate a motor-current limit.
13. Run the Pi rail at 5 A and the motor rail at 3 A for 30 minutes. Read U2 and U3 with an IR camera or a thermocouple. U2 must stay under 150 °C and U3 must stay under 125 °C. Stop the test if either package reaches those limits.

## Accepted risks

- Q1 body diode can back-feed J1 if `VIN_20` is still up after the cable is removed.
- The 28.35 V TVS clamp is above the TPS56637 28 V recommended maximum. It stays under the 32 V absolute maximum.
- D1 is a transient clamp on `VIN_PD`. A sustained overvoltage above 24.6 V cooks D1. A fail-short D1 still protects the parts behind it.
- J3 has no polarity protection.
- The PCB is placed and not routed. Placement packs courtyards. Routing still has to keep the Pi path inside the copper budget and take the shunt Kelvin traces from the inner edges of pads 1 and 2.
- The stack stays 1 oz outer copper. A 2 oz outer stack was not quoted. See D-46.
- Items that could not be verified are listed at the end of [`DECISIONS.md`](DECISIONS.md).

## Checks

```bash
kicad-cli sch erc --severity-error --exit-code-violations \
  hardware/power-board-v4/nomad-power-board-v4.kicad_sch
kicad-cli pcb drc --schematic-parity --severity-error --exit-code-violations \
  hardware/power-board-v4/nomad-power-board-v4.kicad_pcb
python3 scripts/check_kicad_footprints.py
python3 scripts/check_usb_c_orientation.py
python3 scripts/check_v4_footprint_jumpers.py
```

Unconnected items are warnings because the board is not routed.
