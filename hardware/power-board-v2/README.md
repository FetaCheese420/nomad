# NOMAD power board v2

KiCad 10 project for a simple carrier board. It is a design, not a fabricated or commissioned board. Phase 1 wiring stays in force until a board is built and measured.

v1 is the complex integrated board in [`hardware/power-board/`](../power-board/). v2 is this carrier. Both stay in the repository. The owner places and routes v2 in KiCad 10. Circuit footprints are assigned on the schematic and left unplaced.

## What this board does

An Anker 737 power bank feeds a 5 A e-marked USB-C cable. A Lonely Binary CH224K trigger board, set to 20 V, wires into J1. The carrier fuses and clamps that input, measures it with one INA226 module, and powers two Pololu buck modules:

- D36V50F5 makes 5 V for the Raspberry Pi 5.
- D36V50F6 makes 6 V for a Cytron MDD3A and two DFRobot Devastator motors.

Pi GPIO17 enables the motor buck. The motor buck defaults off. A normally closed E-STOP physically opens the motor supply. There is no logic in that path.

Out of scope: turret, watchdog, latch, second INA226, eFuse, and discrete buck converters.

## Block diagram

```mermaid
flowchart LR
  bank["Anker 737"] --> cable["5 A e-marked cable"]
  cable --> trig["CH224K trigger, 20 V"]
  trig --> j1["J1"]
  j1 --> fuse["F1 7 A, 125 V DC"]
  fuse --> tvs["D1 1.5KE27A"]
  tvs --> ina["INA226 R010 module"]
  ina --> f5["D36V50F5"]
  ina --> f6["D36V50F6"]
  f5 --> pi["J5 Pi 5 V"]
  f6 --> estop["NC E-STOP on J6"]
  estop --> mot["J7 MDD3A"]
  gpio["Pi GPIO17"] --> en["R1 and R2"]
  en --> f6
```

## Carrier parts

About 24 items sit on or at the carrier. The trigger, the E-STOP switch, the Pi, the MDD3A, and the motors are off the board.

| Ref | Part | Footprint | Notes |
| --- | --- | --- | --- |
| J1 | Phoenix MKDS 1,5/2-5,08 | `TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal` | Pin 1 = 20 V from the trigger. Pin 2 = GND. The trigger has no documented carrier footprint, so it wires to this terminal. |
| F1 | Two Littelfuse 01020071 clips and one 0314007.MXP fuse | `Fuse:Fuseholder_Clip-6.3x32mm_Littelfuse_102071_Inline_P34.70x7.60mm_D2.00mm_Horizontal` | Cartridge fuse, 7 A, 125 V DC, interrupt 10 kA at 125 V DC. The 314 series is the cartridge. The 324 series, including 0324007, is the axial-lead version and does not fit these clips. Clips are 15 A. The 102071 product page lists 250 V DC. |
| D1 | 1.5KE27A | `Diode_THT:D_DO-201AD_P15.24mm_Horizontal` | Cathode, the banded end, toward the fused 20 V rail. Pad 1 is the cathode. |
| J2 | Phoenix MKDS 1,5/2-5,08 | same 2-pin terminal | Pin 1 goes to the INA226 module high-current input, often printed IN+ or VIN+. Pin 2 is a spare ground. The module shunt does not use pin 2. |
| J3 | Phoenix MKDS 1,5/2-5,08 | same 2-pin terminal | Pin 1 comes from the INA226 module high-current output, often printed IN- or VIN-. Pin 2 is a spare ground. |
| J4 | Phoenix MKDS 1,5/4-5,08 | `TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal` | 1 = 3V3, 2 = GND, 3 = SDA, 4 = SCL. Wire the module by the names printed on it. |
| A1 | INA226 module, shunt marked R010 | none | No standard footprint. Screw terminals carry the load current. Do not use the logic header for that current. |
| U1 | 2x6 socket, 2.54 mm | `Connector_PinSocket_2.54mm:PinSocket_2x06_P2.54mm_Vertical` | D36V50F5 plugs in here. |
| U2 | 2x6 socket, 2.54 mm | same socket | D36V50F6 plugs in here. |
| J5 | Phoenix MKDS 1,5/4-5,08 | 4-pin terminal | 1 and 2 = 5 V. 3 and 4 = GND. |
| J6 | Phoenix MKDS 1,5/2-5,08 | 2-pin terminal | Normally closed E-STOP connects across pin 1 and pin 2. |
| J7 | Phoenix MKDS 1,5/2-5,08 | 2-pin terminal | Pin 1 = switched 6 V to MDD3A VB+. Pin 2 = GND to VB-. Rated 17.5 A. |
| J8 | JST B6B-XH-A | `Connector_JST:JST_XH_B6B-XH-A_1x06_P2.50mm_Vertical` | Keyed Pi signal connector. |
| R1 | 1.00 kΩ, 0.25 W axial | `Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal` | GPIO17 to motor-buck EN. |
| R2 | 1.50 kΩ, 0.25 W axial | same resistor footprint | EN pull-down. This resistor holds the motor buck off. |
| D2 | 5 mm green LED | `LED_THT:LED_D5.0mm` | Lights when the 5 V rail is up. About 2 mA. Pad 1 is the square pad and the cathode. |
| R3 | 1.50 kΩ | resistor footprint | 5 V LED resistor. |
| D3 | 5 mm yellow LED | `LED_THT:LED_D5.0mm` | Lights when the 6 V rail is up, including while the E-STOP is open. Pad 1 is the cathode. |
| R4 | 1.50 kΩ | resistor footprint | 6 V LED resistor. |
| D4 | 1.5KE8.2A | `Diode_THT:D_DO-201AD_P15.24mm_Horizontal` | Cathode to the 6 V rail. Pulse clamp only. |
| H1-H4 | M3 holes | `MountingHole:MountingHole_3.2mm_M3` | Already placed on the outline. |

Off-board:

| Part | Setting or rating |
| --- | --- |
| Lonely Binary CH224K trigger, V1.2 | Levers 0 1 0 for 20 V. Meter the output and wait about 2 s. The LED only means VBUS is present. |
| Normally closed E-STOP | At least 10 A at 30 V DC. An AC-only rating is not enough. |
| INA226 module | Shunt must be marked R010. An R100 module clips near 0.8 A and must not be used. |

## Pololu modules

Verified on the Pololu product pages for [#4091](https://www.pololu.com/product/4091) and [#4092](https://www.pololu.com/product/4092).

| Item | D36V50F5 | D36V50F6 |
| --- | --- | --- |
| Output | 5 V ±4% | 6 V ±4% |
| Input range | 5.5 V to 50 V, dropout applies | 6.5 V to 50 V, dropout applies |
| Typical max current at 36 V in | 5.5 A | 5.5 A |
| Size | 25.4 mm × 25.4 mm × 9.5 mm | same |
| Header pin rating | 3 A each, 6 A per duplicated pair | same |
| EN | Sleep below 1.2 V, enable above 1.35 V. 100 kΩ pull-up to VIN. Enabled by default. | same |
| Reverse input protection | to −40 V, when power enters VIN | same |

Use both pins of each power pair. One pin is only rated 3 A, and both the Pi and the motor loads exceed that.

Power enters VIN, not VRP, so the module reverse protection stays in circuit. VRP and PG stay open. PG is open-drain and needs an external pull-up, which this board does not fit.

### Socket pin map

Pololu does not publish a carrier footprint. The socket is a stock 2x6 socket on the module's 0.1 inch grid.

Seat the module component-side up, with the pin rows toward the bottom edge, matching Pololu photo 0J10740. Left to right:

| Module hole | Inner row | Outer row |
| --- | --- | --- |
| Column 1 | PG | EN |
| Column 2 | VRP | VRP |
| Column 3 | VIN | VIN |
| Column 4 | GND | GND |
| Column 5 | GND | GND |
| Column 6 | VOUT | VOUT |

On the socket footprint, pin 1 is the square pad. With the socket viewed from the top and pin 1 at the upper right:

| Socket pin | Module hole |
| --- | --- |
| 1 | VOUT, inner |
| 2 | PG |
| 3 | VRP, inner |
| 4 | VRP, outer |
| 5 | VIN, inner |
| 6 | VIN, outer |
| 7 | GND, inner |
| 8 | GND, outer |
| 9 | GND, inner |
| 10 | GND, outer |
| 11 | VOUT, outer |
| 12 | EN |

U1 EN, socket pin 12, stays open. The F5 module then enables itself after 20 V arrives. U2 EN, socket pin 12, goes to the R1/R2 network.

The socket is not keyed. Before power, check that the module EN hole, on the board edge, lands on socket pin 12.

## Motor enable

The D36V50F6 is enabled by default. Its EN pin has a 100 kΩ pull-up to VIN. Leaving EN open would turn the motor rail on. R2 holds EN low.

With GPIO17 floating and VIN at 21 V, EN is about 0.31 V, below the 1.2 V sleep threshold. GPIO17 high at 3.3 V lifts EN to about 2.09 V, above the 1.35 V enable threshold. GPIO17 then sources about 1.2 mA.

VIN reaches the EN node only through the module's 100 kΩ pull-up. R1 and R2 keep that node near 0.3 V while GPIO17 is low or floating. Do not omit R2. Do not connect GPIO17 straight to EN.

GPIO17 high means motor buck enabled. That matches the v1 polarity. Pi 5 GPIO9 through GPIO27 boot with pull-downs, which also holds GPIO17 low until software drives it.

## Pinout

J8, keyed JST-XH:

| J8 pin | Signal | Pi 5 header |
| --- | --- | --- |
| 1 | 3V3, from the Pi, powers the INA226 module | pin 1 or pin 17 |
| 2 | GND | pin 6 |
| 3 | SDA, I2C1 | pin 3, GPIO2 |
| 4 | SCL, I2C1 | pin 5, GPIO3 |
| 5 | GPIO17, motor-buck enable | pin 11 |
| 6 | GND | pin 9 |

J5 feeds the Pi. Use both Pi 5 V pins, header pins 2 and 4, and two GND pins. Never power the Pi from its own USB-C while J5 is connected. A GPIO 5 V feed skips the USB-PD advertisement, so USB peripherals stay at the 600 mA default unless `usb_max_current_enable=1` is set.

The D36V50F5 output is 5.0 V ±4%, not 5.1 V.

INA226 address is 0x40 when A0 and A1 are tied to GND on the module. Confirm the module jumpers. Power the module from J8 pin 1 only. Do not power it from 5 V. The INA226 bus pins are rated 0 V to 36 V, with a 40 V absolute maximum. D1's 37.5 V clamp is above the 36 V operating range and below that absolute maximum.

Pi 5 I2C1 already has 1.8 kΩ pull-ups. The INA226 can sink 3 mA. If the module adds its own pull-ups, remove or disable them.

## Power budget

Published figures, not measurements of this board.

| Load | Voltage | Current used | Power |
| --- | --- | --- | --- |
| Pi 5 | 5 V | 5 A | 25 W |
| Two Devastator motors at 6 V stall | 6 V | 2 × 2.3 A | 27.6 W |
| Combined output | | | 52.6 W |
| Input at an assumed 90% conversion | 20 V | about 2.9 A | about 58 W |

The 20 V / 5 A bank and cable cover that estimate. The 7 A fuse leaves margin above 2.9 A after derating. A 5 A fuse would be tight after the usual 0.75 derating.

At the USB default of 5 V, the F5 module cannot start: its minimum input is 5.5 V, and dropout is higher under load. The F6 minimum input is 6.5 V. Both bucks stay off until the 20 V contract.

## Layout

The outline is 120 mm × 90 mm, 2 layers, 1.6 mm, 1 oz copper. Four M3 holes sit 5 mm in from the corners.

IPC-2221 external-trace widths for a 10 °C rise on 1 oz copper:

| Path | Current used for the width | Minimum width |
| --- | --- | --- |
| 20 V input | 3.1 A | 1.5 mm, prefer 2 mm |
| 5 V Pi rail | 5 A | 2.8 mm, prefer a pour |
| 6 V motor rail | 4.6 A continuous stall sum | 2.5 mm, prefer a pour |
| Motor terminal path | terminal rated for 10 A | pour, and do not neck below the 5 A width |

On 2 oz copper those widths are about half. Put a ground pour on the bottom layer. Use both pins of every Pololu power pair. Place D1 after F1, close to the fused rail. Place D4 close to U2. Keep R1 and R2 next to U2 pin 12.

The fuse clips need about 35 mm of length. Leave room for the two 25.4 mm Pololu modules and the screw terminals.

## Bring-up

1. With no power, check J1 polarity, the fuse, and both TVS cathode bands.
2. Check each Pololu module orientation against the socket pin map. EN of the motor module must land on U2 pin 12.
3. Confirm R2 is fitted. Measure U2 EN to GND with the module removed: it should read near 1.5 kΩ.
4. Set the trigger levers to 0 1 0. Plug the bank in with no loads. Meter J1. Expect about 5 V, then about 20 V within about 2 s. The trigger LED is not proof of 20 V.
5. Watch the bank for a current-limit disconnect at plug-in. Scope the 20 V rail.
6. Fit the Pololu modules with the Pi and motors disconnected. Confirm the 5 V rail comes up and the 6 V rail stays off.
7. With the Pi unpowered and 20 V present, measure J8 pin 5. It must stay below 0.4 V.
8. Power the Pi from J5 only. Confirm I2C address 0x40. If SDA or SCL idle above 3.3 V, or the bus will not idle high, check the module pull-ups against the Pi 5 I2C1 pull-ups.
9. Drive GPIO17 high and confirm the 6 V rail. Drive it low and confirm the rail turns off.
10. Close the E-STOP and confirm J7 follows the 6 V rail. Open the E-STOP and confirm J7 drops while the 6 V LED stays lit.
11. Run the Pi at a high load and measure 5 V at the Pi header. It must stay at or above 4.8 V.
12. Stall each motor briefly, wheels off the ground, and watch the 6 V and 20 V rails.
13. After 10 minutes at the expected cruise current, touch the INA226 module shunt and terminals. Stop if they are too hot to hold.

## Accepted risks

These are left as bench tests. The simple board does not add circuitry for them.

| Risk | Why it stays | Bench test |
| --- | --- | --- |
| USB-PD inrush, and 5 V before the 20 V contract | The trigger has no fuse or TVS. Carrier capacitance sits behind the trigger, on the module inputs. The bucks stay off at 5 V. | Scope J1 at plug-in. Confirm the bank does not disconnect. Confirm both output rails stay off until 20 V is present. |
| Trigger board unprotected | The trigger manual says a downstream fault sees whatever the charger will deliver. F1 and D1 protect the carrier, not the trigger. | After a carrier fault test, inspect the trigger. Replace it if the output was shorted. |
| Motor regen toward a bank that cannot sink current | The D36V50 reverse-current path is not documented. D4 clamps pulses on the 6 V rail. Its clamp voltage is 12.1 V, which is above the motor 7.5 V operating maximum and below the MDD3A 16 V maximum. | Spin the motors, then stop them. Watch the 6 V rail and the 20 V rail. Stop if 20 V rises above 22 V or the bank shuts off. |
| Pi unpowered while 20 V is present | The 5 V rail comes up without the Pi. The motor buck stays off because of R2. The INA226 module is unpowered until the Pi supplies 3V3. | With the Pi unplugged and 20 V present, confirm 6 V is off and J8 pin 5 stays below 0.4 V. |
| INA226 module copper | The R010 shunt can read to 8.19 A. Cheap module copper is often the real limit, around 5 A to 8 A. The input estimate is about 2.9 A. | Do the thermal check in the bring-up list. If the module heats, stop and do not raise the load. |
| Fast fuse and plug-in inrush | 0314007 is fast-acting. A slo-blo 3AB fuse was not selected because the 7 A 325-series DC interrupt rating was not confirmed on the current product page. | If F1 opens at plug-in, stop. Do not replace it with a 5x20 fuse that has only an AC rating, and do not fit the axial 0324007 in these clips. |
| Input TVS clamp versus the INA226 module | 1.5KE27A stands off 23.1 V, so it stays off at 21 V. Its 37.5 V clamp is above the INA226 36 V operating range and below the 40 V absolute maximum. A lower standoff part would sit too close to the 20 V rail. | After any event that opens F1 or trips the bank, measure the module and replace it if the 20 V reading is wrong. |
| No watchdog | A hung Pi that leaves GPIO17 high leaves the motor buck on. The E-STOP still removes motor power. | Confirm the E-STOP opens J7 with GPIO17 held high. |
| 5 V feed into the Pi header | This skips USB-C PD. The rail is 5.0 V ±4%. | Measure 5 V at the Pi under load. Do not also plug the Pi USB-C. |
| I2C pull-ups | Pi 5 I2C1 already has pull-ups. Many INA226 modules add more. | Measure the idle bus. Remove or disable module pull-ups if the combined pull-up is stronger than the INA226 can sink. |
| Unkeyed Pololu sockets | A reversed module shorts rails. | Continuity-check orientation before the first power-up. |

## Review commands

KiCad 10.0.9:

```bash
kicad-cli sch erc --severity-all --exit-code-violations \
  hardware/power-board-v2/nomad-power-board-v2.kicad_sch
kicad-cli pcb drc --severity-all --exit-code-violations \
  hardware/power-board-v2/nomad-power-board-v2.kicad_pcb
python3 scripts/check_kicad_footprints.py
```

Open `hardware/power-board-v2/nomad-power-board-v2.kicad_pro` in KiCad 10.0.x.
