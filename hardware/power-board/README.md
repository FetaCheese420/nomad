# NOMAD power board

KiCad 10 project for a USB-PD power board. It is a design, not a fabricated or commissioned board. Phase 1 wiring in the docs site stays in force until this board is built and measured.

An optional camera pan/tilt turret section lives on the `Turret` sheet. Every physical part on that sheet is marked DNP. The rest of the board is unchanged if none of those parts are fitted. The camera itself, a Pi Camera Module on the Pi 5 CSI port or a USB camera, does not connect to this board.

The owner places and routes in KiCad 10 on macOS. Review uses `kicad-cli`. Schematic edits go through pull requests.

## Block diagram

```mermaid
flowchart LR
  bank["Anker 737 USB-C 20 V"] --> j1["J1 USB-C sink"]
  j1 --> pd["CH224K requests 20 V"]
  j1 --> fuse1["F1 5 A"]
  fuse1 --> tvs["SMAJ22A"]
  tvs --> fet["Reverse P-FET"]
  fet --> shunt["10 mOhm shunt"]
  shunt --> ina["INA226 0x40"]
  ina --> pi["Pi 5 I2C1 GPIO2/3"]
  shunt --> buck5["TPS56637 5.1 V"]
  shunt --> buck6["TPS56637 6.0 V"]
  buck5 --> fuse2["F2"]
  fuse2 --> j2["J2 USB-C receptacle"]
  j2 --> cable["Short USB-C cable"]
  cable --> pi5v["Pi 5 USB-C"]
  buck6 --> fuse3["F3"]
  fuse3 --> mdd["MDD3A"]
  gpio["Pi GPIO17"] --> buck6
  pi3v3["Pi 3V3"] --> ina
  shunt --> buckS["TPS56637 servo 6.0 V, DNP"]
  buckS --> fuse4["F4, DNP"]
  fuse4 --> servos["J6-J9 servo headers, DNP"]
  pca["PCA9685 0x41, DNP"] --> servos
  pi --> pca
  oe["Pi GPIO27"] --> pca
  pi3v3 --> pca
```

## Power budget

Published figures, not measurements of this board.

Unpopulated turret, the default assembly:

| Load | Voltage | Current used for the budget | Power |
| --- | --- | --- | --- |
| Pi 5, recommended supply | 5.1 V | 5 A | 25.5 W |
| Two Devastator motors at published 6 V stall | 6.0 V | 2 × 2.3 A | 27.6 W |
| Combined output | | | 53.1 W |
| Input at an assumed 90% conversion | 20 V | about 3.0 A | about 59 W |

Turret fitted, peak case used for the budget. Two servos are the assumed fit. Four headers are provided.

| Load | Voltage | Current used for the budget | Power |
| --- | --- | --- | --- |
| Pi 5, recommended supply | 5.1 V | 5 A | 25.5 W |
| Two Devastator motors at published 6 V stall | 6.0 V | 2 × 2.3 A | 27.6 W |
| Two MG996R servos at published 6 V stall | 6.0 V | 2 × 2.5 A | 30.0 W |
| Combined output | | | 83.1 W |
| Input at an assumed 90% conversion | 20 V | about 4.6 A | about 92 W |

The representative servo is the MG996R. The sheet hosted by Digi-Key for that part lists stall current 2.5 A at 6 V, running current 500 mA to 900 mA at 6 V, and an operating range of 4.8 V to 7.2 V: [MG996R sheet](https://media.digikey.com/pdf/Data%20Sheets/Terasic%20Technologies/MG996R.pdf). The TowerPro product page for the same name lists stall current 1400 mA: [MG996R](https://towerpro.com.tw/product/mg996r/). The budget uses the higher published figure. Neither figure is a measurement of a servo on this vehicle.

| Input envelope | Power | Unpopulated turret, about 59 W in | Turret peak, about 92 W in |
| --- | --- | --- | --- |
| 20 V / 3 A | 60 W | About the unpopulated estimate, with no spare capacity. | Above this envelope. |
| 20 V / 5 A | 100 W | Inside this envelope. | Inside this envelope, with about 8 W left on the 90% estimate. |

The Anker 737 port and a 5 A e-marked cable are specified here as 20 V / 5 A, so the input fuse is 5 A. The motor driver is rated 3 A continuous per channel. Simultaneous stall is a short peak, not a continuous rating. Four MG996R servos stalled together would be 10 A at 6.0 V, 60 W, which is outside the 6 A servo buck and would put the combined input estimate above 100 W. Do not treat four simultaneous stalls as a supported peak. Measure the rails before treating the budget as a limit.

## 5.1 V delivery

The Pi is fed through **J2, a USB-C receptacle, plus a short USB-C cable**.

A captive USB-C plug lead is harder to replace, puts cable strain on the board, and is awkward to place on a JLCPCB assembly. A receptacle is a normal SMD part, the cable can be swapped, and the Pi still sees a USB-C source.

J2 advertises 3 A with 10 kΩ Rp on CC1 and on CC2. Those resistors are not tied together. A plain Rp cannot advertise 5 A. The Pi 5 asks only for 5 V and, without a 5 A advertisement, caps USB peripherals at 600 mA. Bring-up needs either a PD source on this port or the Pi firmware override `usb_max_current_enable=1`. That override is a TODO, not a measured result.

## Protection choice

Each rail uses a fuse, not an eFuse.

An eFuse would add enable, fault, and current-limit parts on a board that is not yet placed. A fuse is one part, fails open, and matches the JLCPCB flow. The input fuse is 5 A, matching the port and cable. The 5.1 V fuse is 5 A. The 6.0 V motor fuse is marked 6 A slow-blow because two channels can exceed 5 A for a short stall. The servo fuse, F4, is also marked 6 A slow-blow: two MG996R stalls are 5.0 A, and the third TPS56637 is a 6 A part. Exact fuse MPNs, packages, and interrupt ratings are TODO. The footprints are 1812 placeholders.

## Design notes

Values come from the datasheets named in the table. Anything not checked against a datasheet or a measurement is marked TODO.

| Item | Value | Source |
| --- | --- | --- |
| CH224K 20 V request | CFG1 = GND, CFG2 = VDD, CFG3 = GND | WCH CH224DS1 V2.1, section 6.2, figure "I/O level config 20 V". CH224K table is 0 1 0 = 20 V. Do not use the CH224A/Q table, where 0 1 1 = 20 V. |
| CH224K VDD | 1 kΩ from VBUS, 1 µF to GND | CH224DS1 section 6.2 and table 4-2. The 1 kΩ sees most of the 20 V drop. Use a 1206 resistor. Dissipation at 20 V is TODO to confirm against the resistor rating. |
| CH224K VBUS pin | 10 kΩ series from connector VBUS | CH224DS1 table 4-2: VBUS pin needs a series resistor. Absolute maximum on that pin is 13.5 V, section 8.1.3. |
| CH224K CC, DP, DM | Direct to J1 | CH224DS1 section 6.2. |
| CH224K CFG2/CFG3 | No internal pull-up on CH224K | CH224DS1 section 7.1. CFG2 is tied to VDD. CFG3 and CFG1 are tied to GND. |
| Input TVS | SMAJ22A from the fused VBUS to GND | 20 V operating rail. SMAJ22A stand-off is 22 V. Clamp voltage versus the TPS56637 32 V VIN absolute maximum is TODO. A lower-clamp TVS may be required before fab. |
| Reverse protection | P-FET, drain to the input, source to the load, gate pulled to GND, 12 V gate-source zener | High-side reverse block. FET and zener MPNs, and the 30 V rating, are TODO. |
| Inrush | 100 µF bulk plus ceramics. No NTC. | An NTC sized for 5 A drops too much in steady state. Inrush into the bulk capacitor is TODO to measure. |
| Input fuse | 5 A | Matches the specified 20 V / 5 A port and cable. MPN TODO. |
| Shunt | 10 mΩ, high side, after the reverse FET | INA226 SBOS547C. Full-scale shunt voltage is ±81.92 mV, so 10 mΩ is about 8.2 A. Kelvin connection: section 8.4.1. |
| INA226 address | A1 = GND, A0 = GND, address 0x40 | SBOS547C table 6-2. |
| INA226 supply | Pi 3V3, 0.1 µF bypass | SBOS547C recommended operating conditions, VS 2.7 V to 5.5 V. Bypass shown in the block diagram. |
| INA226 input filter | 10 Ω series, 0.1 µF differential | SBOS547C section 6, figure 6-3. The datasheet says the filter is only needed for specific sampling-rate harmonics. It is fitted anyway. |
| INA226 I2C | SDA/SCL to Pi GPIO2/GPIO3. No extra pull-ups. | Pi 5 I2C1 already has pull-ups. Confirm the fitted value on the Pi before adding more. |
| INA226 Alert | 10 kΩ pull-up to 3V3, brought to J4 pin 6 | SBOS547C: Alert is open-drain and may float if unused. It is pulled up so the Pi can read it later. |
| TPS56637 input range | 4.5 V to 28 V recommended, VIN absolute maximum 32 V | TI SLVSEG1A sections 1 and 6. |
| 5.1 V feedback | R8 75.0 kΩ, R9 10.0 kΩ | SLVSEG1A equation 5, VOUT = 0.6 × (1 + R6/R7). 0.6 × 8.5 = 5.1 V. Table 4 lists 5 V as 73.2 kΩ / 10.0 kΩ, which is 4.99 V. 5.1 V is the unlisted-rail case, set by the equation with 1% resistors. |
| 6.0 V feedback | R14 90.0 kΩ, R15 10.0 kΩ | Same equation. 0.6 × 10 = 6.0 V. Table 4 note 1: unlisted rails use the inductor and capacitor row of the higher closest listed rail, which is 12 V. |
| 5.1 V inductor | 3.3 µH | SLVSEG1A table 4, 5 V row. Saturation and RMS current of the chosen part are TODO. The 5 V example in section 8.2.2 uses an inductor rated 10.5 A peak and 9.7 A RMS. |
| 6.0 V inductor | 5.6 µH | SLVSEG1A table 4, 12 V row, used because 6.0 V is unlisted. Part rating TODO. |
| Output capacitors | 3 × 22 µF 25 V per rail | Table 4 typical effective capacitance is 30 µF, minimum 20 µF at 5 V and 25 µF at 12 V. Effective capacitance after DC bias is TODO. The datasheet example uses two 22 µF parts to get 31.08 µF effective at 5 V. |
| Feed-forward | 100 pF in series with 20.0 kΩ, across the top feedback resistor | Table 4, C9 100 pF to 220 pF and R8 20 kΩ. The series pair is the only reading that leaves the DC setpoint unchanged. Confirm against figure 17 before layout. |
| Input capacitors per buck | 2 × 10 µF 35 V plus 0.1 µF | SLVSEG1A section 8.2.2.3. Voltage rating above the maximum input. |
| Bootstrap | 0.1 µF from BOOT to SW | SLVSEG1A pin table, BOOT. |
| MODE | Left open | SLVSEG1A pin table: floating, at least 500 kΩ, selects FCCM. |
| Soft-start | Internal 2 ms. No external capacitor. | SLVSEG1A section 7.3.3. |
| Current limit | Internal valley limit, 6.3 A / 7.5 A / 8.6 A. No resistor. | SLVSEG1A section 6.5 and section 7.3.5. |
| 5.1 V enable | 294 kΩ from VIN to EN, 23.2 kΩ from EN to GND | SLVSEG1A section 7.3.4, equations 2 to 4. Target start about 16 V and stop about 14 V, so the rail stays off during the 5 V PD default. With these E96 values the same equations give start about 15.8 V and stop about 13.8 V. EN at 28 V is about 2.2 V, below the 5.5 V recommended maximum. Bench-check the thresholds. |
| 6.0 V enable | GPIO17 through 1 kΩ, 10 kΩ pull-down on EN | EN has an internal pull-up of about 1 µA, section 6.5. 10 kΩ holds EN near 0 V when the GPIO is low or floating, so the motor rail defaults off. GPIO17 is header pin 11 and is unused by the PWM and I2C assignments. |
| Power-good LED | PG pulled to 3V3 through 2.2 kΩ. LED from the PG node to GND through 1 kΩ. | PG is open-drain and low when the rail is not good, pin table. The LED is on when PG is released. PG must not be pulled to the 6.0 V rail: EN, FB, and PG recommended maximum is 5.5 V, section 6.3. PG sink current is TODO. |
| Pi 3V3 | J4 pin 1 | INA226 and the PG LEDs run from the Pi, so telemetry stays off until the Pi is powered. |
| Servo rail | Third TPS56637, 6.0 V, from VIN_BUCK | A fused branch of the motor rail would lose servo power whenever GPIO17 holds the motor rail off, and motor stall current would share the servo copper. A dedicated buck keeps servo spikes off the Pi 5.1 V rail and keeps motor noise off the servos. The same TPS56637 symbol, footprint, and 6.0 V passive set are reused. A smaller buck was not chosen: two published 2.5 A stalls are already 5.0 A. |
| Servo rail voltage | 6.0 V, R25 90.0 kΩ, R26 10.0 kΩ | Same feedback equation as the motor rail. 6.0 V is inside the MG996R 4.8 V to 7.2 V range, and the cited stall current is the 6 V figure. |
| Servo rail enable | Same UVLO divider as the 5.1 V rail, R28 294 kΩ and R29 23.2 kΩ | The rail stays off during the 5 V PD default. It is not gated by GPIO17, so the turret can be powered while the motor rail is off. PWM stays off until GPIO27 pulls OE low. |
| Servo rail output | 5.6 µH, 3 × 22 µF, F4 6 A slow-blow | Same 6.0 V row as the motor rail. Inductor, capacitor, and fuse MPNs TODO. |
| Servo bulk | C33 1000 µF 10 V plus 0.1 µF at each header | Bulk sits on the fused servo rail at the headers. The 1000 µF value is a placeholder for the stall pulse, not a datasheet requirement. MPN, ripple rating, and can size TODO. |
| PCA9685 | `Driver_LED:PCA9685PW`, TSSOP-28 | NXP PCA9685 Rev. 4, 16 April 2015. KiCad 10 standard symbol and `Package_SO:TSSOP-28_4.4x9.7mm_P0.65mm`. LCSC C2678753, Extended. Stock was not rechecked for an order. |
| PCA9685 supply | Pi 3V3, C32 0.1 µF | Datasheet section 1: VDD 2.3 V to 5.5 V. Section 10 shows VDD at 2.5 V, 3.3 V, or 5.0 V. Section 11 FAQ question 2 leaves external decoupling to the designer. 0.1 µF is fitted. |
| PCA9685 address | A0 tied to 3V3, A1–A5 tied to GND, address 0x41 | Section 7.1.1: address pins have no internal pull-up and must be pulled high or low. The address byte is `1 A5 A4 A3 A2 A1 A0`, so A0 high is 0x41. INA226 stays at 0x40, SBOS547C table 6-2. |
| Addresses not used | 0x70, 0x00 | Section 7.1.2: LED All Call defaults to E0h, which is 0x70, and must not be the regular slave address. Section 7.1.1: software reset is 0000 0110. |
| PCA9685 I2C | SDA/SCL on the same Pi I2C1 bus as the INA226. No extra pull-ups. | Section 6.2. Pi 5 I2C1 already has pull-ups, same note as the INA226. |
| EXTCLK | Tied to GND | Section 6.2 note 2: ground this pin when the external clock is unused. |
| OE | 10 kΩ pull-up to 3V3, R32. J5 brings GPIO27 to OE. | Section 7.4: OE is active low. High turns the outputs off. Section 7.3.2: power-up OUTNE is 00, so OE high drives the outputs low. Section 10 note 2 shows the 10 kΩ pull-up. GPIO27 is header pin 13. It is not GPIO12/13/18/19, GPIO17, GPIO2/3, or the unnamed INA226 Alert pin. |
| Servo PWM | LED0 pan, LED1 tilt, LED2 and LED3 spare. 220 Ω series on each. LED4–LED15 no-connect. | Section 1 and section 7.7: outputs swing to VDD and are rated 25 mA. VDD is 3.3 V, so the PWM high level is 3.3 V. The MG996R sheet used for stall current does not specify the PWM high threshold. Bench-check the fitted servo. |
| Servo PWM rate | Firmware must set PRE_SCALE. Hardware does not. | Section 7.3.5: default PRE_SCALE 0x1E is 200 Hz. Equation 1 at 50 Hz and a 25 MHz oscillator gives PRE_SCALE 121. PRE_SCALE is writable only while SLEEP is set. |
| Servo headers | J6–J9, pin 1 GND, pin 2 servo 6 V, pin 3 PWM | Matches the usual hobby lead order: ground, supply, signal. Confirm against the fitted connector before the first plug. |
| DNP | Every physical part on the Turret sheet has the DNP attribute | KiCad 10 `kicad-cli sch export bom` leaves those parts out of the default BOM. With the section unpopulated, VIN_BUCK, I2C, and Pi 3V3 stay on the existing nets. The servo rail, OE header, and PCA9685 are absent, so the unpopulated rail does not feed the Pi rail or the motor rail. J4 stays the existing 1×06 header. |

## Sheets

| Sheet | File | Contents |
| --- | --- | --- |
| Top | `nomad-power-board.kicad_sch` | Hierarchy |
| USB-PD input | `usb-pd.kicad_sch` | J1, CH224K, fuse, TVS, reverse FET, bulk |
| Input monitor | `monitor.kicad_sch` | Shunt and INA226 |
| Rail 5V1 | `rail-5v1.kicad_sch` | 5.1 V buck, fuse, LED |
| Rail 6V0 | `rail-6v0.kicad_sch` | 6.0 V buck, GPIO enable, fuse, LED |
| Connectors | `connectors.kicad_sch` | J2, motor terminal, Pi header, mounting holes |
| Turret | `turret.kicad_sch` | Optional DNP servo buck, PCA9685, OE header, four servo headers |

The schematic is label-connected so it stays readable in a text diff. Rearrange it in KiCad before placement if the labels are hard to follow.

## Libraries

| Part | Symbol | Footprint | Origin |
| --- | --- | --- | --- |
| CH224K | `Interface_USB:CH224K` | `Package_SO:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm` | KiCad 10 standard library. The symbol uses pin 11 for the exposed pad, matching that footprint. |
| INA226 | `Sensor_Energy:INA226` | `Package_SO:TSSOP-10_3x3mm_P0.5mm` | KiCad 10 standard library. Confirm the ordered package is the DGS / VSSOP-10 before fab. |
| TPS56637 | `nomad_power:TPS56637` | `nomad_power:Texas_RPA0010A` | Drawn for this project. KiCad 10 has no TPS56637 symbol and no RPA0010A footprint. Pinout from SLVSEG1A section 5. Land pattern traced from TI drawing 4224047/A. Verify the footprint against that drawing before fabrication. The turret rail uses a third instance, U5, marked DNP. |
| PCA9685PW | `Driver_LED:PCA9685PW` | `Package_SO:TSSOP-28_4.4x9.7mm_P0.65mm` | KiCad 10 standard library. Marked DNP. |
| USB-C | `Connector:USB_C_Receptacle_USB2.0_16P` | `Connector_USB:USB_C_Receptacle_GCT_USB4085` | KiCad 10. The receptacle MPN is a placeholder. |
| Other passives, LED, fuse, TVS, test points, mounting holes | KiCad `Device`, `Connector`, `Mechanical` | KiCad footprints named on each symbol | Standard library. Several MPNs are still TODO. |

`sym-lib-table` and `fp-lib-table` point at the KiCad 10 libraries and at `lib/`.

## PCB

`nomad-power-board.kicad_pcb` is a 90 mm × 70 mm outline placeholder with four M3 holes. Circuit footprints are not placed.

Stack-up is 4 layers, about 1.6 mm:

| Layer | Role | Copper |
| --- | --- | --- |
| F.Cu | Components and power | 1 oz |
| In1.Cu | Ground | 0.5 oz placeholder |
| In2.Cu | Ground | 0.5 oz placeholder |
| B.Cu | Signals and power | 1 oz |

The dielectric thicknesses are a JLCPCB-like 1.6 mm placeholder. The exact JLCPCB stack-up code is TODO.

## Open the project on macOS

1. Install KiCad 10.0.x from [kicad.org](https://www.kicad.org/download/macos/).
2. Open `hardware/power-board/nomad-power-board.kicad_pro`.
3. If a library is missing, check Preferences → Manage Symbol Libraries and Manage Footprint Libraries. The project tables should list `nomad_power`.
4. Run Inspect → Electrical Rules Checker before editing.

## Review with kicad-cli

From the repository root, with KiCad 10 `kicad-cli` on the path:

```bash
kicad-cli sch erc --severity-all \
  --output /tmp/nomad-power-erc.rpt \
  hardware/power-board/nomad-power-board.kicad_sch

kicad-cli sch erc --severity-error --exit-code-violations \
  hardware/power-board/nomad-power-board.kicad_sch

kicad-cli sch export pdf \
  --output /tmp/nomad-power-board.pdf \
  hardware/power-board/nomad-power-board.kicad_sch

kicad-cli sch export svg \
  --output /tmp/nomad-power-svg \
  hardware/power-board/nomad-power-board.kicad_sch

kicad-cli pcb drc --severity-all \
  --output /tmp/nomad-power-drc.rpt \
  hardware/power-board/nomad-power-board.kicad_pcb
```

CI fails on ERC errors and on DRC errors. Warnings are uploaded and do not fail the job while the board is unplaced. Schematic parity is not checked until footprints are placed. After placement, add `--schematic-parity` to the DRC command.

## Buck layout

From TPS56637 SLVSEG1A section 10.1, applied to both rails:

1. Use the four-layer stack, with In1 and In2 as ground.
2. Keep the input hot loop small: input ceramic capacitors, VIN, and PGND.
3. Place at least two vias on VIN and on GND, close to the pins.
4. Place input and output capacitors close to the device, with enough vias.
5. Keep the SW copper short and wide. Do not run the switch current under the device.
6. Take feedback from the output capacitor, not from the inductor pad. Kelvin the feedback ground to AGND.
7. Keep the FB node small and away from SW.
8. Join AGND and PGND at one point, as the pin table requires.
9. Give the output-capacitor ground a wide path back to PGND.

Place the shunt Kelvin traces as a pair, away from SW. Place the CH224K close to J1, with the CC traces short.

## TODO

- Verify `Texas_RPA0010A` against TI drawing 4224047/A.
- Choose fuse, inductor, P-FET, zener, TVS, USB-C receptacle, and electrolytic MPNs. Check JLCPCB stock. CH224K, TPS56637, and INA226 are Extended parts; stock was not checked.
- Confirm output-capacitor effective capacitance at 5.1 V and 6.0 V.
- Confirm SMAJ22A clamp voltage against the 32 V VIN absolute maximum.
- Measure inrush, UVLO thresholds, rail voltages, and motor current.
- Decide the Pi 5 A USB current path: PD source on J2, or the firmware override.
- Set the JLCPCB stack-up code and confirm the 4-layer impedance is not required for this board.
- Place, route, and then enable schematic-parity DRC.
- Choose the servo-rail fuse, inductor, and 1000 µF capacitor MPNs. Check ripple current on that capacitor.
- Bench-check that the chosen servo accepts a 3.3 V PWM high level from the PCA9685.
- Set PCA9685 PRE_SCALE for the servo frame rate in firmware. Default is 200 Hz.
- Measure servo-rail voltage, stall current, and input current with two servos fitted.
- Treat four simultaneous servo stalls as outside this buck and the 100 W input estimate.
