# NOMAD power board v1

KiCad 10 project for the complex USB-PD power board. This is v1. The simple carrier is v2, in [`hardware/power-board-v2/`](../power-board-v2/). It is a design, not a fabricated or commissioned board. Phase 1 wiring in the docs site stays in force until this board is built and measured.

An optional camera pan/tilt turret section lives on the `Turret` sheet. Every physical part on that sheet is marked DNP. The rest of the board is unchanged if none of those parts are fitted. The camera itself, a Pi Camera Module on the Pi 5 CSI port or a USB camera, does not connect to this board.

The owner places and routes in KiCad 10 on macOS. Review uses `kicad-cli`. Schematic edits go through pull requests.

## Block diagram

```mermaid
flowchart LR
  bank["Anker 737 USB-C 20 V"] --> j1["J1 USB4105 sink"]
  j1 --> tvs["TVS2200DRV at J1"]
  tvs --> fuse1["F1 7 A"]
  fuse1 --> pd["CH224A requests 20 V"]
  fuse1 --> efuse["TPS26631, gated by PD_PG"]
  efuse --> shunt["10 mOhm Kelvin shunt"]
  shunt --> ina["INA226 0x40"]
  ina --> pi["Pi 5 I2C1 GPIO2/3"]
  shunt --> buck5["TPS56637 5.1 V"]
  shunt --> buck6["TPS56637 6.0 V Eco-mode"]
  buck5 --> fuse2["F2 7 A"]
  fuse2 --> j2["J2 USB4105"]
  j2 --> cable["Short USB-C cable"]
  cable --> pi5v["Pi 5 USB-C"]
  buck6 --> mshu["R37 10 mOhm, fitted"]
  mshu --> j3["J3 17.5 A terminal"]
  j3 --> mdd["MDD3A"]
  gpio["Pi GPIO17"] --> andg["SN74LVC1G11 AND"]
  estop["NC E-STOP J10"] --> schmitt["1k, ESD, RC, SN74LVC1G17"]
  schmitt --> andg
  wdt["TPS3431 watchdog"] --> latch["SN74LVC1G74 latch"]
  hb["Pi GPIO23 heartbeat"] --> wdt
  rearm["Pi GPIO25 re-arm"] --> latch
  latch --> andg
  andg --> buck6
  pi3v3["Pi 3V3"] --> ina
  shunt --> buckS["TPS56637 servo 6.0 V, DNP"]
  buckS --> servoSw["TPS26631 servo switch, DNP"]
  servoSw --> servos["J6-J9 servo headers, DNP"]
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

The Anker 737 port and a 5 A e-marked cable are specified here as 20 V / 5 A. F1 and F2 are Littelfuse 0451007.NRL, 7 A, 125 V DC, very fast-acting, melting I²t 10.32 A²s. A 7 A rating leaves margin above the 5 A Pi rail and the 4.6 A turret-peak input after the usual fuse derating. The TPS56637 overload limit is 6.3 A to 8.6 A and then hiccups, so a downstream fuse cannot coordinate with that limit. F3 and F4 are removed. The motor driver is rated 3 A continuous per channel. Simultaneous stall is a short peak, not a continuous rating. Four MG996R servos stalled together would be 10 A at 6.0 V, 60 W, which is outside the 6 A servo buck and would put the combined input estimate above 100 W. Treat four simultaneous stalls as outside the supported peak. Measure the rails before treating the budget as a limit.

The watchdog, the latch, the AND gate, the Qwiic IMU breakout, both INA226 devices, and the status LEDs run from Pi 3V3. Each status LED is about 2 mA. That current is small next to the Pi 5 A budget and is already inside the 5.1 V rail figure. The fitted motor-rail shunt R37 adds 10 mΩ in the 6.0 V path. At the published 4.6 A motor stall that is about 46 mV and 0.2 W, which stays inside the 6.0 V budget above. J3 is a Phoenix Contact MKDS 1,5/ 2-5,08 rated 17.5 A, above the 10 A motor-output requirement. The input eFuse current limit is about 5.6 A, set by 3.24 kΩ. That limit is above the 4.6 A turret-peak estimate and below the 7 A fuse.

## 5.1 V delivery

The Pi is fed through **J2, a USB-C receptacle, plus a short USB-C cable**.

A captive USB-C plug lead is harder to replace, puts cable strain on the board, and is awkward to place on a JLCPCB assembly. A receptacle is a normal SMD part, the cable can be swapped, and the Pi still sees a USB-C source.

J2 advertises 3 A with 10 kΩ Rp on CC1 and on CC2. Those resistors are not tied together. A plain Rp cannot advertise 5 A. The Pi 5 asks only for 5 V and, without a 5 A advertisement, caps USB peripherals at 600 mA. Bring-up needs either a PD source on this port or the Pi firmware override `usb_max_current_enable=1`. That override is a TODO, not a measured result.

Never power the Pi from its own USB-C while this board is connected. J2 is the Pi supply. A second supply on the Pi USB-C port can back-feed J2 or fight the 5.1 V rail. This design does not add back-feed protection.

## Protection choice

J1 VBUS sees TVS2200DRV at the connector, then F1, then CH224A and the TPS26631 eFuse. Capacitance on the connector side of the eFuse is C1 1 µF, C43 2.2 µF, and C44 100 nF, under the USB-PD 10 µF attach limit. The 100 µF bulk and the buck input capacitors sit behind the eFuse, which limits inrush. USB-PD allows capacitance above `cSnkBulk` and `cSnkBulkPd` when a current-limited switch isolates it.

TPS25947 was not used on VBUS. Its absolute maximum is 28 V, and TVS2200 can clamp at 28.35 V. TPS26631 is rated 4.5 V to 60 V, with a 67 V absolute maximum. UVLO and OVP are tied to GND, so the factory thresholds apply: UVLO rises at 15.46 V typical, and OVP is about 34.3 V. A 5 V attach therefore cannot pass the eFuse. SHDN is held off until CH224A PG is low. Pi 3V3 does not exist until the 5.1 V buck runs, so the eFuse gate is a local 3.3 V shunt from the fused input: 1.5 kΩ and a BZX84C3V3. An SN74LVC1G04 inverts PD_PG into SHDN.

F2 remains on the 5.1 V rail. The motor rail and the servo rail rely on the TPS56637 current limit, UVP, and thermal shutdown. A 6 A slow-blow fuse after those bucks would not open before the converter hiccups.

## Design notes

Values come from the datasheets named in the table. Anything not checked against a datasheet or a measurement is marked TODO.

| Item | Value | Source |
| --- | --- | --- |
| CH224A 20 V request | CFG1 = GND, CFG2 and CFG3 left open | WCH CH224DS1 V2.1, section 5.2 and table 5-2. CH224A 20 V is CFG 0 1 1. CFG2 and CFG3 have internal pull-ups, so they may float when CFG1 is grounded. The CH224K strap 0 1 0 is 28 V on CH224A and is not used. |
| CH224A VHV | Pin 1 tied to fused VIN_PD, C1 1 µF 50 V to GND. R1 is removed. | CH224DS1 section 4 and section 7.1: VHV is the supply, rated 32 V, and needs 1 µF. A CH224K would still need a 1 kΩ VDD dropper, and that resistor exceeds a 0.25 W 1206 at 20 V. CH224A is the pin-compatible replacement, so the dropper is not fitted. |
| CH224A VBUS pin | Pin 8 shorted to VHV | CH224DS1 table 4-1: the VBUS pin must be shorted to VHV. VBUS absolute maximum is 32 V. |
| CH224A CC, DP, DM | CC1 and CC2 go to J1 and to U10. J1 DP and DM are left open, and CH224A DP and DM are left open. | USB-PD uses CC. CH224A DP, DM, and CFG1 absolute maximum is 3.8 V, so the data pins are not brought out to the connector. |
| CH224A PG | Pin 10, open-drain, active low. R41 4.7 kΩ pull-up to the local 3V3_PD rail. J4 pin 7 to Pi GPIO22, header pin 15. | PG must be valid before Pi 3V3 exists, because the eFuse is gated by PG. 4.7 kΩ also keeps the GPIO divider inside range against the RP1 boot pull-down. |
| PD 20 V OK LED | D6 yellow-green, Vf about 2.1 V, R47 620 Ω, Q1 AO3401A, R49 100 kΩ from PD_PG to the gate. | Lit when CH224A PG is low. See the status LED section. |
| Input TVS | U7 TVS2200DRV from J1 VBUS to GND, ahead of F1 | TI SLVSED5C. VRWM is 22 V, above the USB-PD 20 V ±5% maximum of 21 V. VCLAMP is 27.2 V typical and 27.7 V maximum at 24 A, and 28.35 V maximum at 35 A, 125 °C. That clamp is below the TPS56637 VIN absolute maximum of 32 V and above the 28 V recommended maximum. TVS2200 is kept because SMAJ22A clamps higher. The recommended-maximum excursion is accepted and should be checked on the bench. |
| J2 VBUS TVS | U13 TVS0500DRV on J2 VBUS, plus U11 TPD2EUSB30 on the CC pins | TVS0500 is a 5 V power TVS, VRWM 5 V, clamp about 9.2 V. TPD2EUSB30 is a data-line array and is not the power clamp. |
| Inrush | TPS26631 dVdT capacitor 47 nF, current limit about 5.6 A | TI SLVSE94G. RILIM must be 3 kΩ to 30 kΩ. The table gives 4.5 A at 4.02 kΩ and 6 A at 3 kΩ, so 3.24 kΩ is about 5.6 A. |
| Input fuse | F1 Littelfuse 0451007.NRL, 7 A, 125 V DC | 451 series datasheet. Interrupt rating 50 A at 125 V DC and 400 A at 32 V DC. |
| Shunt | R5 and R37 are `Device:R_Shunt`, 10 mΩ WSK2512 | Power enters pins 1 and 4. Kelvin sense leaves pins 2 and 3. A 2-pin symbol on that footprint shorts one termination. |
| INA226 address | A1 = GND, A0 = GND, address 0x40 | SBOS547C table 6-2. |
| INA226 supply | Pi 3V3, 0.1 µF bypass | SBOS547C recommended operating conditions, VS 2.7 V to 5.5 V. Bypass shown in the block diagram. |
| INA226 input filter | 10 Ω series, 0.1 µF differential | SBOS547C section 6, figure 6-3. The datasheet says the filter is only needed for specific sampling-rate harmonics. It is fitted anyway. |
| INA226 I2C | SDA/SCL to Pi GPIO2/GPIO3. No extra pull-ups. | Pi 5 I2C1 already has pull-ups. Confirm the fitted value on the Pi before adding more. |
| INA226 Alert | 10 kΩ pull-up to 3V3, J4 pin 6, wired to Pi GPIO24, header pin 18 | SBOS547C: Alert is open-drain. Mask/Enable can select Bus Voltage Under-Limit. Firmware can treat a falling edge on GPIO24 as a power-loss warning. That firmware is a follow-up. The header pin stays so a meter or a second input can still see Alert. |
| TPS56637 input range | 4.5 V to 28 V recommended, VIN absolute maximum 32 V | TI SLVSEG1A sections 1 and 6. |
| 5.1 V feedback | R8 75.0 kΩ, R9 10.0 kΩ | SLVSEG1A equation 5, VOUT = 0.6 × (1 + R6/R7). 0.6 × 8.5 = 5.1 V. Table 4 lists 5 V as 73.2 kΩ / 10.0 kΩ, which is 4.99 V. 5.1 V is the unlisted-rail case, set by the equation with 1% resistors. |
| 6.0 V feedback | R14 90.9 kΩ, R15 10.0 kΩ | Same equation. 90.9 kΩ is the E96 value. 0.6 × (1 + 90.9/10.0) = 6.054 V. Table 4 note 1: unlisted rails use the inductor and capacitor row of the higher closest listed rail, which is 12 V. Cout stays within the Table 4 maximum of 100 µF effective. |
| 5.1 V inductor | 3.3 µH | SLVSEG1A table 4, 5 V row. Saturation and RMS current of the chosen part are TODO. The 5 V example in section 8.2.2 uses an inductor rated 10.5 A peak and 9.7 A RMS. |
| 6.0 V inductor | 5.6 µH | SLVSEG1A table 4, 12 V row, used because 6.0 V is unlisted. Part rating TODO. |
| Output capacitors | 3 × 22 µF 25 V per rail | Table 4 typical effective capacitance is 30 µF, minimum 20 µF at 5 V and 25 µF at 12 V. Effective capacitance after DC bias is TODO. The datasheet example uses two 22 µF parts to get 31.08 µF effective at 5 V. |
| Feed-forward | 100 pF in series with 20.0 kΩ, across the top feedback resistor | Table 4, C9 100 pF to 220 pF and R8 20 kΩ. The series pair is the only reading that leaves the DC setpoint unchanged. Confirm against figure 17 before layout. |
| Input capacitors per buck | 2 × 10 µF 35 V plus 0.1 µF | SLVSEG1A section 8.2.2.3. Voltage rating above the maximum input. |
| Bootstrap | 0.1 µF from BOOT to SW | SLVSEG1A pin table, BOOT. |
| MODE | U4 and U5 tied to GND. U3 left open. | SLVSEG1A: MODE to GND, at or below 10 kΩ, selects Eco-mode and blocks reverse inductor current. Floating selects FCCM. The motor and servo rails use Eco-mode so regen is not pushed back onto VIN_20. The 5.1 V rail stays in FCCM. D8 SMAJ7.0A clamps +6V0 at J3. VRWM is 7.0 V. |
| Soft-start | Internal 2 ms. No external capacitor. | SLVSEG1A section 7.3.3. |
| Current limit | Internal valley limit, 6.3 A / 7.5 A / 8.6 A. No resistor. | SLVSEG1A section 6.5 and section 7.3.5. |
| 5.1 V enable | 294 kΩ from VIN to EN, 23.2 kΩ from EN to GND | SLVSEG1A section 7.3.4, equations 2 to 4. Target start about 16 V and stop about 14 V, so the rail stays off during the 5 V PD default. With these E96 values the same equations give start about 15.8 V and stop about 13.8 V. EN at 28 V is about 2.2 V, below the 5.5 V recommended maximum. Bench-check the thresholds. |
| 6.0 V enable | MOTOR_EN from the safe-state AND, through 1 kΩ, with two 20 kΩ pull-downs on EN | EN has an internal pull-up of about 1 µA, section 6.5. The parallel pull-downs hold EN near 0 V when MOTOR_EN is low or floating, and one open resistor does not float EN high. GPIO17 is only one input of the AND. |
| Motor safe-state | MOTOR_EN is high only when GPIO17, the debounced E-STOP, and the latched watchdog output are all high | See the motor safe-state section. A watchdog timeout holds the motor rail off until GPIO25 re-arms the latch. |
| Motor enable LED | D7 amber, R48 680 Ω, Q2 BSS138, R50 100 kΩ from EN_6V0 to the gate. | Lit only while EN_6V0 is high. See the status LED section. |
| Motor terminal | J3 Phoenix Contact MKDS 1,5/ 2-5,08, item 1715721 | Nominal current 17.5 A on the Phoenix Contact product data. CSA lists 10 A. The 17.5 A figure meets the 10 A requirement. Footprint `TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal`. |
| Motor-rail monitor | R37 10 mΩ fitted. U12 INA226 and its filter, bypass, and alert pull-up are DNP. Address 0x44. | SBOS547C table 6-2: A1 = VS, A0 = GND is 1000100, address 0x44. 0x40, 0x41, and 0x70 stay reserved. The shunt stays fitted so the motor path stays continuous when U12 is not placed. |
| Qwiic | J11 JST-SH 4-pin with mounting pads, 3.3 V, on I2C1 | Pin 1 GND, pin 2 3V3, pin 3 SDA, pin 4 SCL, MP to GND. Symbol `Connector_Generic_MountingPin:Conn_01x04_MountingPin`. Footprint `Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal`. The IMU address must avoid 0x40, 0x41, 0x44, and 0x70. Disable pull-ups on any Qwiic breakout. Pi 5 I2C1 already has 1.8 kΩ pull-ups, and a second 2.2 kΩ pull-up can push INA226 sink current over 3 mA. |
| Power-good LED | PG pulled to 3V3 through 100 kΩ. A BSS138, gated through 100 kΩ, sinks the LED through 680 Ω. | SLVSEG1A recommends a 100 kΩ PG pull-up. PG sink current is 1.5 mA typical. The LED current is about 2 mA and does not load PG. |
| Pi 3V3 | J4 pin 1 | INA226, the rail PG LEDs, the status LEDs, the watchdog, the latch, the AND gate, and the Qwiic connector run from the Pi, so those circuits stay off until the Pi is powered. J4 is a keyed JST-XH 10-pin. Pin 10 is GND. |
| Servo rail | Third TPS56637, 6.0 V, from VIN_BUCK | A fused branch of the motor rail would lose servo power whenever GPIO17 holds the motor rail off, and motor stall current would share the servo copper. A dedicated buck keeps servo spikes off the Pi 5.1 V rail and keeps motor noise off the servos. The same TPS56637 symbol, footprint, and 6.0 V passive set are reused. A smaller buck was not chosen: two published 2.5 A stalls are already 5.0 A. |
| Servo rail voltage | 6.0 V, R25 90.9 kΩ, R26 10.0 kΩ | Same feedback equation as the motor rail. 6.0 V is inside the MG996R 4.8 V to 7.2 V range, and the cited stall current is the 6 V figure. |
| Servo rail enable | UVLO divider R28 294 kΩ and R29 23.2 kΩ, ANDed with Pi 3V3 by U19 | The rail stays off during the 5 V PD default, and it stays off until Pi 3V3 is present. It is not gated by GPIO17, so the turret can be powered while the motor rail is off. |
| Servo rail output | 5.6 µH and 3 × 22 µF on the buck. No series fuse. | U5 Cout stays inside the TPS56637 Table 4 window of 25 µF to 100 µF effective. |
| Servo bulk | C33 1000 µF 25 V behind U18, a TPS26631 gated by Pi 3V3 | The bulk is not on the buck output. U18 uses the same 3.24 kΩ current limit and 47 nF dVdT capacitor as the input eFuse. The 25 V rating is above the 6 V rail. U18 UVLO is tied to SERVO_RAW. Tying UVLO to GND would select the factory 15.46 V threshold, and the 6 V rail would never pass. SLVSE94G section 8.3.3: connect UVLO to IN_SYS when UVLO is not used. |
| PCA9685 | `Driver_LED:PCA9685PW`, TSSOP-28 | NXP PCA9685 Rev. 4, 16 April 2015. KiCad 10 standard symbol and `Package_SO:TSSOP-28_4.4x9.7mm_P0.65mm`. LCSC C2678753, Extended. Stock was not rechecked for an order. |
| PCA9685 supply | Pi 3V3, C32 100 nF and C50 1 µF | Datasheet section 1: VDD 2.3 V to 5.5 V. Section 11 FAQ question 2 leaves external decoupling to the designer. 1 µF is added beside the 100 nF. |
| PCA9685 address | A0 tied to 3V3, A1–A5 tied to GND, address 0x41 | Section 7.1.1: address pins have no internal pull-up and must be pulled high or low. The address byte is `1 A5 A4 A3 A2 A1 A0`, so A0 high is 0x41. INA226 stays at 0x40, SBOS547C table 6-2. |
| Addresses not used | 0x70, 0x00 | Section 7.1.2: LED All Call defaults to E0h, which is 0x70, and must not be the regular slave address. Section 7.1.1: software reset is 0000 0110. |
| PCA9685 I2C | SDA/SCL on the same Pi I2C1 bus as the INA226. No extra pull-ups. | Section 6.2. Pi 5 I2C1 already has pull-ups, same note as the INA226. |
| EXTCLK | Tied to GND | Section 6.2 note 2: ground this pin when the external clock is unused. |
| OE | 10 kΩ pull-up to 3V3, R32. J5 brings GPIO27 to OE. | Section 7.4: OE is active low. High turns the outputs off. Section 7.3.2: power-up OUTNE is 00, so OE high drives the outputs low. Firmware must set OUTNE to high-impedance before it drives OE low. That firmware is a follow-up. Do not plug servos in until it exists. GPIO27 is header pin 13. |
| Servo PWM | LED0 pan, LED1 tilt, LED2 and LED3 spare. 330 Ω series and 10 kΩ pull-down on each. LED4–LED15 no-connect. | 330 Ω limits a short to about 10 mA, inside the PCA9685 source rating. The pull-down holds the servo input low while the output is high-impedance. VDD is 3.3 V, so the PWM high level is 3.3 V. Bench-check the fitted servo. |
| Servo PWM rate | Firmware must set PRE_SCALE. Hardware does not. | Section 7.3.5: default PRE_SCALE 0x1E is 200 Hz. Equation 1 at 50 Hz and a 25 MHz oscillator gives PRE_SCALE 121. PRE_SCALE is writable only while SLEEP is set. |
| Servo headers | J6–J9, pin 1 GND, pin 2 servo 6 V, pin 3 PWM | Matches the usual hobby lead order: ground, supply, signal. Confirm against the fitted connector before the first plug. |
| DNP | Every physical part on the Turret sheet has the DNP attribute | KiCad 10 `kicad-cli sch export bom` leaves those parts out of the default BOM. With the section unpopulated, VIN_BUCK, I2C, and Pi 3V3 stay on the existing nets. The servo rail, OE header, and PCA9685 are absent, so the unpopulated rail does not feed the Pi rail or the motor rail. J4 is a keyed JST-XH 10-pin. Pins 1 to 8 keep 3V3, GND, SDA, SCL, GPIO17, Alert, PD_PG, and the watchdog heartbeat. Pin 9 is the watchdog re-arm. Pin 10 is GND. |

## Sheets

| Sheet | File | Contents |
| --- | --- | --- |
| Top | `nomad-power-board.kicad_sch` | Hierarchy |
| USB-PD input | `usb-pd.kicad_sch` | J1, TVS2200DRV, F1, CH224A, PD_PG-gated TPS26631, CC ESD, yellow-green PD LED, bulk |
| Input monitor | `monitor.kicad_sch` | Kelvin shunt and INA226 |
| Rail 5V1 | `rail-5v1.kicad_sch` | 5.1 V buck, F2, LED |
| Rail 6V0 | `rail-6v0.kicad_sch` | 6.0 V buck in Eco-mode, safe-state enable, amber motor-enable LED, SMAJ7.0A, fitted motor shunt, DNP INA226 at 0x44 |
| Connectors | `connectors.kicad_sch` | J2, TVS0500, motor terminal, keyed Pi connector, keyed E-STOP, Qwiic, mounting holes |
| Turret | `turret.kicad_sch` | Optional DNP servo buck, current-limited servo bulk switch, PCA9685, OE header, four servo headers |
| Motor safe-state | `safety.kicad_sch` | TPS3431 watchdog, SN74LVC1G74 latch, E-STOP Schmitt buffer, and SN74LVC1G11 AND |

The schematic is label-connected so it stays readable in a text diff. Rearrange it in KiCad before placement if the labels are hard to follow.

## Libraries

| Part | Symbol | Footprint | Origin |
| --- | --- | --- | --- |
| CH224A | `nomad_power:CH224A` | `Package_SO:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm` | Drawn for this project from CH224DS1. The package matches CH224K. |
| INA226 | `Sensor_Energy:INA226` | `nomad_power:VSSOP-10_3x3mm_P0.5mm` | TI DGS / VSSOP-10 land pattern. Order INA226AIDGSR. |
| TPS56637 | `nomad_power:TPS56637` | `nomad_power:Texas_RPA0010A` | Pinout from SLVSEG1A section 5. Land pattern follows TI drawing 4224047/A, including the split paste on pads 6 and 9. |
| PCA9685PW | `Driver_LED:PCA9685PW` | `Package_SO:TSSOP-28_4.4x9.7mm_P0.65mm` | KiCad 10 standard library. Marked DNP. |
| USB-C | `Connector:USB_C_Receptacle_USB2.0_16P` | `Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal` | GCT USB4105, SMD, 5 A VBUS. |
| TVS2200DRV | `Power_Protection:TVS2200DRV` | `Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm` | KiCad 10 standard library. Pins 1–3 and the exposed pad are GND. Pins 4–6 are IN. |
| TVS0500DRV | `Power_Protection:TVS0500DRV` | `Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm` | KiCad 10 standard library. |
| TPS26631 | `Power_Management:TPS26631RGE` | `Package_DFN_QFN:Texas_RGE0024H_VQFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm_ThermalVias` | KiCad 10 standard library. |
| TPS3431 | `nomad_power:TPS3431` | `Package_DFN_QFN:Texas_DRB0008A` | Drawn for this project from TI SNVSB66A pin functions. |
| SN74LVC1G11 | `74xGxx:74LVC1G11` | `Package_TO_SOT_SMD:SOT-23-6` | Order SN74LVC1G11DBVR. The TI DBV package is SOT-23-6. |
| SN74LVC1G74 | `nomad_power:SN74LVC1G74` | `Package_SO:VSSOP-8_2.3x2mm_P0.5mm` | DCU package. CLK 1, D 2, Q 3, GND 4, /Q 5, CLR 6, PRE 7, VCC 8. |
| SN74LVC1G17 | `74xGxx:74LVC1G17` | `Package_TO_SOT_SMD:SOT-23-5` | Order SN74LVC1G17DBVR. |
| TPD2EUSB30 | `Power_Protection:TPD2EUSB30` | `Package_TO_SOT_SMD:Texas_DRT-3` | KiCad 10 standard library. Order the non-A part. |
| AO3401A | `Transistor_FET:AO3401A` | `Package_TO_SOT_SMD:SOT-23` | Replaces BSS84. RDS(on) is specified at VGS = −2.5 V. |
| BSS138 | `Transistor_FET:BSS138` | `Package_TO_SOT_SMD:SOT-23` | KiCad 10 standard library. onsemi BSS138/D, April 2024, Rev. 7. |
| Other passives, LED, fuse, test points, mounting holes | KiCad `Device`, `Connector`, `Mechanical` | KiCad footprints named on each symbol | Standard library. |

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

CI fails on ERC errors and on DRC errors. Warnings are uploaded and do not fail the job while the board is unplaced. CI also runs `python3 scripts/check_kicad_footprints.py`, which fails when a symbol pin number is missing from the assigned footprint, or a footprint pad has no symbol pin. That check would have caught the 2-pin shunt symbol and the Qwiic symbol without mounting pins. Schematic parity is not checked yet: the PCB has no placed footprints, so `--schematic-parity` would only report the unplaced design. After placement, add `--schematic-parity` to the DRC command.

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

Place the shunt Kelvin traces as a pair, away from SW. Place the CH224A close to J1, with the CC traces short. Place TVS2200DRV at J1, ahead of F1, with a short path to the ground plane. Join each buck AGND to PGND only at its net-tie.

## GPIO map

These assignments are for the power-board design. Phase 1 wiring does not use them yet.

| Function | Pi GPIO | Header pin | Board connection |
| --- | --- | --- | --- |
| I2C1 SDA / SCL | GPIO2 / GPIO3 | 3 / 5 | J4 pins 3 and 4, and J11 |
| Motor PWM | GPIO12, GPIO13, GPIO18, GPIO19 | 32, 33, 12, 35 | MDD3A, unchanged |
| Motor-rail enable request | GPIO17 | 11 | J4 pin 5. High is necessary, and the AND gate still has to agree. |
| Turret OE, if fitted | GPIO27 | 13 | J5 |
| CH224A PG, active low | GPIO22 | 15 | J4 pin 7 |
| Watchdog heartbeat | GPIO23 | 16 | J4 pin 8 |
| INA226 Alert, active low | GPIO24 | 18 | J4 pin 6 |
| Watchdog re-arm | GPIO25 | 22 | J4 pin 9. A rising edge sets the latch after the heartbeat is healthy. |

GPIO0 and GPIO1 stay free for the HAT ID EEPROM. GPIO14 and GPIO15 stay free for UART. GPIO4, GPIO5, GPIO6, GPIO16, GPIO20, GPIO21, and GPIO26 stay unused.

## Motor safe-state

The 6.0 V enable is high only when all three of these are high:

1. Pi GPIO17, brought in on J4 pin 5, with R42 10 kΩ to GND.
2. A normally closed E-STOP on keyed J10. Pin 1 is Pi 3V3 through R61 1 kΩ. Pin 2 is ESTOP_RAW. D10 PESD3V3L1BA clamps ESTOP_RAW. Its breakdown minimum is 5.8 V, above the Pi 3V3 maximum. The 1 A clamp is 8 V, above the SN74LVC1G17 input absolute maximum of 6.5 V, so R62 1 kΩ limits the current into the buffer clamp. R62 and C47 100 nF debounce the node, and U17 SN74LVC1G17 buffers it to ESTOP_OK. R43 10 kΩ holds ESTOP_RAW low if the switch opens or J10 is unplugged. A short from J10 pin 1 to pin 2 still looks closed. That residual fault is accepted.
3. U16 SN74LVC1G74 Q, named WDO_OK. The latch is cleared by LATCH_CLR and set by a rising edge on GPIO25.

U9 is an SN74LVC1G11DBVR, a single 3-input AND in SOT-23-6. TI SCES487J: VCC 1.65 V to 5.5 V, and VIH is 2.0 V at VCC 3.0 V to 3.6 V, so 3.3 V logic is valid. If Pi 3V3 is absent, U9 is unpowered and the EN pull-downs still hold the buck enable low.

U8 is a TPS3431, TI SNVSB66A, revised October 2021. VDD is 1.8 V to 6.5 V, so Pi 3V3 is in range. EN and SET1 are tied to 3V3. CWD is left open. Section 6.6: with SET1 = 1 and CWD open, tWD is 1.36 s minimum, 1.60 s typical, and 1.84 s maximum. tRST is 170 ms to 230 ms. WDI needs a falling edge before tWD expires. WDO is a non-latching reset pulse. When the heartbeat stops, WDO goes low for tRST and then releases high, and the cycle repeats. Figure 8-5 shows that pulse train. WDO does not stay low until the heartbeat resumes.

WDO and ENOUT are wire-ORed onto LATCH_CLR, with R45 10 kΩ to 3V3 and C48 100 nF to GND. At power-up the capacitor holds CLR low, so Q starts low and the motor rail stays off. A later WDO pulse clears Q again. Q stays low until GPIO25 clocks the latch. D is tied to 3V3, PRE is tied to 3V3, and the clock has a 10 kΩ pull-down. Firmware must pulse GPIO25; leaving it high does not re-arm a later timeout. Re-arm only after the heartbeat is running and WDO has released.

The heartbeat firmware, the GPIO25 re-arm pulse, and the PCA9685 OUTNE setup are follow-ups. They are not in this change. Until the heartbeat and re-arm firmware run, the motor rail stays off. The heartbeat period must stay below 1.36 s. A 200 ms toggle is a reasonable starting period.

A short from MOTOR_EN or the buck enable to 3V3 still turns the motor rail on. That single-point fault is documented and is not cut by a second series switch.

## Status LEDs

Two LEDs show board state without a meter. Both run from Pi 3V3, so both stay off until the Pi is powered. Colors are distinct: D6 is green for PD 20 V OK, and D7 is amber for motor enable. The rail PG LEDs stay the existing power-good indicators.

D6 is on the USB-PD sheet. CH224A PG is open-drain and active low. Hanging the LED on PG would load the net that also gates the eFuse. Q1 is an AO3401A. Its source is Pi 3V3, its drain feeds R47 and D6, and its gate sees PD_PG through R49 100 kΩ. The LED stays off until the Pi is powered. PD_PG itself is pulled up from the local 3V3_PD rail, so the eFuse gate does not wait for the Pi. PG low turns Q1 on. AO3401A specifies RDS(on) at VGS = −2.5 V. R47 is 620 Ω. With a yellow-green forward voltage of about 2.1 V, LED current is about 1.9 mA. Nexperia BSS84 is not used: that part is marked not for new designs, and its RDS(on) is specified at −10 V.

D7 is on the 6.0 V sheet. It senses EN_6V0, the buck enable after R18 and R17, so it lights only when GPIO17, the E-STOP, and the watchdog have actually pulled that pin high. EN high is about 3.0 V through the 1 kΩ / 10 kΩ divider. A 2 mA LED on EN_6V0 would drop about 2 V across R18 and pull EN toward the TPS56637 rising threshold of 1.18 V to 1.26 V. Q2 is a BSS138. Its gate sees EN_6V0 through R50 100 kΩ, its source is GND, and its drain sinks D7. onsemi BSS138/D Rev. 7: VGS(th) is 0.8 V minimum, 1.3 V typical, and 1.5 V maximum at 1 mA, below the 3.0 V enable level. R48 is 680 Ω. With an amber forward voltage of about 2.0 V, LED current is about 1.9 mA. 2N7002 was rejected because its threshold maximum is commonly 2.5 V, which leaves less margin under 3.0 V. A gate-source resistor was not fitted: with the 100 kΩ series resistor it would divide the gate voltage, and a lower series resistor would load EN_6V0. R17 already holds EN_6V0 low when the rail is off.

## Power-loss warning

Program the input INA226 Mask/Enable register for Bus Voltage Under-Limit and set the Alert Limit below the normal 20 V bus, with margin above the buck UVLO. Alert is already pulled up. Wire J4 pin 6 to GPIO24 and treat a falling edge as a warning that input power is collapsing. That firmware is a follow-up. The limit value needs a bench measurement of the droop before the Pi browns out.

## Left off this board

This revision does not add a 3.3 V LDO, CAN, a 12 V rail, supercapacitor hold-up, or back-feed protection. Pi 3V3 already powers the logic on this board. Never power the Pi from its own USB-C while the board is connected.

## TODO

- Check JLCPCB stock for CH224A, TPS26631, TPS56637, INA226AIDGSR, USB4105, and the selected passives.
- Bench-check D6 and D7 current and that GPIO22 still reads PG with D6 fitted.
- Confirm output-capacitor effective capacitance at 5.1 V and 6.0 V.
- Measure inrush, eFuse UVLO, rail voltages, motor current, and the TPS3431 timeout.
- Measure TVS2200 clamp against the TPS56637 28 V recommended maximum.
- Add firmware that toggles GPIO23 as the watchdog heartbeat.
- Add firmware that pulses GPIO25 to re-arm the watchdog latch after the heartbeat is healthy.
- Add firmware that sets PCA9685 OUTNE to high-impedance before driving OE low, and that sets PRE_SCALE for the servo frame rate.
- Add firmware that programs the INA226 bus undervoltage alert and handles GPIO24.
- Decide the Pi 5 A USB current path: PD source on J2, or the firmware override.
- Set the JLCPCB stack-up code and confirm the 4-layer impedance is not required for this board.
- Place, route, and then enable schematic-parity DRC.
- Bench-check that the chosen servo accepts a 3.3 V PWM high level from the PCA9685.
- Measure servo-rail voltage, stall current, and input current with two servos fitted.
- Treat four simultaneous servo stalls as outside this buck and the 100 W input estimate.
