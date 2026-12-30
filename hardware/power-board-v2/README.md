# NOMAD power board v2

KiCad 10 project for a simple carrier board. It is a design, not a fabricated or commissioned board. Phase 1 wiring stays in force until a board is built and measured.

v1 is the complex integrated board in [`hardware/power-board/`](../power-board/). v2 is this carrier. Both stay in the repository. The footprints are placed. The copper is not routed. Route it in KiCad 10.

![Top view of the placed v2 board, 86 mm by 56 mm](placement.png)

## What this board does

An Anker 737 power bank feeds a 5 A e-marked USB-C cable. A Lonely Binary CH224K trigger board, set to 20 V, wires into J1. The carrier fuses and clamps that input, measures it with an INA226 on this board, and powers two Pololu buck modules:

- D36V50F5 makes 5 V for the Raspberry Pi 5. J5 is a USB-C receptacle. A short USB-C cable carries that 5 V to the Pi USB-C port.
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
  fuse --> tvs["D1 SMCJ24A"]
  tvs --> shunt["R6 10 mOhm"]
  shunt --> ina["U3 INA226"]
  shunt --> f5["D36V50F5"]
  shunt --> f6["D36V50F6"]
  f5 --> usb["J5 USB-C"]
  usb --> pi["Pi 5 USB-C"]
  f6 --> estop["NC E-STOP on J6"]
  estop --> mot["J7 MDD3A"]
  gpio["Pi GPIO17"] --> en["R1 and R2"]
  en --> f6
  r5["R5"] --> f5
```

## Carrier parts

The schematic has 22 circuit references. Mounting holes are not parts. Power flags are virtual.

| Ref | Part | Footprint | Notes |
| --- | --- | --- | --- |
| J1 | Phoenix PT 1,5/ 2-3,5-H, 1984617 | `TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-2-3.5-H_1x02_P3.50mm_Horizontal` | Pin 1 = 20 V from the trigger. Pin 2 = GND. On this placement, pin 1 is the right pad and pin 2 is the left pad. The wire opening faces the top edge. |
| F1 | Littelfuse 0454005.NR, 5 A, 125 V DC | `Fuse:Fuse_Littelfuse-NANO2-451_453` | NANO2 454 Slo-Blo. Body 6.10 mm × 2.69 mm. Melting I²t 53.72 A²s. Cold resistance 0.0136 Ω. Interrupt 50 A at 125 V DC and 300 A at 32 V DC. The 451/453 footprint matches this land. See the layout notes. |
| D1 | Littelfuse SMCJ24A | `Diode_SMD:D_SMC` | 1500 W SMC TVS. Cathode, the banded end, toward the fused 20 V rail. Pad 1 is the cathode. On this placement the cathode is the upper pad, toward F1. |
| R6 | Vishay WSK2512R0100FEA, 10 mΩ, 1% | `Resistor_SMD:R_Shunt_Vishay_WSK2512_6332Metric_T1.19mm` | Kelvin shunt. Pad 1 is the fused input. Pad 4 is the output to the bucks. Pads 2 and 3 are the sense pads. |
| U3 | INA226AIDGSR | `Package_SO:TSSOP-10_3x3mm_P0.5mm` | Address 0x40. A0 and A1 tied to GND. Powered from Pi 3V3. Alert is left open. |
| C1 | 100 nF, 16 V, X7R, 0805 | `Capacitor_SMD:C_0805_2012Metric` | U3 supply bypass, close to pin 6. |
| U1 | 2x6 socket, at least 3 A per pin | `Connector_PinSocket_2.54mm:PinSocket_2x06_P2.54mm_Vertical` | D36V50F5 plugs in here. Samtec SSW-106-01-T-D is one suitable socket. |
| U2 | 2x6 socket, at least 3 A per pin | same socket | D36V50F6 plugs in here. |
| R5 | 12.0 kΩ, 1%, 0805 | `Resistor_SMD:R_0805_2012Metric` | U1 EN pull-down. Keeps the Pi rail off at 5 V. |
| J5 | HRO TYPE-C-31-M-17 | `Nomad:USB_C_Receptacle_HRO_TYPE-C-31-M-17` | Pi 5 V source. The manufacturer rates the receptacle DC 20 V, 5 A. Power-only 6-pin. The mouth faces the bottom edge. The land is the stock HRO land. The project footprint moves the silk off the shell pads. |
| R7 | 10.0 kΩ, 1%, 0805 | resistor footprint | CC1 pull-up to +5 V. Not shared with CC2. |
| R8 | 10.0 kΩ, 1%, 0805 | resistor footprint | CC2 pull-up to +5 V. |
| R3 | 1.50 kΩ, 0805 | resistor footprint | 5 V LED resistor. |
| D2 | green 0805 LED | `LED_SMD:LED_0805_2012Metric` | Lights when the 5 V rail is up. Pad 1 is the cathode. |
| J6 | Phoenix PT 1,5/ 2-3,5-H, 1984617 | same 2-pin terminal | Normally closed E-STOP connects across pin 1 and pin 2. Pin 1 is the lower pad. The wire opening faces the right edge. |
| J7 | Phoenix PT 1,5/ 2-3,5-H, 1984617 | same 2-pin terminal | Pin 1 = switched 6 V to MDD3A VB+. Pin 2 = GND. Pin 1 is the lower pad. The wire opening faces the right edge. |
| D4 | Littelfuse SMCJ6.5A | `Diode_SMD:D_SMC` | 1500 W SMC TVS. Cathode to MOTOR_6V, next to J7. Pad 1 is the cathode, the left pad. Pulse clamp only. |
| R4 | 1.50 kΩ, 0805 | resistor footprint | 6 V LED resistor. |
| D3 | yellow 0805 LED | `LED_SMD:LED_0805_2012Metric` | Lights only when MOTOR_6V is live, downstream of the E-STOP. Pad 1 is the cathode. |
| J8 | JST B6B-XH-A | `Connector_JST:JST_XH_B6B-XH-A_1x06_P2.50mm_Vertical` | Keyed Pi signal connector. Pin 1 is the left pad. |
| H1-H4 | M3 holes | `MountingHole:MountingHole_3.2mm_M3` | Placed 5.5 mm in from the corners. |

Off-board:

| Part | Setting or rating |
| --- | --- |
| Lonely Binary CH224K trigger, V1.2 | Levers 0 1 0 for 20 V. Meter the output and wait about 2 s. The LED only means VBUS is present. The trigger wires to J1. |
| Normally closed E-STOP | At least 10 A at 30 V DC. An AC-only rating is not enough. |
| USB-C cable from J5 to the Pi | A short cable marked for 5 A. Do not use a charge-only cable that omits CC, and do not use a thin USB 2.0 cable. |
| Pi setting | `usb_max_current_enable=1`. The 10 kΩ Rp advertises 3 A, not 5 A. |
| J1, J6, and J7 wire | 16 AWG is the largest wire these terminals accept. Keep the runs short. |

The PT terminal nominal current is 17.5 A. The UL rating is 10 A. The motor path is sized for the 4.6 A stall sum, not for the IEC number.

## Why these parts

| Choice | Used | Not used | Why |
| --- | --- | --- | --- |
| Pi feed | HRO TYPE-C-31-M-17 on J5, into the Pi USB-C port | USB4110-GF-A, USB4105, USB4085, JAE DX07S016JA1R1500, Amphenol 124019772112A, TYPE-C-31-M-12, GCT USB4125 and USB4135, Molex 105450-0101 | The manufacturer rates TYPE-C-31-M-17 at DC 20 V and 5 A. It is a power-only 6-pin receptacle with through-hole shell stakes. Those stakes are mechanically stronger than a shell held only by SMD tabs. The stock land has no non-plated locating holes, so the project hole clearance stays at 0.28 mm. The plated shell slots are 0.50 mm × 1.20 mm. JLCPCB's 2-layer minimum plated slot is 0.50 mm, and the slot length must be at least twice the width. USB4110 and USB4105 put a locating hole 0.19 mm from the adjacent GND pads. JLCPCB's NPTH-to-track minimum is 0.20 mm, so those lands need a hole clearance below the fab limit. USB4085 needs 0.15 mm pad spacing and a 0.15 mm annular ring. The JAE part is 5 A, but its non-plated locating slot is 0.85 mm × 0.60 mm, and JLCPCB's non-plated slot minimum is 1.0 mm. The Amphenol plated slots are 0.45 mm. TYPE-C-31-M-12, USB4125, and USB4135 are 3 A parts. Molex 105450-0101 is recommended for 0.80 mm boards. |
| CC pull-ups | One 10.0 kΩ resistor on CC1 and one on CC2 | A shared resistor, or a made-up 5 A resistor | A USB-C source needs one Rp on each CC pin. 10 kΩ to 5 V advertises 3 A. A plain Rp cannot advertise 5 A. The Pi then needs `usb_max_current_enable=1`. |
| Current monitor | INA226 and a Kelvin shunt on this board | The old six-terminal breakout, or a plug-in module | The breakout used J2 and J4, six terminal positions, and unknown copper. A plug-in module still needs connectors. The on-board shunt keeps the 20 V path short and the sense leads off the load copper. |
| Fuse | 0454005.NR NANO2 Slo-Blo | The 6.3×32 mm 314 fuse, a 5×20 mm fuse, a fast NANO2, or a 1206 fuse | The cartridge fuse and its clips set the old board size. A 5×20 mm fuse is smaller than 6.3×32 mm and still large, and many 5×20 mm parts are AC-only. A fast NANO2 or a 1206 fuse has too little I²t for plug-in inrush. |
| Field terminals | Three PT 3.5 mm 2-pin blocks | The old 5.08 mm MKDS blocks, and a terminal for every signal | J1, J6, and J7 still need screw terminals for bare wires. The Pi power and the INA226 no longer do. |
| Board size | 86 mm × 56 mm | 100 mm × 66 mm, or a smaller outline that crowds the pours | The modules are rotated so each VOUT faces its load. The 20 V parts sit in the gap between the module bodies. The remaining margin is the connector courtyards and the gaps left for 5 A pours. A further shrink would crowd the USB-C mouth, the terminal wire entries, or those pours. |
| TVS diodes | SMCJ24A and SMCJ6.5A, SMC | The old through-hole 1.5KE27A and 1.5KE7.5A, or an SMB part | SMC is the same 1500 W class as 1.5KE. SMB is 600 W. The owner reflows on a hot plate, so the SMD parts fit the process and leave more room to route. SMCJ22A stands off 22 V, close to a 21 V rail. SMCJ6.0A stands off 6.0 V, below the 6.24 V maximum of the 6 V rail. SMCJ7.0A clamps at 12.0 V and SMCJ7.5A clamps at 12.9 V, both worse against the F6 10 V capacitor. |
| Passives and LEDs | 0805 | The old axial and 5 mm parts | The owner reflows on a hot plate, and the smaller parts leave room to route. |

## Voltage drop on the Pi feed

The D36V50F5 output is 5.0 V ±4%, so the module can be as low as 4.80 V. It is not a 5.1 V supply. The Pi 5 reports undervoltage at about 4.63 V. That leaves about 0.17 V for the USB-C receptacle, the cable, and the Pi receptacle when the module is at its minimum.

The 10 mΩ shunt is on the 20 V side. At the 2.9 A input estimate it drops about 29 mV, and the bucks regulate that away. It is not in the 5 V path.

On the board, route +5 V from both U1 VOUT pins to all four J5 VBUS pads, and route GND from the U1 GND pins to all four J5 GND pads and the shell. Use a pour, not a thin trace. The placement puts J5 on the bottom edge, under the 5 V module, so that pour can stay short.

The cable is the larger drop. Use the short 5 A cable in the parts table. Under load, read `vcgencmd pmic_read_adc EXT5V_V` and `vcgencmd get_throttled`. Stop if the Pi reports undervoltage.

Never power the Pi from its own USB-C while a second supply is connected. Here J5 is that supply. Do not also plug a bank or a charger into the Pi.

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

On this board the sockets are rotated. The pad numbers stay the same. Seat each module component-side up.

U1 is rotated 180 degrees. The body is to the left of the socket, and VOUT faces the bottom edge and J5. Pin 1, the square pad, is the lower pad of the left-hand column, toward the body. EN, pin 12, is the upper pad of the right-hand column, next to R5.

U2 is rotated 270 degrees. The body is below the socket, and VOUT faces the right edge, toward J6 and J7. Pin 1 is the right-hand pad of the lower row, toward the body. EN, pin 12, is the left-hand pad of the upper row, next to R1 and R2.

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
| 1 | 3V3, from the Pi, powers U3 | pin 1 or pin 17 |
| 2 | GND | pin 6 |
| 3 | SDA, I2C1 | pin 3, GPIO2 |
| 4 | SCL, I2C1 | pin 5, GPIO3 |
| 5 | GPIO17, motor-buck enable | pin 11 |
| 6 | GND | pin 9 |

J5 feeds the Pi through a USB-C cable. The Pi sees a USB-C source. R7 and R8 are the CC pull-ups. USB D+, D−, and SBU stay open. This board only supplies power.

J8 pins 2 and 6 are ground. They are not the Pi power return. The Pi power return is the USB-C cable.

INA226 address is 0x40 because A0 and A1 are tied to GND on this board. Power U3 from J8 pin 1 only. Do not power it from 5 V. U3 pin 8, VBUS, is tied to VIN_20. Bus voltage reads zero if that pin is left open. U3 pin 10 is SHUNT_IN+, the R6 pad 2 sense pin. U3 pin 9 is SHUNT_IN−, the R6 pad 3 sense pin. Do not swap those sense pins with the load pads.

The INA226 bus pins are rated 0 V to 36 V, with a −0.3 V to 40 V absolute maximum. D1's 38.9 V clamp is above the 36 V operating range and below that absolute maximum.

Pi 5 I2C1 already has 1.8 kΩ pull-ups. The INA226 can sink 3 mA. Do not add more pull-ups on this board.

At 5 A, R6 drops 50 mV and dissipates 0.25 W. The input estimate is about 2.9 A, which is about 29 mV and 0.08 W. The INA226 shunt full-scale is 81.92 mV, so 10 mΩ can read to 8.19 A.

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

The outline is 86 mm × 56 mm, 2 layers, 1.6 mm, 1 oz copper. Four M3 holes sit 5.5 mm in from the corners. The placement drawing is `placement.png`.

IPC-2221 external-trace widths for a 10 °C rise on 1 oz copper:

| Path | Current used for the width | Minimum width |
| --- | --- | --- |
| 20 V input | 5 A, the fuse rating | 2.8 mm, prefer a pour of about 4.5 mm |
| 5 V Pi rail | 5 A | 2.8 mm, prefer a pour of at least 5 mm |
| 6 V motor rail | 4.6 A continuous stall sum | 2.5 mm, prefer a pour |
| Motor terminal path | 4.6 A stall sum, terminal rated 10 A UL | pour, and do not neck below the 5 A width |

The 5 A fuse still has to open. At 135% it may carry 6.75 A for up to an hour. Size the 20 V copper so that clearing current does not cook a 2.8 mm trace. On 2 oz copper those widths are about half. Put a ground pour on the bottom layer. Use both pins of every Pololu power pair. Place the 20 V pour through F1, D1, and R6 in that order. Route the R6 sense pads to U3 with their own thin traces, and do not share those traces with the load current. Keep C1 next to U3 pin 6. Keep R7 and R8 next to J5. Keep R1 and R2 next to U2 pin 12. Keep R5 next to U1 pin 12. Place D4 on MOTOR_6V, close to J7.

The project hole clearance is 0.28 mm. That is JLCPCB's minimum PTH-to-track clearance. The recommended value is 0.35 mm. NPTH-to-track minimum is 0.20 mm. This board has no USB-C locating holes, so the old 0.15 mm hole rule is not used.

0454005.NR is a NANO2 454 Slo-Blo. The 452/454 and 451/453 datasheets specify the same land: pads 1.96 mm × 3.15 mm, gap 2.95 mm, overall span 6.86 mm. The KiCad footprint `Fuse_Littelfuse-NANO2-451_453` measures pad size 1.96 mm × 3.15 mm and pad centers 2.455 mm from the origin, so the gap is 2.95 mm. The fuse matches that footprint.

J5 uses the stock HRO TYPE-C-31-M-17 land. The footprint has no PCB Edge mark. The drawing places the board edge 2.60 mm in front of the front shell-leg row, at footprint local y = 3.40 mm. The mouth is on that edge. The stock silk crosses the shell pads and the board edge, so the project footprint `Nomad:USB_C_Receptacle_HRO_TYPE-C-31-M-17` keeps the pads and pulls the silk back. The shell legs are 0.80 mm long. On this 1.6 mm board they do not protrude through the bottom.

Each Pololu module is 25.4 mm × 25.4 mm. The yellow silk box is that body, with VOUT marked on the load side. The module overhangs the socket. Support that edge if the chassis vibrates. Socket pads are 1.7 mm, so land the power pours on the pads with wide spokes, not the default narrow thermal relief.

U1 is rotated so VOUT faces J5 on the bottom edge. U2 is rotated so VOUT faces J6 and J7 on the right edge. The socket pad numbers do not change with that rotation. J1, F1, D1, R6, and U3 form one short chain in the gap between the module bodies, next to the VIN pins. R7 and R8 sit at the J5 CC pads. D4 sits next to J7.

J1 is on the top edge, wire opening upward. J6 and J7 are on the right edge, wire openings to the right. J5 and J8 are on the bottom edge, toward the Pi. The courtyard boxes do not overlap. J5's courtyard extends past the bottom edge because the mouth is on that edge. The board is not routed.

## Bring-up

1. With no power, check J1 polarity, the fuse, and both TVS cathode bands. D1's band faces F1. D4's band faces the MOTOR_6V side of D4.
2. Check each Pololu module orientation against the placement notes above. U1 VOUT faces the bottom edge. U2 VOUT faces the right edge. EN must land on pin 12. Confirm the VRP holes are the keyed holes.
3. Confirm R2 and R5 are fitted. Measure U2 EN to GND with the module removed: it should read near 1.5 kΩ. Measure U1 EN to GND with the module removed: it should read near 12 kΩ.
4. Set the trigger levers to 0 1 0. Plug the bank in with no loads. Meter J1. Expect about 5 V, then about 20 V within about 2 s. The trigger LED is not proof of 20 V.
5. Watch the bank for a current-limit disconnect at plug-in. Scope the 20 V rail.
6. Fit the Pololu modules with the Pi and motors disconnected. With J1 held at 5.0 V, measure U1 EN and the J5 VBUS pads. EN should be near 0.54 V, and J5 should stay near 0 V. Then raise J1 to 19 V and confirm J5 is about 5 V. Return J1 to 5 V and confirm J5 turns off and stays off. The rail may already be up at 15 V. It must be off at 5 V.
7. At 20 V, confirm the 5 V rail is up and the 6 V rail stays off.
8. With the Pi unpowered and 20 V present, measure J8 pin 5. It must stay below 0.4 V.
9. Connect the Pi with the short USB-C cable only. Set `usb_max_current_enable=1`. Confirm I2C address 0x40 and a non-zero bus-voltage reading. If SDA or SCL idle above 3.3 V, check that nothing else is pulling the bus up.
10. Set GPIO17 high and confirm the 6 V rail. Set it low and confirm the rail turns off.
11. Close the E-STOP and confirm J7 follows the 6 V rail and the yellow LED lights. Open the E-STOP and confirm J7 drops and the yellow LED goes out. The pre-E-STOP 6 V can still be metered at J6 pin 1.
12. Run the Pi at a high load and measure 5 V at the Pi. Read `EXT5V_V` and the undervoltage status. Stop if the Pi reports undervoltage.
13. Stall each motor briefly, wheels off the ground, and watch the 6 V and 20 V rails.
14. After 10 minutes at the expected cruise current, touch R6 and the terminals. Stop if they are too hot to hold.
15. With the 6 V rail up and no motor load, confirm D4 is not warm and the 6 V rail is not pulled down.

## Accepted risks

These are left as bench tests. The simple board does not add circuitry for them.

| Risk | Why it stays | Bench test |
| --- | --- | --- |
| USB-PD inrush, and 5 V before the 20 V contract | The trigger has no fuse or TVS. Carrier capacitance sits behind the trigger, on the module inputs. R5 holds the Pi rail off at 5 V. The rail may start at 15 V. | Do bring-up step 6. Confirm J5 stays off at 5 V and is up at 19 V. |
| Trigger board unprotected | The trigger manual says a downstream fault sees whatever the charger will deliver. F1 and D1 protect the carrier, not the trigger. | After a carrier fault test, inspect the trigger. Replace it if the output was shorted. |
| Motor regen toward a bank that cannot sink current | Pololu does not publish the D36V50 reverse-current path. The SiC471 turns both FETs off when feedback rises above 0.96 V, about 20% high. That is not a published reverse-current rating. D4 clamps pulses on MOTOR_6V. | Spin the motors, then stop them. Watch the 6 V rail and the 20 V rail. Stop if 20 V rises above 22 V or the bank shuts off. |
| D4 clamp and standoff | SMCJ6.5A stands off 6.5 V, 0.26 V above the 6.24 V maximum of the 6 V rail. Its datasheet clamp is 11.2 V, above the F6 output capacitor's 10 V rating. SMCJ6.0A stands off only 6.0 V. SMCJ7.0A clamps at 12.0 V. No SMCJ part has both a standoff above 6.24 V and a clamp at or below 10 V. | Do bring-up step 15. Scope MOTOR_6V during a motor stop. Stop if the pulse exceeds 10 V for long enough to heat the module. |
| Open R2 | If R2 opens, the motor buck turns on and EN can rise toward VIN through the 100 kΩ pull-up. GPIO17 can then see more than 3.3 V. A Zener on GPIO17 is not fitted. | Keep the 1.5 kΩ continuity check before the module is fitted. If that reading is open, do not fit U2. |
| Reverse polarity at J1 | D1 clamps a reversed input near −0.7 V to −1.2 V. That protects the Pololu modules. It is below the INA226 −0.3 V absolute minimum. A series diode is not fitted. | If J1 is ever reversed, replace U3 before the next power-up. |
| Pi unpowered while 20 V is present | The 5 V rail comes up without the Pi once VIN is high enough. The motor buck stays off because of R2. U3 is unpowered until the Pi supplies 3V3. | With the Pi unplugged and 20 V present, confirm 6 V is off and J8 pin 5 stays below 0.4 V. |
| 5 V drop into the Pi | The module can be 4.80 V. The cable and the two USB-C connectors drop more. | Do bring-up step 12. Use the short 5 A cable. |
| CC advertises 3 A | 10 kΩ Rp is the USB-C 3 A advertisement. The Pi 5 USB ports stay at 600 mA unless the firmware override is set. | Confirm `usb_max_current_enable=1` before plugging USB devices into the Pi. |
| Fuse interrupt rating | 0454005.NR interrupts 50 A at 125 V DC and 300 A at 32 V DC. That is lower than the old cartridge fuse. The bank and the cable are the practical fault limit. | If a short on the 20 V rail does not open F1 and the bank does not shut off, stop and disconnect the bank. |
| Input TVS clamp versus the INA226 | SMCJ24A stands off 24 V, so it stays off at 21 V. Its 38.9 V clamp is above the INA226 36 V operating range and below the 40 V absolute maximum. SMCJ22A stands off 22 V, close to a 21 V rail. | After any event that opens F1 or trips the bank, measure U3 and replace it if the 20 V reading is wrong. |
| No watchdog | A hung Pi that leaves GPIO17 high leaves the motor buck on. The E-STOP still removes motor power. | Confirm the E-STOP opens J7 with GPIO17 held high. |
| Unkeyed Pololu sockets | A reversed module shorts rails. The VRP key blocks a 180 degree reversal. It does not replace the continuity check. | Continuity-check orientation before the first power-up. |

## Review commands

KiCad 10.0.9:

```bash
kicad-cli sch erc --severity-all --exit-code-violations \
  hardware/power-board-v2/nomad-power-board-v2.kicad_sch
kicad-cli pcb drc --schematic-parity --severity-all --format json \
  --output /tmp/v2-drc.json \
  hardware/power-board-v2/nomad-power-board-v2.kicad_pcb
python3 scripts/check_v2_drc.py /tmp/v2-drc.json
python3 scripts/check_kicad_footprints.py
```

The footprint check needs `kicad-cli` on `PATH`. It fails a blank footprint unless the reference starts with `#`, and it checks the v2 socket pin map. Set `KICAD10_FOOTPRINT_DIR` when the KiCad footprints are not in `/usr/share/kicad/footprints`.

The DRC check allows the unrouted connections. Any other violation, and any schematic-parity issue, fails it.

Open `hardware/power-board-v2/nomad-power-board-v2.kicad_pro` in KiCad 10.0.x.
