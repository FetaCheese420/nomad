# NOMAD power board v2

KiCad 10 project for a simple carrier board. It is a design, not a fabricated or commissioned board. Phase 1 wiring stays in force until a board is built and measured.

v1 is the complex integrated board in [`hardware/power-board/`](../power-board/). v2 is this carrier. Both stay in the repository. The owner places and routes v2 in KiCad 10. Circuit footprints are assigned on the schematic and left unplaced.

## What this board does

An Anker 737 power bank feeds a 5 A e-marked USB-C cable. A Lonely Binary CH224K trigger board, set to 20 V, wires into J1. The carrier fuses and clamps that input, measures it with one INA226 module, and powers two Pololu buck modules:

- D36V50F5 makes 5 V for the Raspberry Pi 5.
- D36V50F6 makes 6 V for a Cytron MDD3A and two DFRobot Devastator motors.

R5 holds the Pi buck off while the input is still at the USB default of 5 V. Pi GPIO17 enables the motor buck. The motor buck defaults off. A normally closed E-STOP physically opens the motor supply. There is no logic in that path.

Out of scope: turret, watchdog, latch, second INA226, eFuse, and discrete buck converters.

## Block diagram

```mermaid
flowchart LR
  bank["Anker 737"] --> cable["5 A e-marked cable"]
  cable --> trig["CH224K trigger, 20 V"]
  trig --> j1["J1"]
  j1 --> fuse["F1 5 A, 125 V DC"]
  fuse --> tvs["D1 1.5KE27A"]
  tvs --> ina["INA226 R010 module"]
  ina --> f5["D36V50F5"]
  ina --> f6["D36V50F6"]
  f5 --> pi["J5 Pi 5 V"]
  f6 --> estop["NC E-STOP on J6"]
  estop --> mot["J7 MDD3A"]
  gpio["Pi GPIO17"] --> en["R1 and R2"]
  en --> f6
  r5["R5"] --> f5
```

## Carrier parts

The schematic has 19 circuit references. J3 is gone. R5 is new. The INA226 module, the fuse, and the two clips are separate BOM lines. Mounting holes are not parts. Power flags are virtual.

| Ref | Part | Footprint | Notes |
| --- | --- | --- | --- |
| J1 | Phoenix MKDS 1,5/2-5,08, 1715721 | `TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal` | Pin 1 = 20 V from the trigger. Pin 2 = GND. The trigger wires to this terminal. |
| F1 | Littelfuse 0314005.VXP, 5 A, 125 V DC | `Fuse:Fuseholder_Clip-6.3x32mm_Littelfuse_102_122_Inline_P34.21x7.62mm_D1.98mm_Horizontal` | 314 cartridge. Interrupt 10 kA at 125 V DC. Melting I²t 26 A²s. `.VXP` is the 5-pack. `.MXP` is a bulk pack. |
| F1 clips | Two Littelfuse 01020071Z | same fuse footprint | 102 series, 15 A, 250 V. Straight leads, 1.98 mm holes, 7.62 mm pitch, 34.21 mm outer span. |
| D1 | 1.5KE27A | `Diode_THT:D_DO-201AD_P15.24mm_Horizontal` | Cathode, the banded end, toward the fused 20 V rail. Pad 1 is the cathode. |
| J2 | Phoenix MKDS 1,5/2-5,08 | same 2-pin terminal | Pin 1 = VIN_FUSED to the INA226 IN+ terminal. Pin 2 = VIN_20 from the INA226 IN- terminal. |
| J4 | Phoenix MKDS 1,5/4-5,08 | `TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal` | 1 = 3V3, 2 = GND, 3 = SDA, 4 = SCL. |
| A1 | INA226 module, shunt marked R010 | none | Screw terminals carry the load current. Bridge VBS, or V+, to IN- unless the module already ties them. Confirm V- continuity to logic GND. |
| U1 | 2x6 socket, at least 3 A per pin | `Connector_PinSocket_2.54mm:PinSocket_2x06_P2.54mm_Vertical` | D36V50F5 plugs in here. Samtec SSW-106-01-T-D is one suitable socket. |
| U2 | 2x6 socket, at least 3 A per pin | same socket | D36V50F6 plugs in here. |
| R5 | 12.0 kΩ, 1%, 0.25 W axial | `Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal` | U1 EN pull-down. Keeps the Pi rail off at 5 V. |
| J5 | Phoenix MKDS 1,5/4-5,08 | 4-pin terminal | 1 and 2 = 5 V. 3 and 4 = GND. |
| J6 | Phoenix MKDS 1,5/2-5,08 | 2-pin terminal | Normally closed E-STOP connects across pin 1 and pin 2. |
| J7 | Phoenix MKDS 1,5/2-5,08 | 2-pin terminal | Pin 1 = switched 6 V to MDD3A VB+. Pin 2 = GND to VB-. |
| J8 | JST B6B-XH-A | `Connector_JST:JST_XH_B6B-XH-A_1x06_P2.50mm_Vertical` | Keyed Pi signal connector. |
| R1 | 1.00 kΩ, 1%, 0.25 W axial | resistor footprint | GPIO17 to motor-buck EN. |
| R2 | 1.50 kΩ, 1%, 0.25 W axial | same resistor footprint | EN pull-down. This resistor holds the motor buck off. |
| D2 | 5 mm green LED | `LED_THT:LED_D5.0mm` | Lights when the 5 V rail is up. Pad 1 is the square pad and the cathode. |
| R3 | 1.50 kΩ | resistor footprint | 5 V LED resistor. |
| D3 | 5 mm yellow LED | `LED_THT:LED_D5.0mm` | Lights only when MOTOR_6V is live, downstream of the E-STOP. Pad 1 is the cathode. |
| R4 | 1.50 kΩ | resistor footprint | 6 V LED resistor. |
| D4 | 1.5KE7.5A | `Diode_THT:D_DO-201AD_P15.24mm_Horizontal` | Cathode to MOTOR_6V, close to J7. Pulse clamp only. |
| H1-H4 | M3 holes | `MountingHole:MountingHole_3.2mm_M3` | Already placed on the outline. Symbols are on the schematic so a PCB update keeps them. |

Off-board:

| Part | Setting or rating |
| --- | --- |
| Lonely Binary CH224K trigger, V1.2 | Levers 0 1 0 for 20 V. Meter the output and wait about 2 s. The LED only means VBUS is present. The trigger wires to J1. |
| Normally closed E-STOP | At least 10 A at 30 V DC. An AC-only rating is not enough. |
| Pi 5 V feed | Shorter than 15 cm, 18 AWG or heavier, or a pair of 20 AWG wires. Terminate in a housing rated at least 3 A per contact. Do not use DuPont jumper wires. |
| J5 and J7 returns | 16 AWG to 18 AWG, short, back to the module ground pads. |

J7 uses the same Phoenix 1715721 terminal as J1. The IEC nominal current is 17.5 A. The UL group B rating is 15 A. The UL group D rating and the CSA rating are 10 A. The motor path is sized for the 4.6 A stall sum, not for the IEC number.

## Pololu modules

Verified on the Pololu product pages for [#4091](https://www.pololu.com/product/4091) and [#4092](https://www.pololu.com/product/4092).

| Item | D36V50F5 | D36V50F6 |
| --- | --- | --- |
| Output | 5 V ±4% | 6 V ±4% |
| Catalog input range | 5.5 V to 50 V, dropout applies | 6.5 V to 50 V, dropout applies |
| Voltage that may be applied to VIN | 4.5 V to 50 V | 4.5 V to 50 V |
| Size | 25.4 mm × 25.4 mm × 9.5 mm | same |
| Header pin rating | 3 A each, 6 A per duplicated pair | same |
| EN | Sleep below 1.2 V, enable above 1.35 V. 100 kΩ pull-up to VIN. Enabled by default. | same |
| Reverse input protection | to −40 V, when power enters VIN | same |
| Output capacitor, from the module photo | 330 µF, 6.3 V | 270 µF, 10 V |

The 5.5 V and 6.5 V figures are regulation limits. They are not undervoltage lockouts. Pololu says 4.5 V to 50 V may be applied to VIN. With EN left open, the F5 module can start from the 5 V USB default and feed the Pi a dropout voltage. R5 prevents that.

Use both pins of each power pair. One pin is only rated 3 A, and both the Pi and the motor loads exceed that.

Power enters VIN, not VRP, so the module reverse protection stays in circuit. VRP and PG stay open. PG is open-drain and needs an external pull-up, which this board does not fit.

### Socket pin map

Pololu does not publish a carrier footprint. The socket is a stock 2x6 socket on the module's 0.1 inch grid.

Use the labeled top view, Pololu photo 0J10742. Photo 0J10740 is also a top view, with the pins along the bottom edge. The older README treated a bottom-edge view as the socket pin order and mirrored the pairs. That map is wrong.

Seat the module component-side up, pins on the left, body on the right, matching 0J10742. Top to bottom:

| Row, top to bottom | Inner hole, toward the body | Outer hole, toward the board edge |
| --- | --- | --- |
| 1 | VOUT | VOUT |
| 2 | GND | GND |
| 3 | GND | GND |
| 4 | VIN | VIN |
| 5 | VRP | VRP |
| 6 | PG | EN |

On `PinSocket_2x06_P2.54mm_Vertical` at 0 degrees, pad 1 is the square pad. KiCad draws that footprint from the top, with +Y down, so pad 1 is the upper pad of the right-hand column. With the module body to the right, the right-hand column is the inner row:

| Socket pin | Column | Module hole |
| --- | --- | --- |
| 1 | inner, upper right | VOUT |
| 2 | outer, upper left | VOUT |
| 3 | inner | GND |
| 4 | outer | GND |
| 5 | inner | GND |
| 6 | outer | GND |
| 7 | inner | VIN |
| 8 | outer | VIN |
| 9 | inner | VRP, leave open |
| 10 | outer | VRP, leave open |
| 11 | inner | PG, leave open |
| 12 | outer, lower left | EN |

```text
Top view, socket at 0 degrees, module body to the right

        outer          inner
        pin 2 VOUT     pin 1 VOUT
        pin 4 GND      pin 3 GND
        pin 6 GND      pin 5 GND
        pin 8 VIN      pin 7 VIN
        pin 10 VRP     pin 9 VRP
        pin 12 EN      pin 11 PG
        square pad is pin 1
```

U1 EN is socket pin 12 and goes to R5. U2 EN is socket pin 12 and goes to the R1/R2 network.

### Keying

The socket is not keyed. Omit the two VRP header pins on each module, and plug socket holes 9 and 10 with 2.54 mm keying plugs or clipped pin stubs that cannot enter a module hole. A module turned 180 degrees puts a populated GND pin into those plugged holes and will not seat. Do not omit the GND, VIN, or VOUT pins. Before power, still check that the module EN hole lands on socket pin 12.

## Pi rail enable

The D36V50F5 EN pin has a 100 kΩ pull-up to VIN. R5, 12.0 kΩ 1%, pulls EN to GND.

| VIN | EN, nominal | EN, worst-case 5% pull-up and 1% R5 |
| --- | --- | --- |
| 5.00 V | 0.536 V | stays below 0.60 V |
| 5.25 V | 0.563 V | about 0.594 V |
| 15 V | 1.607 V | about 1.52 V |
| 19 V | 2.036 V | about 1.93 V |
| 20 V | 2.143 V | about 2.03 V |

Pololu publishes sleep below 1.2 V and enable above 1.35 V. Those thresholds are typical. The SiC471 application text says EN must be below 0.4 V to disable and above 1.4 V to enable, and the datasheet gives no min or max. At 5.25 V, EN stays near 0.59 V, below the 1.2 V sleep figure and above 0.4 V. The bench check is the proof that 5 V stays off. At 19 V, EN stays near 1.93 V, about 0.5 V above 1.4 V. The rail may also start at 15 V. That is accepted. Starting at the 5 V USB default is not.

8.2 kΩ puts EN near 1.44 V at 19 V. 9.1 kΩ puts EN near 1.58 V at 19 V. Both sit too close to the typical enable threshold, so neither is used. A GPIO enable is not used: the Pi is unpowered until this rail is up.

## Motor enable

The D36V50F6 is enabled by default. Its EN pin has a 100 kΩ pull-up to VIN. Leaving EN open would turn the motor rail on. R2 holds EN low.

With GPIO17 floating and VIN at 21 V, EN is about 0.31 V, below the 1.2 V sleep threshold. GPIO17 high at 3.3 V lifts EN to about 2.09 V, above the 1.35 V enable threshold. GPIO17 then sources about 1.2 mA.

VIN reaches the EN node only through the module's 100 kΩ pull-up. R2 alone sets that node near 0.31 V while GPIO17 is floating. R1 raises EN only a little when GPIO17 is driven low. Do not omit R2. Do not connect GPIO17 straight to EN.

R1 and R2 are 1%. With GPIO17 at 0.4 V and VIN at 21 V, a 5% pair can put EN near 0.38 V, close to the 0.4 V disable text. The 1% parts keep that margin. The bring-up check still measures U2 EN to GND near 1.5 kΩ before the module is fitted.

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

The D36V50F5 output is 5.0 V ±4%, not 5.1 V. The module minimum is 4.80 V. A long thin feed can drop the Pi header below that. Use the short heavy feed in the parts table. Under load, read `vcgencmd pmic_read_adc EXT5V_V` and `vcgencmd get_throttled`. Stop if the Pi reports undervoltage.

J8 pins 2 and 6 are ground, and they sit in parallel with the J5 return. If the J5 ground wire is open, Pi current can return through the J8 signal cable. Check J5 and J7 ground continuity before mating J8. Do not power the board with J8 plugged in and J5 ground open.

INA226 address is 0x40 when A0 and A1 are tied to GND on the module. Confirm the module jumpers. Power the module from J8 pin 1 only. Do not power it from 5 V. Wire J2 pin 1 to IN+ and J2 pin 2 to IN-. If the module has a VBS or V+ pin, bridge that pin to IN- unless the module already does. The INA226 VBUS pin is separate from IN+ and IN-. Bus voltage reads zero if VBUS is left open.

The INA226 bus pins are rated 0 V to 36 V, with a −0.3 V to 40 V absolute maximum. D1's 37.5 V clamp is above the 36 V operating range and below that absolute maximum.

Pi 5 I2C1 already has 1.8 kΩ pull-ups. The INA226 can sink 3 mA. If the module adds its own pull-ups, remove or disable them.

## Power budget

Published figures, not measurements of this board.

| Load | Voltage | Current used | Power |
| --- | --- | --- | --- |
| Pi 5 | 5 V | 5 A | 25 W |
| Two Devastator motors at 6 V stall | 6 V | 2 × 2.3 A | 27.6 W |
| Combined output | | | 52.6 W |
| Input at an assumed 90% conversion | 20 V | about 2.9 A | about 58 W |

The 20 V / 5 A bank and cable cover that estimate. The 5 A fuse holds 5 A and is above the 2.9 A estimate. After a 0.75 continuous derating the fuse is 3.75 A, about 29% above 2.9 A. A 7 A fuse was not kept: it can pass current above the 5 A cable rating. A 6 A fuse has the same problem.

At 5 V, R5 holds the Pi rail off. The F6 minimum input is 6.5 V, and R2 holds that rail off. Both output rails stay off until the input rises. The Pi rail may come up at 15 V, before the 20 V contract. The motor rail stays off until GPIO17 is high.

## Layout

The outline is 120 mm × 90 mm, 2 layers, 1.6 mm, 1 oz copper. Four M3 holes sit 5 mm in from the corners.

IPC-2221 external-trace widths for a 10 °C rise on 1 oz copper:

| Path | Current used for the width | Minimum width |
| --- | --- | --- |
| 20 V input | 5 A, the fuse rating | 2.8 mm, prefer a pour of about 4.5 mm |
| 5 V Pi rail | 5 A | 2.8 mm, prefer a pour of at least 5 mm |
| 6 V motor rail | 4.6 A continuous stall sum | 2.5 mm, prefer a pour |
| Motor terminal path | 4.6 A stall sum, terminal rated 10 A CSA | pour, and do not neck below the 5 A width |

The 5 A fuse still has to open. At 135% it may carry 6.75 A for up to an hour. Size the 20 V copper so that clearing current does not cook a 2.8 mm trace. On 2 oz copper those widths are about half. Put a ground pour on the bottom layer. Use both pins of every Pololu power pair. Place D1 after F1, close to the fused rail. Place D4 on MOTOR_6V, close to J7. Keep R1 and R2 next to U2 pin 12. Keep R5 next to U1 pin 12.

Each Pololu module is 25.4 mm × 25.4 mm. The socket courtyard is only the socket. On the silkscreen, draw the 25.4 mm module outline around U1 and U2, with the pin edge marked, so the body cannot be placed backwards by eye. The module overhangs the socket by about 21.6 mm. Support that edge if the chassis vibrates. Socket pads are 1.7 mm, so land the power pours on the pads with wide spokes, not the default narrow thermal relief.

Mark every terminal with its net and polarity: J1 `20V` and `GND`, J2 `IN+` and `IN-`, J5 `5V` and `GND`, J6 `ESTOP`, J7 `6V` and `GND`, J4 and J8 by the pin tables above. The six 2-pin terminals look alike. The silk is the key.

The fuse clips need about 35 mm of length. Leave room for the two 25.4 mm Pololu modules and the screw terminals.

## Bring-up

1. With no power, check J1 polarity, the fuse, and both TVS cathode bands. D4's band faces MOTOR_6V.
2. Check each Pololu module orientation against the top-view pin grid. EN must land on pin 12. Confirm the VRP holes are the keyed holes.
3. Confirm R2 and R5 are fitted. Measure U2 EN to GND with the module removed: it should read near 1.5 kΩ. Measure U1 EN to GND with the module removed: it should read near 12 kΩ.
4. Set the trigger levers to 0 1 0. Plug the bank in with no loads. Meter J1. Expect about 5 V, then about 20 V within about 2 s. The trigger LED is not proof of 20 V.
5. Watch the bank for a current-limit disconnect at plug-in. Scope the 20 V rail.
6. Fit the Pololu modules with the Pi and motors disconnected. With J1 held at 5.0 V, measure U1 EN and J5. EN should be near 0.54 V, and J5 should stay near 0 V. Then raise J1 to 19 V and confirm J5 is about 5 V. Return J1 to 5 V and confirm J5 turns off and stays off. The rail may already be up at 15 V. It must be off at 5 V.
7. At 20 V, confirm the 5 V rail is up and the 6 V rail stays off.
8. With the Pi unpowered and 20 V present, measure J8 pin 5. It must stay below 0.4 V.
9. Confirm J5 and J7 ground continuity. Then power the Pi from J5 only. Confirm I2C address 0x40 and a non-zero bus-voltage reading. If the bus voltage reads 0 V, bridge VBS to IN-. If SDA or SCL idle above 3.3 V, or the bus will not idle high, check the module pull-ups against the Pi 5 I2C1 pull-ups.
10. Set GPIO17 high and confirm the 6 V rail. Set it low and confirm the rail turns off.
11. Close the E-STOP and confirm J7 follows the 6 V rail and the yellow LED lights. Open the E-STOP and confirm J7 drops and the yellow LED goes out. The pre-E-STOP 6 V can still be metered at J6 pin 1.
12. Run the Pi at a high load and measure 5 V at the Pi header. Read the Pi undervoltage status. Stop if the Pi reports undervoltage.
13. Stall each motor briefly, wheels off the ground, and watch the 6 V and 20 V rails.
14. After 10 minutes at the expected cruise current, touch the INA226 module shunt and terminals. Stop if they are too hot to hold.
15. With the 6 V rail up and no motor load, confirm D4 is not warm and the 6 V rail is not pulled down.

## Accepted risks

These are left as bench tests. The simple board does not add circuitry for them.

| Risk | Why it stays | Bench test |
| --- | --- | --- |
| USB-PD inrush, and 5 V before the 20 V contract | The trigger has no fuse or TVS. Carrier capacitance sits behind the trigger, on the module inputs. R5 holds the Pi rail off at 5 V. The rail may start at 15 V. | Do bring-up step 6. Confirm J5 stays off at 5 V and is up at 19 V. |
| Trigger board unprotected | The trigger manual says a downstream fault sees whatever the charger will deliver. F1 and D1 protect the carrier, not the trigger. | After a carrier fault test, inspect the trigger. Replace it if the output was shorted. |
| Motor regen toward a bank that cannot sink current | Pololu does not publish the D36V50 reverse-current path. The SiC471 turns both FETs off when feedback rises above 0.96 V, about 20% high. That is not a published reverse-current rating. D4 clamps pulses on MOTOR_6V. | Spin the motors, then stop them. Watch the 6 V rail and the 20 V rail. Stop if 20 V rises above 22 V or the bank shuts off. |
| D4 clamp and standoff | 1.5KE7.5A stands off 6.40 V, only 0.16 V above the 6.24 V maximum of the 6 V rail. Its datasheet clamp is 11.3 V, above the F6 output capacitor's 10 V rating. 1.5KE6.8A stands off only 5.80 V. 1.5KE8.2A stands off 7.02 V, but its clamp is 12.1 V. No 1.5KE part has both a wide standoff margin and a clamp at or below 10 V. | Do bring-up step 15. Scope MOTOR_6V during a motor stop. Stop if the pulse exceeds 10 V for long enough to heat the module. |
| Open R2 | If R2 opens, the motor buck turns on and EN can rise toward VIN through the 100 kΩ pull-up. GPIO17 can then see more than 3.3 V. A Zener on GPIO17 is not fitted. | Keep the 1.5 kΩ continuity check before the module is fitted. If that reading is open, do not fit U2. |
| Reverse polarity at J1 | D1 clamps a reversed input near −0.7 V to −1.2 V. That protects the Pololu modules. It is below the INA226 −0.3 V absolute minimum. A series diode is not fitted. | If J1 is ever reversed, replace the INA226 module before the next power-up. |
| Pi unpowered while 20 V is present | The 5 V rail comes up without the Pi once VIN is high enough. The motor buck stays off because of R2. The INA226 module is unpowered until the Pi supplies 3V3. | With the Pi unplugged and 20 V present, confirm 6 V is off and J8 pin 5 stays below 0.4 V. |
| INA226 module copper | The R010 shunt can read to 8.19 A. Cheap module copper is often the real limit, around 5 A to 8 A. The input estimate is about 2.9 A. | Do the thermal check in the bring-up list. If the module heats, stop and do not raise the load. |
| Fast fuse and plug-in inrush | 0314005 is fast-acting. The 314 series is the cartridge. The 324 series is axial. A 326 slo-blo cartridge exists, but the fast fuse is kept because the input inrush is small next to the 26 A²s melting I²t. | If F1 opens at plug-in, stop. Do not replace it with a 5x20 fuse that has only an AC rating, and do not fit an axial 324 fuse in these clips. |
| Input TVS clamp versus the INA226 module | 1.5KE27A stands off 23.1 V, so it stays off at 21 V. Its 37.5 V clamp is above the INA226 36 V operating range and below the 40 V absolute maximum. A lower standoff part would sit too close to the 20 V rail. | After any event that opens F1 or trips the bank, measure the module and replace it if the 20 V reading is wrong. |
| No watchdog | A hung Pi that leaves GPIO17 high leaves the motor buck on. The E-STOP still removes motor power. | Confirm the E-STOP opens J7 with GPIO17 held high. |
| 5 V feed into the Pi header | This skips USB-C PD. The rail is 5.0 V ±4%. | Measure 5 V at the Pi under load. Do not also plug the Pi USB-C. |
| I2C pull-ups | Pi 5 I2C1 already has pull-ups. Many INA226 modules add more. | Measure the idle bus. Remove or disable module pull-ups if the combined pull-up is stronger than the INA226 can sink. |
| J8 ground in parallel with J5 | An open J5 ground can force Pi current through the J8 cable. The J8 grounds stay, because the signal connector needs a return. | Check J5 ground continuity before mating J8. |
| Unkeyed Pololu sockets | A reversed module shorts rails. The VRP key blocks a 180 degree reversal. It does not replace the continuity check. | Continuity-check orientation before the first power-up. |

## Review commands

KiCad 10.0.9:

```bash
kicad-cli sch erc --severity-all --exit-code-violations \
  hardware/power-board-v2/nomad-power-board-v2.kicad_sch
kicad-cli pcb drc --severity-all --exit-code-violations \
  hardware/power-board-v2/nomad-power-board-v2.kicad_pcb
python3 scripts/check_kicad_footprints.py
```

The footprint check needs `kicad-cli` on `PATH`. It fails a blank footprint unless the reference starts with `#`, and it checks the v2 socket pin map. Set `KICAD10_FOOTPRINT_DIR` when the KiCad footprints are not in `/usr/share/kicad/footprints`.

Open `hardware/power-board-v2/nomad-power-board-v2.kicad_pro` in KiCad 10.0.x.
