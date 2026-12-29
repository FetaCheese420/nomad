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
  fuse1 --> tvs["TVS2200DRV"]
  tvs --> shunt["10 mOhm shunt"]
  shunt --> ina["INA226 0x40"]
  ina --> pi["Pi 5 I2C1 GPIO2/3"]
  shunt --> buck5["TPS56637 5.1 V"]
  shunt --> buck6["TPS56637 6.0 V"]
  buck5 --> fuse2["F2"]
  fuse2 --> j2["J2 USB-C receptacle"]
  j2 --> cable["Short USB-C cable"]
  cable --> pi5v["Pi 5 USB-C"]
  buck6 --> fuse3["F3"]
  fuse3 --> mshu["R37 10 mOhm, fitted"]
  mshu --> j3["J3 17.5 A terminal"]
  j3 --> mdd["MDD3A"]
  gpio["Pi GPIO17"] --> andg["74LVC1G11 AND"]
  estop["NC E-STOP J10"] --> andg
  wdt["TPS3431 watchdog"] --> andg
  hb["Pi GPIO23 heartbeat"] --> wdt
  andg --> buck6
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

The Anker 737 port and a 5 A e-marked cable are specified here as 20 V / 5 A, so the input fuse is 5 A. The owner confirmed that a 5 A e-marked cable is available. The motor driver is rated 3 A continuous per channel. Simultaneous stall is a short peak, not a continuous rating. Four MG996R servos stalled together would be 10 A at 6.0 V, 60 W, which is outside the 6 A servo buck and would put the combined input estimate above 100 W. Treat four simultaneous stalls as outside the supported peak. Measure the rails before treating the budget as a limit.

The watchdog, the AND gate, the Qwiic IMU breakout, both INA226 devices, and the two status LEDs run from Pi 3V3. Each status LED is about 2 mA. That current is small next to the Pi 5 A budget and is already inside the 5.1 V rail figure. The fitted motor-rail shunt R37 adds 10 mΩ in the 6.0 V path. At the published 4.6 A motor stall that is about 46 mV and 0.2 W, which stays inside the 6.0 V budget above. J3 is a Phoenix Contact MKDS 1,5/ 2-5,08 rated 17.5 A, above the 10 A motor-output requirement.

## 5.1 V delivery

The Pi is fed through **J2, a USB-C receptacle, plus a short USB-C cable**.

A captive USB-C plug lead is harder to replace, puts cable strain on the board, and is awkward to place on a JLCPCB assembly. A receptacle is a normal SMD part, the cable can be swapped, and the Pi still sees a USB-C source.

J2 advertises 3 A with 10 kΩ Rp on CC1 and on CC2. Those resistors are not tied together. A plain Rp cannot advertise 5 A. The Pi 5 asks only for 5 V and, without a 5 A advertisement, caps USB peripherals at 600 mA. Bring-up needs either a PD source on this port or the Pi firmware override `usb_max_current_enable=1`. That override is a TODO, not a measured result.

Never power the Pi from its own USB-C while this board is connected. J2 is the Pi supply. A second supply on the Pi USB-C port can back-feed J2 or fight the 5.1 V rail. This design does not add back-feed protection.

## Protection choice

Each rail uses a fuse, not an eFuse.

An eFuse would add enable, fault, and current-limit parts on a board that is not yet placed. A fuse is one part, fails open, and matches the JLCPCB flow. The input fuse is 5 A, matching the port and cable. The 5.1 V fuse is 5 A. The 6.0 V motor fuse is marked 6 A slow-blow because two channels can exceed 5 A for a short stall. The servo fuse, F4, is also marked 6 A slow-blow: two MG996R stalls are 5.0 A, and the third TPS56637 is a 6 A part. Exact fuse MPNs, packages, and interrupt ratings are TODO. The footprints are 1812 placeholders.

## Design notes

Values come from the datasheets named in the table. Anything not checked against a datasheet or a measurement is marked TODO.

| Item | Value | Source |
| --- | --- | --- |
| CH224K 20 V request | CFG1 = GND, CFG2 = VDD, CFG3 = GND | WCH CH224DS1 V2.1, section 6.2, figure "I/O level config 20 V". CH224K table is 0 1 0 = 20 V. Do not use the CH224A/Q table, where 0 1 1 = 20 V. |
| CH224K VDD | 1 kΩ from VBUS, C1 1 µF 16 V, 0603, to GND | CH224DS1 section 6.2 and table 4-2. C1 had no footprint; 0603 is the same passive size used elsewhere on this sheet. 16 V is above the CH224K VDD pin voltage in section 8.1.3. The 1 kΩ sees most of the 20 V drop. Use a 1206 resistor. Dissipation at 20 V is TODO to confirm against the resistor rating. |
| CH224K VBUS pin | 10 kΩ series from connector VBUS | CH224DS1 table 4-2: VBUS pin needs a series resistor. Absolute maximum on that pin is 13.5 V, section 8.1.3. |
| CH224K CC, DP, DM | CC1 and CC2 go to J1 and to U10. DP and DM stay direct to J1. | CH224DS1 section 6.2. U10 is a TPD2EUSB30, 0.7 pF typical, TI TPD2EUSB30 datasheet. |
| CH224K CFG2/CFG3 | No internal pull-up on CH224K | CH224DS1 section 7.1. CFG2 is tied to VDD. CFG3 and CFG1 are tied to GND. |
| CH224K PG | Pin 10, open-drain, active low. R41 10 kΩ pull-up to Pi 3V3. J4 pin 7 to Pi GPIO22, header pin 15. | CH224DS1 pin table: PG is open-drain and active low. The pull-up is Pi 3V3, which is the GPIO voltage. |
| PD 20 V OK LED | D6 green, R47 620 Ω, Q1 BSS84, R49 100 kΩ from PD_PG to the gate. | Lit when CH224K PG is low. See the status LED section. |
| Input TVS | U7 TVS2200DRV from fused VIN_20 to GND | TI SLVSED5C, revised August 2023. VRWM is 22 V, above the USB-PD 20 V ±5% maximum of 21 V. VCLAMP is 27.7 V typical at 24 A and 28.35 V maximum at 35 A, 125 °C, both below the TPS56637 VIN absolute maximum of 32 V, SLVSEG1A section 6.1. The part also carries IEC 61000-4-2 ESD ratings, so a separate 5.5 V ESD diode is not placed on the 20 V VBUS. SMAJ22A was rejected because its 35.5 V clamp is above 32 V. TVS1800 was rejected because its 18 V standoff is below 21 V. TVS2700 was rejected because its clamp is higher than TVS2200. |
| Reverse protection | Removed | A USB-C plug cannot be inserted reversed. The P-FET, its gate resistor, and the gate zener only added drop and heat at 5 A. VIN_20 is the fused rail. |
| CC and J2 ESD | U10 on J1 CC1/CC2, U11 on J2 CC1/CC2, U13 on J2 VBUS | TPD2EUSB30, VRWM 5.5 V, 0.7 pF typical, IEC 61000-4-2. J1 VBUS is the 20 V rail and uses TVS2200DRV. J2 VBUS is 5.1 V, so the 5.5 V array is appropriate there. |
| Inrush | 100 µF bulk plus ceramics. No NTC. | An NTC sized for 5 A drops too much in steady state. Inrush into the bulk capacitor is TODO to measure. |
| Input fuse | 5 A | Matches the specified 20 V / 5 A port and cable. MPN TODO. |
| Shunt | 10 mΩ, high side, on VIN_20 | INA226 SBOS547C. Full-scale shunt voltage is ±81.92 mV, so 10 mΩ is about 8.2 A. Kelvin connection: section 8.4.1. |
| INA226 address | A1 = GND, A0 = GND, address 0x40 | SBOS547C table 6-2. |
| INA226 supply | Pi 3V3, 0.1 µF bypass | SBOS547C recommended operating conditions, VS 2.7 V to 5.5 V. Bypass shown in the block diagram. |
| INA226 input filter | 10 Ω series, 0.1 µF differential | SBOS547C section 6, figure 6-3. The datasheet says the filter is only needed for specific sampling-rate harmonics. It is fitted anyway. |
| INA226 I2C | SDA/SCL to Pi GPIO2/GPIO3. No extra pull-ups. | Pi 5 I2C1 already has pull-ups. Confirm the fitted value on the Pi before adding more. |
| INA226 Alert | 10 kΩ pull-up to 3V3, J4 pin 6, wired to Pi GPIO24, header pin 18 | SBOS547C: Alert is open-drain. Mask/Enable can select Bus Voltage Under-Limit. Firmware can treat a falling edge on GPIO24 as a power-loss warning. That firmware is a follow-up. The header pin stays so a meter or a second input can still see Alert. |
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
| 6.0 V enable | MOTOR_EN from the safe-state AND, through 1 kΩ, with a 10 kΩ pull-down on EN | EN has an internal pull-up of about 1 µA, section 6.5. 10 kΩ holds EN near 0 V when MOTOR_EN is low or floating, so the motor rail defaults off. GPIO17 is only one input of the AND. |
| Motor safe-state | MOTOR_EN is high only when GPIO17, the normally closed E-STOP, and the watchdog output are all high | See the motor safe-state section. A fault or a missing heartbeat leaves the motor rail off. |
| Motor enable LED | D7 amber, R48 680 Ω, Q2 BSS138, R50 100 kΩ from EN_6V0 to the gate. | Lit only while EN_6V0 is high. See the status LED section. |
| Motor terminal | J3 Phoenix Contact MKDS 1,5/ 2-5,08, item 1715721 | Nominal current 17.5 A on the Phoenix Contact product data. CSA lists 10 A. The 17.5 A figure meets the 10 A requirement. Footprint `TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal`. |
| Motor-rail monitor | R37 10 mΩ fitted. U12 INA226 and its filter, bypass, and alert pull-up are DNP. Address 0x44. | SBOS547C table 6-2: A1 = VS, A0 = GND is 1000100, address 0x44. 0x40, 0x41, and 0x70 stay reserved. The shunt stays fitted so the motor path stays continuous when U12 is not placed. |
| Qwiic | J11 JST-SH 4-pin, 3.3 V, on I2C1 | Pin 1 GND, pin 2 3V3, pin 3 SDA, pin 4 SCL. Footprint `Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal`. The IMU address must avoid 0x40, 0x41, 0x44, and 0x70. |
| Power-good LED | PG pulled to 3V3 through 2.2 kΩ. LED from the PG node to GND through 1 kΩ. | PG is open-drain and low when the rail is not good, pin table. The LED is on when PG is released. PG must not be pulled to the 6.0 V rail: EN, FB, and PG recommended maximum is 5.5 V, section 6.3. PG sink current is TODO. |
| Pi 3V3 | J4 pin 1 | INA226, the rail PG LEDs, the two status LEDs, the watchdog, the AND gate, and the Qwiic connector run from the Pi, so those circuits stay off until the Pi is powered. |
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
| OE | 10 kΩ pull-up to 3V3, R32. J5 brings GPIO27 to OE. | Section 7.4: OE is active low. High turns the outputs off. Section 7.3.2: power-up OUTNE is 00, so OE high drives the outputs low. Section 10 note 2 shows the 10 kΩ pull-up. GPIO27 is header pin 13. It is separate from GPIO12/13/18/19, GPIO17, GPIO2/3, GPIO22, GPIO23, and GPIO24. |
| Servo PWM | LED0 pan, LED1 tilt, LED2 and LED3 spare. 220 Ω series on each. LED4–LED15 no-connect. | Section 1 and section 7.7: outputs swing to VDD and are rated 25 mA. VDD is 3.3 V, so the PWM high level is 3.3 V. The MG996R sheet used for stall current does not specify the PWM high threshold. Bench-check the fitted servo. |
| Servo PWM rate | Firmware must set PRE_SCALE. Hardware does not. | Section 7.3.5: default PRE_SCALE 0x1E is 200 Hz. Equation 1 at 50 Hz and a 25 MHz oscillator gives PRE_SCALE 121. PRE_SCALE is writable only while SLEEP is set. |
| Servo headers | J6–J9, pin 1 GND, pin 2 servo 6 V, pin 3 PWM | Matches the usual hobby lead order: ground, supply, signal. Confirm against the fitted connector before the first plug. |
| DNP | Every physical part on the Turret sheet has the DNP attribute | KiCad 10 `kicad-cli sch export bom` leaves those parts out of the default BOM. With the section unpopulated, VIN_BUCK, I2C, and Pi 3V3 stay on the existing nets. The servo rail, OE header, and PCA9685 are absent, so the unpopulated rail does not feed the Pi rail or the motor rail. J4 is the 1×08 Pi header. Pins 1 to 6 keep the earlier 3V3, GND, SDA, SCL, GPIO17, and Alert assignment. |

## Sheets

| Sheet | File | Contents |
| --- | --- | --- |
| Top | `nomad-power-board.kicad_sch` | Hierarchy |
| USB-PD input | `usb-pd.kicad_sch` | J1, CH224K, fuse, TVS2200DRV, CC ESD, PG pull-up, green PD 20 V OK LED, bulk |
| Input monitor | `monitor.kicad_sch` | Shunt and INA226 |
| Rail 5V1 | `rail-5v1.kicad_sch` | 5.1 V buck, fuse, LED |
| Rail 6V0 | `rail-6v0.kicad_sch` | 6.0 V buck, safe-state enable, amber motor-enable LED, fuse, LED, fitted motor shunt, DNP INA226 at 0x44 |
| Connectors | `connectors.kicad_sch` | J2, J2 ESD, motor terminal, Pi header, E-STOP header, Qwiic, mounting holes |
| Turret | `turret.kicad_sch` | Optional DNP servo buck, PCA9685, OE header, four servo headers |
| Motor safe-state | `safety.kicad_sch` | TPS3431 watchdog and 74LVC1G11 AND for the motor-rail enable |

The schematic is label-connected so it stays readable in a text diff. Rearrange it in KiCad before placement if the labels are hard to follow.

## Libraries

| Part | Symbol | Footprint | Origin |
| --- | --- | --- | --- |
| CH224K | `Interface_USB:CH224K` | `Package_SO:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm` | KiCad 10 standard library. The symbol uses pin 11 for the exposed pad, matching that footprint. |
| INA226 | `Sensor_Energy:INA226` | `Package_SO:TSSOP-10_3x3mm_P0.5mm` | KiCad 10 standard library. Confirm the ordered package is the DGS / VSSOP-10 before fab. |
| TPS56637 | `nomad_power:TPS56637` | `nomad_power:Texas_RPA0010A` | Drawn for this project. KiCad 10 has no TPS56637 symbol and no RPA0010A footprint. Pinout from SLVSEG1A section 5. Land pattern traced from TI drawing 4224047/A. Verify the footprint against that drawing before fabrication. The turret rail uses a third instance, U5, marked DNP. |
| PCA9685PW | `Driver_LED:PCA9685PW` | `Package_SO:TSSOP-28_4.4x9.7mm_P0.65mm` | KiCad 10 standard library. Marked DNP. |
| USB-C | `Connector:USB_C_Receptacle_USB2.0_16P` | `Connector_USB:USB_C_Receptacle_GCT_USB4085` | KiCad 10. The receptacle MPN is a placeholder. |
| TVS2200DRV | `Power_Protection:TVS2200DRV` | `Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm` | KiCad 10 standard library. Pins 1–3 and the exposed pad are GND. Pins 4–6 are IN. |
| TPS3431 | `nomad_power:TPS3431` | `Package_DFN_QFN:Texas_DRB0008A` | Drawn for this project from TI SNVSB66A pin functions. |
| 74LVC1G11 | `74xGxx:74LVC1G11` | `Package_TO_SOT_SMD:SOT-23-6` | KiCad 10 standard library. DBV package. |
| TPD2EUSB30 | `Power_Protection:TPD2EUSB30` | `Package_TO_SOT_SMD:Texas_DRT-3` | KiCad 10 standard library. |
| BSS84 | `Transistor_FET:BSS84` | `Package_TO_SOT_SMD:SOT-23` | KiCad 10 standard library. Nexperia BSS84, Rev. 06, 16 December 2008. |
| BSS138 | `Transistor_FET:BSS138` | `Package_TO_SOT_SMD:SOT-23` | KiCad 10 standard library. onsemi BSS138/D, April 2024, Rev. 7. |
| Other passives, LED, fuse, test points, mounting holes | KiCad `Device`, `Connector`, `Mechanical` | KiCad footprints named on each symbol | Standard library. Several MPNs are still TODO. |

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

Place the shunt Kelvin traces as a pair, away from SW. Place the CH224K close to J1, with the CC traces short. Place TVS2200DRV close to the fused input, with a short path to the ground plane.

## GPIO map

These assignments are for the power-board design. Phase 1 wiring does not use them yet.

| Function | Pi GPIO | Header pin | Board connection |
| --- | --- | --- | --- |
| I2C1 SDA / SCL | GPIO2 / GPIO3 | 3 / 5 | J4 pins 3 and 4, and J11 |
| Motor PWM | GPIO12, GPIO13, GPIO18, GPIO19 | 32, 33, 12, 35 | MDD3A, unchanged |
| Motor-rail enable request | GPIO17 | 11 | J4 pin 5. High is necessary, and the AND gate still has to agree. |
| Turret OE, if fitted | GPIO27 | 13 | J5 |
| CH224K PG, active low | GPIO22 | 15 | J4 pin 7 |
| Watchdog heartbeat | GPIO23 | 16 | J4 pin 8 |
| INA226 Alert, active low | GPIO24 | 18 | J4 pin 6 |

GPIO0 and GPIO1 stay free for the HAT ID EEPROM. GPIO14 and GPIO15 stay free for UART. GPIO4, GPIO5, GPIO6, GPIO16, GPIO20, GPIO21, GPIO25, and GPIO26 stay unused.

## Motor safe-state

The 6.0 V enable is high only when all three of these are high:

1. Pi GPIO17, brought in on J4 pin 5, with R42 10 kΩ to GND.
2. A normally closed E-STOP between J10 pin 1 (Pi 3V3) and J10 pin 2 (ESTOP_OK). R43 10 kΩ holds ESTOP_OK low if the switch opens or J10 is unplugged.
3. TPS3431 WDO, pulled up by R45 10 kΩ. WDO is open-drain and active low. A healthy watchdog leaves WDO released, so the pull-up makes this input high.

U9 is a 74LVC1G11, a single 3-input AND in SOT-23-6. TI SCES487J: VCC 1.65 V to 5.5 V, and VIH is 2.0 V at VCC 3.0 V to 3.6 V, so 3.3 V logic is valid. One gate is fewer parts than two 2-input AND gates, and it has defined thresholds. A diode AND would drop the high level. Discrete MOSFETs would add parts without a tighter guarantee. If Pi 3V3 is absent, U9 is unpowered and R17 still holds the buck enable low.

U8 is a TPS3431, TI SNVSB66A, revised October 2021. VDD is 1.8 V to 6.5 V, so Pi 3V3 is in range. EN and SET1 are tied to 3V3. CWD is left open. Section 6.6: with SET1 = 1 and CWD open, tWD is 1.36 s minimum, 1.60 s typical, and 1.84 s maximum. tRST is 170 ms to 230 ms. WDI needs a falling edge before tWD expires. The 200 ms factory option, CWD through 10 kΩ to VDD, is shorter than the 0.5 s software `cmd_vel` watchdog and was not selected. A capacitor-programmed timeout was not selected because the factory 1.6 s window already leaves margin above that software watchdog.

After power-up, WDO goes high after tRST even before the first heartbeat. The first falling edge must then arrive before tWD. If the heartbeat stops, figure 8-5 shows WDO staying asserted until valid falling edges resume. GPIO17 still defaults low, so the rail stays off until software asks for it.

Software that toggles GPIO23 is a follow-up. It is not in this change. Until that firmware runs, the watchdog drops MOTOR_EN after the timeout and the motor rail stays off. The heartbeat period must stay below 1.36 s. A 200 ms toggle is a reasonable starting period.

## Status LEDs

Two LEDs show board state without a meter. Both run from Pi 3V3, so both stay off until the Pi is powered. Colors are distinct: D6 is green for PD 20 V OK, and D7 is amber for motor enable. The rail PG LEDs stay the existing power-good indicators.

D6 is on the USB-PD sheet. CH224K PG is open-drain and active low, and CH224DS1 does not publish a PG sink current. Hanging the LED on PG would add an unpublished sink load and could lift the low level that GPIO22 reads through R41. Q1 is a BSS84. Its source is Pi 3V3, its drain feeds R47 and D6, and its gate sees PD_PG through R49 100 kΩ. PG low turns Q1 on. Gate leakage does not load R41. Nexperia BSS84 Rev. 06: VGS(th) is −0.8 V to −2.0 V at 1 mA, so 3.3 V of gate drive is past the threshold. R47 is 620 Ω. With a green forward voltage of about 2.1 V, LED current is about 1.9 mA. A direct LED from 3V3 to PG was rejected. A logic inverter was rejected because the P-FET already inverts the active-low PG and does not need its own supply pin.

D7 is on the 6.0 V sheet. It senses EN_6V0, the buck enable after R18 and R17, so it lights only when GPIO17, the E-STOP, and the watchdog have actually pulled that pin high. EN high is about 3.0 V through the 1 kΩ / 10 kΩ divider. A 2 mA LED on EN_6V0 would drop about 2 V across R18 and pull EN toward the TPS56637 rising threshold of 1.18 V to 1.26 V. Q2 is a BSS138. Its gate sees EN_6V0 through R50 100 kΩ, its source is GND, and its drain sinks D7. onsemi BSS138/D Rev. 7: VGS(th) is 0.8 V minimum, 1.3 V typical, and 1.5 V maximum at 1 mA, below the 3.0 V enable level. R48 is 680 Ω. With an amber forward voltage of about 2.0 V, LED current is about 1.9 mA. 2N7002 was rejected because its threshold maximum is commonly 2.5 V, which leaves less margin under 3.0 V. A gate-source resistor was not fitted: with the 100 kΩ series resistor it would divide the gate voltage, and a lower series resistor would load EN_6V0. R17 already holds EN_6V0 low when the rail is off.

## Power-loss warning

Program the input INA226 Mask/Enable register for Bus Voltage Under-Limit and set the Alert Limit below the normal 20 V bus, with margin above the buck UVLO. Alert is already pulled up. Wire J4 pin 6 to GPIO24 and treat a falling edge as a warning that input power is collapsing. That firmware is a follow-up. The limit value needs a bench measurement of the droop before the Pi browns out.

## Left off this board

This revision does not add a 3.3 V LDO, CAN, a 12 V rail, supercapacitor hold-up, or back-feed protection. Pi 3V3 already powers the logic on this board. Never power the Pi from its own USB-C while the board is connected.

## TODO

- Verify `Texas_RPA0010A` against TI drawing 4224047/A.
- Choose fuse, inductor, USB-C receptacle, TVS2200DRV, TPS3431, BSS84, BSS138, green and amber LED, and electrolytic MPNs. Check JLCPCB stock. CH224K, TPS56637, INA226, TVS2200, and TPS3431 stock was not checked.
- Bench-check D6 and D7 current and that GPIO22 still reads PG with D6 fitted.
- Confirm output-capacitor effective capacitance at 5.1 V and 6.0 V.
- Measure inrush, UVLO thresholds, rail voltages, motor current, and the TPS3431 timeout.
- Add firmware that toggles GPIO23 as the watchdog heartbeat.
- Add firmware that programs the INA226 bus undervoltage alert and handles GPIO24.
- Decide the Pi 5 A USB current path: PD source on J2, or the firmware override.
- Set the JLCPCB stack-up code and confirm the 4-layer impedance is not required for this board.
- Place, route, and then enable schematic-parity DRC.
- Choose the servo-rail fuse, inductor, and 1000 µF capacitor MPNs. Check ripple current on that capacitor.
- Bench-check that the chosen servo accepts a 3.3 V PWM high level from the PCA9685.
- Set PCA9685 PRE_SCALE for the servo frame rate in firmware. Default is 200 Hz.
- Measure servo-rail voltage, stall current, and input current with two servos fitted.
- Treat four simultaneous servo stalls as outside this buck and the 100 W input estimate.
