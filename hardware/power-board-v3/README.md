# NOMAD power board v3

KiCad 10 project for a low-cost integrated power board. It is a design, not a fabricated or commissioned board. Phase 1 wiring stays in force until a board is built and measured.

v1 is [`hardware/power-board/`](../power-board/). v2 is [`hardware/power-board-v2/`](../power-board-v2/). Both stay unchanged. Open `nomad-power-board-v3.kicad_pro` in KiCad 10.0.x. The PCB is placed and not routed. The owner routes it.

Author: FetaCheese420.

## What this board does

An Anker 737 feeds one on-board USB-C receptacle through a 5 A e-marked cable. CH224A requests 20 V. Both bucks stay off until that 20 V is present. The Pi buck is set to 5.12 V so the OVLO trip can stay near 6.0 V. The Pi rail is delivered at 5 A through a second USB-C receptacle. The motor rail is 6.0 V, current-limited, and feeds an off-board Cytron MDD3A. Pi GPIO17 enables the motor rail. The rail is off when that pin floats or the cable is unplugged.

Out of scope: current or voltage sensing, I2C, watchdog, latch, physical E-STOP, camera turret, and any other GPIO.

## Requirements trace

| ID | Requirement | How it is met |
| --- | --- | --- |
| 1 | USB-C input from Anker 737, request 20 V, bucks off until then | J1 USB4105-GF-A. CH224A CFG1 tied to GND and CFG2/CFG3 left open, which is the 20 V setting `0 1 1`. Q1 and Q6 stay off until CH224A PG is low. TPS56637 and LMR33630 UVLO dividers start near 17 V to 18 V, so a 5 V attach and a 15 V fallback cannot start either buck. |
| 2 | Pi rail about 5.1 V, 5 A, on-board USB-C | U2 TPS56637 set to 5.12 V. U4 TPS259470 passes the rail to J2. J2 CC1 and CC2 each have a 10 kΩ Rp to +5V1_PI, which advertises 3 A only. The Pi needs `PSU_MAX_CURRENT=5000` and a short 5 A e-marked cable from J2 to the Pi. |
| 3 | Motor rail 6 V, 3 A, current-limited, stall must not collapse the Pi rail or trip the input | U3 LMR33630. High-side peak current limit is 3.85 A min, 4.5 A typ, 5.05 A max. Low-side valley limit is 2.9 A min, 3.5 A typ, 4.1 A max. Overload is cycle-by-cycle current limit. Hiccup starts only if FB falls below about 0.4 V. A dual stall can stay in sustained current limit with the 6 V rail sagging. Firmware caps motor duty at 50%. The Pi rail stays up because the motor buck has its own current limit. |
| 4 | GPIO17 enables the motor rail, default off, the board does not put more than 3.3 V on the GPIO, ground on the same connector | J4 pin 1 is GPIO17, pin 2 is GND. R33 holds Q5 off when the pin floats, and Q4 then holds EN_MOT low. R32 is 1 kΩ in series between GPIO17 and the Q5 base. The board does not source a voltage onto GPIO17. There is no GPIO clamp. |
| 5 | Input fuse, and Pi-rail overvoltage protection | F1 is a 5 A, 125 V DC fuse ahead of the TVS. U4 disconnects +5V1_PI when +5V1_PRE rises through about 5.81 V to 6.03 V. D4 SMCJ6.5A clamps the LC ring on +5V1_PRE. A stiff sustained high-side short can exceed the D4 pulse current before F1 opens. |
| 6 | A few status LEDs | D10, D11, and D12 are KT-0603R red LEDs. D10 lights when CH224A PG is low. D11 lights when the Pi rail is up. D12 lights when the motor rail is up. |
| 7 | Under EUR 50 in components | `bom.csv` totals 17.56 USD, about 16.47 EUR, for 83 parts at the 2026-12-30 small-quantity prices. PCB and shipping are excluded. |
| 8 | Board at most 85 × 56 mm | Outline is 80 × 52 mm. The PCB is 4 layers, 1.6 mm. |

## Power flow

```mermaid
flowchart LR
  bank["Anker 737"] --> j1["J1 USB-C sink"]
  j1 --> f1["F1 5 A"]
  f1 --> tvs["D1 TVS2200DRVR"]
  tvs --> pd["U1 CH224A 20 V"]
  pd --> sw["Q1 and Q6 back-to-back load switch, gated by PD_PG"]
  sw --> piBuck["U2 TPS56637 5.12 V"]
  sw --> motBuck["U3 LMR33630 6.0 V"]
  piBuck --> efuse["U4 TPS259470 OVLO"]
  efuse --> j2["J2 Pi USB-C"]
  motBuck --> j3["J3 MDD3A"]
  gpio["J4 GPIO17"] --> motBuck
```

## Input and PD

J1 VBUS goes to F1, then VIN_PD. D1 is the genuine TI TVS2200DRVR, LCSC C523793. LCSC stock was 0 on 2026-12-30. JLCPCB stock was 379, at 1.888 USD for 1 to 9 pieces. The TI datasheet gives VRWM 22 V and a maximum clamp of 28.35 V at 35 A, 8/20 µs, 125 °C. Pins 1–3 and the exposed pad are GND. Pins 4–6 are the protected input. The WSON-6 footprint matches that pin grouping.

The clamp is below the CH224A VBUS/CC absolute maximum of 32 V and the DMP4015SSS 40 V rating. Margin from 28.35 V to 40 V is 11.65 V. The combined case of a TVS surge and a buck high-side short is outside this review. The clamp is above the TPS259470 28 V absolute maximum, which is why U4 is on the Pi rail and not on VBUS.

At 88% efficiency, continuous input current is about 2.48 A for 5.12 V at 5 A plus 6.0 V at 3 A. F1 is 5 A, and 75% derating leaves 3.75 A, above that figure. The fuse is ahead of the TVS, so a shorted TVS opens the fuse.

CH224A pin 1 VHV and pin 8 VBUS are both on VIN_PD. C1 is 1 µF from VIN_PD to GND. DP and DM are left open because their absolute maximum is 3.8 V. PG is open-drain and active low. R2 pulls PG up to the local 3.3 V rail.

Attach capacitance on VIN_PD is C1 plus the TVS and the load-switch Coss, well under the USB-C 10 µF limit. The buck input capacitors sit behind Q1 and Q6. The pair stays off until PD_PG is low. Buck UVLO does not disconnect those capacitors, so the load switch is required.

Q1 and Q6 are Diodes DMP4015SSS-13, LCSC C508210, 40 V, VGS ±25 V, SO-8. LCSC stock was 6115 on 2026-12-30. They are a common-source pair. Q1 pins 1–3 are the source on PFET_S and pins 5–8 are the drain on VIN_PD. Q6 pins 1–3 are the source on PFET_S and pins 5–8 are the drain on VIN_20. The body diodes oppose, so VIN_20 cannot feed VIN_PD through a single body diode. R6 33.0 kΩ and C4 220 nF sit from the shared gate to PFET_S. R7 47 kΩ goes to Q2. The gate is pulled toward the common source, so the same drive works when VIN_PD is the higher side and when VIN_20 is the higher side. There is no resistor from the gate network to VIN_PD. C2 is a capacitor from the gate to VIN_20 and does not make a DC path back to J1. At 20 V the resistor divider puts on-state VGS near −8.2 V. The ngspice on-state value was −7.8 V. At the 28.35 V clamp the divider puts VGS near −11.6 V, inside the ±25 V rating. Two FETs in series double the on-resistance. The 11 mΩ maximum is specified at −10 V. At about −7.8 V the resistance is higher. The −4.5 V maximum is 15 mΩ, so 30 mΩ for the pair is the bound used here. At 3 A that drop is about 0.09 V.

C2 is 10 nF from the shared gate to VIN_20. C4 is 220 nF from the shared gate to PFET_S. There is no resistor from the gate network to VIN_PD. Q1 VGS(th) is −1.5 V to −2.5 V. The datasheet gives typical Crss 526 pF and Ciss 4234 pF, with no maximum.

Q2 is MMBT3904. When PG is low, Q3 is off and the R5/R9/R8 divider puts about 2.10 V on the Q2 base. Base current is about 39 µA. With R6 at 33.0 kΩ, the simulated on-state gate is about 12.2 V, so R7 carries about 255 µA and the forced beta is about 6.5. Q2 saturates. BSS138 was not used: the same divider leaves its gate at 2.10 V, and the BSS138 RDS(on) points are specified only at 4.5 V and 10 V.

ngspice used Vth −1.5 V, those typical capacitances, a 40 µF bank on VIN_20, and an open Q2 collector while the pair was commanded off. A 0 V to 20 V attach in 1 µs peaked at |VGS| 0.86 V. VIN_20 stayed at 5 mV. Attach current peaked at 0.21 A. A 5 V to 20 V ramp peaked at |VGS| 0.65 V, and VIN_20 stayed near 0 V. With C4 at −10%, C2 at +10%, and Crss at 1.0 nF, the 20 V attach peaked at |VGS| 1.07 V and VIN_20 stayed at 6 mV. Turn-on into the discharged bank peaked at 1.83 A, and |VGS| reached 7.8 V. After the pair had turned off and VIN_20 had fallen to 0 V, a re-enable peaked at 1.83 A and VIN_20 returned to 19.96 V. With VIN_PD held at 0 V and VIN_20 raised to 12 V while the pair was off, VIN_PD stayed at 0 V and the common source sat near 11.5 V. Commanding the pair on in that reverse condition raised |VGS| and the pair conducted. The off command is what blocks back-feed. Turn-off is set by R6 and C4. After the off command, |VGS| fell to 1.5 V in about 17 ms, and VIN_20 was near 0 V by 24 ms after that command. R6 was 100 kΩ in the earlier placement. That value left |VGS| above 1.5 V for about 60 ms, and VIN_20 was still about 19.8 V 34 ms after the off command. 33.0 kΩ keeps the attach peak below the −1.5 V threshold and shortens that window. 22 kΩ turns off sooner, but the on-state |VGS| falls to about 6.2 V, closer to the 4.5 V RDS(on) point. Measure VIN_20, the shared VGS, and the input current on the first board.

The local 3.3 V rail is VIN_PD through R1, a 1.50 kΩ 2512 resistor, into D3 BZX84C3V3. At 20 V the resistor dissipates about 0.19 W. At 28.35 V it dissipates about 0.42 W, which is why R1 is a 1 W 2512. This is a zener bias rail, not a guaranteed 3.3 V supply. At a 5 V attach the zener current is only about 1 mA, so 3V3_PD can sit near 2.6 V to 3.1 V. The BZX84C3V3 limits are specified at 5 mA. Q3 still has base current at that voltage: R3 47 kΩ and R4 100 kΩ leave the base above 1.5 V, and the collector current is only about 55 µA.

CH224A falls back to the next lower voltage when 20 V is unavailable. A secondary note says PG asserts only after the requested voltage is reached. The datasheet extract does not confirm PG behavior on fallback, and it does not give a PG sink-current figure. The UVLO dividers are set so a 15 V fallback cannot start either buck even if PG turns Q1 on. Bring-up checks PG at 5 V attach, at a 15 V fallback, and after a 20 V contract.

## Pi rail

U2 feedback is R20 76.8 kΩ 0.1% and R21 10.2 kΩ 0.1%. With the TPS56637 0.6 V reference, VOUT = 0.6 × (1 + 76.8/10.2) = 5.118 V. Over the −40 °C to 150 °C reference range 0.591 V to 0.609 V and the 0.1% resistors, the rail is about 5.032 V to 5.204 V. MODE is left open, which selects forced PWM. The Pi is not a regenerative load, and U4 blocks reverse current from the Pi, so FCCM is acceptable.

1% resistors are not enough for this window. With 1% parts the rail window and the OVLO window both widen, and the recovery margin and the 6.05 V trip limit no longer both hold. The feedback, OVLO, and EN dividers therefore stay at 0.1%.

Drop budget, using the same 15 mΩ copper budget and 40 mΩ short-cable budget as before. Typical cases use the 5.118 V setpoint and the TPS259470 typical RON of 28.2 mΩ, specified at 12 V, 3 A, and 25 °C. Worst cases use the 5.032 V rail minimum and the 45 mΩ maximum, specified at 3 A from −40 °C to 125 °C. The datasheet does not give a 5 A maximum, so 45 mΩ is the worst-case figure at 5 A as well. These drops are a budget, not a measurement.

| Case | U4 drop | Copper drop | J2 | Cable drop | Pi inlet |
| --- | --- | --- | --- | --- | --- |
| Typical, 5 A | 0.141 V | 0.075 V | 4.90 V | 0.200 V | 4.70 V |
| Worst case, 5 A | 0.225 V | 0.075 V | 4.73 V | 0.200 V | 4.53 V |
| Typical, 3 A | 0.085 V | 0.045 V | 4.99 V | 0.120 V | 4.87 V |
| Worst case, 3 A | 0.135 V | 0.045 V | 4.85 V | 0.120 V | 4.73 V |
| Typical, 2 A | 0.056 V | 0.030 V | 5.03 V | 0.080 V | 4.95 V |
| Worst case, 2 A | 0.090 V | 0.030 V | 4.91 V | 0.080 V | 4.83 V |

The Pi 5 undervoltage warning is near 4.63 V. The worst-case 5 A inlet is about 4.53 V, below that warning. Typical 5 A and both 2 A and 3 A cases stay above it. Measure J2 and the Pi inlet at 2 A, 3 A, and 5 A.

No-load rail maximum is 5.204 V, under the USB 5.5 V limit for a 5 V rail. A 5.15 V to 5.20 V setpoint was checked and not used. With the TPS259470 OVLO spread and 0.1% resistors, that rail maximum needs a recovery voltage near 5.38 V, and the same divider then trips near 6.13 V, above the 6.05 V limit.

OVLO rising threshold is 1.183 V to 1.223 V. OVLO falling threshold is 1.076 V to 1.116 V. R43 39.2 kΩ 0.1% and R44 10.0 kΩ 0.1% recover at about 5.286 V to 5.500 V and trip at about 5.811 V to 6.027 V. Typical recovery is 5.363 V and typical trip is 5.904 V. Worst-case recovery stays 0.082 V above the 5.204 V rail maximum, so a transient trip releases when the rail returns. Trip minimum stays 0.608 V above the rail maximum. The worst-case trip is 6.027 V. The Pi 5 datasheet does not publish an absolute-maximum VIN. The Pi 4 datasheet lists 6.0 V. U4 opens on that trip, and D4 clamps the rail if the fault continues to rise.

R24 20.0 kΩ and C17 100 pF are the TPS56637 Table 4 feedforward network, in series from +5V1_PRE to FB_5V. R8 is already the Q2 base pull-down, so the feedforward resistor is R24.

U2 UVLO is R22 133 kΩ and R23 10.0 kΩ, both 1%. EN rising is 1.18 V typical and 1.26 V maximum. The rising minimum is not specified in the TPS56637 table. Nominal start is about 16.9 V to 18.0 V. At 19.0 V, worst-case EN with 1% resistors is about 1.30 V, above 1.26 V. At 15.75 V, worst-case EN is about 1.12 V, below the typical rising threshold. A unit whose rising threshold is below 1.12 V could still start. That residual is unverified.

L1 is IHLP3232DZER3R3M01, 3.3 µH. Output capacitors are three GRM32ER71E226KE15L, 22 µF 25 V 1210. The TPS56637 datasheet says two of these capacitors give 31.08 µF effective at 5 V DC bias. Three therefore give about 46.6 µF at 5 V, inside the Table 4 range of 20 µF to 100 µF effective. At 5.12 V the effective value is a little lower than at 5 V and still above 20 µF. The Murata curve itself was not exported. Confirm Cout on the bench if the loop looks under-damped.

U4 is TPS259470A, the OVLO disconnect version. It is not the TPS259472 clamp version. EN/UVLO recommended maximum is 5.0 V. Absolute maximum is 6.5 V. The 5.0 V recommended limit applies in normal operation. R41 29.4 kΩ 0.1% and R42 10.0 kΩ 0.1% reach the 1.223 V rising maximum at 4.826 V on +5V1_PRE, 0.206 V below the 5.032 V rail minimum. At the 5.204 V rail maximum, EN is about 1.32 V, inside the 5.0 V recommended maximum. During a fault with 21 V on +5V1_PRE, EN is at most 5.338 V, above the 5.0 V recommended maximum and 1.16 V below the 6.5 V absolute maximum. OVLO at the 5.204 V rail maximum is about 1.06 V, inside the 0.5 V to 1.5 V recommended range. OVLO at 21 V is about 4.27 V, under the 6.5 V absolute maximum.

D5 B340A-13-F, LCSC C85098, anode to GND and cathode to +5V1_PI, sits at U4 OUT. The TPS259470 datasheet asks for that Schottky so a cable short does not pull OUT below −0.3 V, or below −0.8 V for a pulse under 1 µs. B340A VF is 0.50 V maximum at 3 A. The typical curve is already above 0.3 V below 1 A, and near 0.8 V at 20 A. The fast-trip peak can reach 22.2 A, so the negative pulse can sit near the −0.8 V pulse rating. The diode limits the excursion. It does not prove the pin stays inside −0.3 V.

R40 549 Ω sets the current limit. The datasheet ILIM range for that resistor is 5.40 A to 6.60 A. That range is kept so the Pi can draw 5 A. The top of the range is above the J2 5 A contact rating and above the U4 5.5 A recommended continuous current. At 5 A and 45 mΩ, dissipation is about 1.13 W. The 41.7 °C/W figure is a 4-layer number. DVDT is C40 3.3 nF. ITIMER is C43 2.2 nF. AUXOFF and FLT are left open.

A TPS56637 high-side short pulls +5V1_PRE toward VIN_20. U4 opens after OVLO. The datasheet gives 1.2 µs typical and no maximum. After U4 opens, L1 and C13–C15 ring. ngspice started from 5.118 V and 5 A, closed the short at 1 µs, opened U4 1.2 µs after +5V1_PRE crossed the 6.027 V worst-case trip, and used 15 µF effective for the three 22 µF capacitors at high bias. L1 was 3.3 µH with 17.7 mΩ. The stiff source holds VIN_20 at 20 V or 21 V. The realistic source is a cable-fed PD supply: 50 mΩ cable, 30 mΩ for the Q1 and Q6 pair, a 5 A current limit, and the installed 40.2 µF on VIN_20. DC-bias derating of those capacitors is not modeled.

With no TVS and the stiff source, +5V1_PRE peaked at 34.40 V from 20 V and 36.26 V from 21 V. Those peaks exceed the U4 IN absolute maximum of 28 V, the EN and OVLO absolute maximum of 6.5 V, and the 25 V capacitor rating. With no TVS and the realistic source, the peaks were 27.60 V and 28.98 V. The 21 V realistic peak is still above 28 V, and EN still exceeds 6.5 V.

D4 is Littelfuse SMCJ6.5A, LCSC C3720645, DO-214AB, cathode on +5V1_PRE and anode to GND. LCSC stock was 453 on 2026-12-30. The listing gives VRWM 6.5 V, breakdown 7.22 V, clamp 11.2 V, IPP 134 A, and 1500 W at 10/1000 µs. The Littelfuse SMCJ table gives VBR 7.22 V to 7.98 V at 10 mA, VC 11.2 V, and IPP 134.0 A. VRWM is 6.5 V, so D4 stays off at the normal rail and at the OVLO trip. The ngspice model uses a 7.6 V knee and a slope that reaches 11.2 V at 134 A. It is not a vendor SPICE deck.

With that model and the stiff source, +5V1_PRE was 8.74 V and 42.5 A at 12 µs from 20 V, and 8.82 V and 45.4 A at 12 µs from 21 V. At 15 µs the same cases were 8.97 V and 51.2 A, and 9.07 V and 54.7 A. Those currents are inside the 134 A pulse rating. The rail did not stop there. TVS current crossed 134 A at 59 µs from 20 V and at 52 µs from 21 V. At 80 µs the stiff model was 11.73 V and 154 A, and 12.06 V and 166 A. EN and OVLO stay under 6.5 V in the stiff TVS model, and the load side reached about 6.38 V for a few microseconds before U4 opened.

With the realistic source and D4, +5V1_PRE peaked at 8.70 V and 40.9 A from 20 V, and 8.78 V and 43.8 A from 21 V. VIN_20 fell to −0.65 V and −1.35 V. After that collapse, +5V1_PRE rang to −1.79 V and −2.47 V. The model has no low-side body diode on SW. U2 VIN absolute minimum is −0.3 V, so the VIN_20 dip is outside that rating in this model. EN and OVLO absolute minimum is −0.3 V, and the negative PRE ring pulls those pins below −0.3 V through the dividers. By 80 µs the realistic rail was about 7.55 V and TVS current was near zero. A 5 A source limit means F1 may not open.

D4 limits the first ring. It is not a continuous clamp for a stiff sustained short. What this does not cover: a short inside U4 itself, and a fault that holds U4 on.

J2 plugs into the Pi 5 USB-C power inlet. Use a short 5 A e-marked cable. Power the Pi only through J2. Do not connect a second supply to that same inlet, and do not feed the Pi from the GPIO header, while J2 is connected.

Pi 5 configuration, from the Raspberry Pi documentation for `PSU_MAX_CURRENT`: the property is Pi 5 only. If set, firmware skips USB-PD negotiation and assumes the supply can deliver that current. Typical values are 3000 or 5000. Set it with `sudo rpi-eeprom-config --edit`, add `PSU_MAX_CURRENT=5000`, and reboot. Without that override, a 10 kΩ Rp source is treated as a 3 A supply and the Pi limits USB port current. `PSU_MAX_CURRENT=5000` does not negotiate a 5 A contract. J2 still advertises 3 A. The setting is an explicit override, and the short 5 A cable is required with it.

## Motor rail

U3 feedback is R30 100 kΩ and R31 20.0 kΩ. LMR33630 VFB is 0.985 V to 1.015 V, 1.000 V typical. Nominal VOUT = 1.000 × (1 + 100/20.0) = 6.00 V. RFBT is the datasheet recommended 100 kΩ. Recommended output current is 0 A to 3 A.

L2 is IHLP4040DZER100M5A, 10 µH, Isat 8.5 A, Irms 6.5 A, DCR 30.9 mΩ, LCSC C511353. The datasheet asks for 20% to 40% inductor ripple, with 30% as the usual choice. At 20 V to 6 V, 400 kHz, and 3 A, 10 µH gives about 1.05 A ripple, about 35%. Peak current is about 3.53 A, below the 3.85 A minimum high-side limit. Isat 8.5 A is above the 5.05 A maximum peak limit.

Output capacitors are four of the same 22 µF 1210 parts, 88 µF nominal. At 6 V the effective value is lower than at 5 V. Using the same 5 V figure of 15.54 µF per capacitor as a conservative stand-in, four capacitors are about 62 µF. The LMR33630 5 V example uses a 4 × 22 µF bank. The MDD3A datasheet gives no bulk-capacitor value.

Overload behavior, from the LMR33630 datasheet: cycle-by-cycle current limit is used for overloads. Hiccup is used for sustained short circuits, and it starts when FB falls below about 0.4 V. The minimum average current limit is about (3.85 + 2.9) / 2 = 3.375 A. Two motors at 2.3 A stall are 4.6 A, above that limit. The rail can then sag and stay in current limit. It does not necessarily enter the 94 ms hiccup cycle. Firmware caps motor duty at 50%, which reduces stall current, but the hardware claim is sustained current limit, not guaranteed hiccup. Measure one-motor and two-motor stall current, rail voltage, and input current.

D2 SMAJ6.5A cathode is on +6V, anode to GND. The symbol is unidirectional. VRWM is 6.5 V, breakdown is 7.22 V to 7.98 V, and the clamp is 11.2 V at 35.7 A. That clamp is below the MDD3A 16 V absolute maximum. At 11.2 V, LMR FB is about 1.87 V, under the 5.5 V FB absolute maximum. The LMR33630 light-load mode is diode emulation, so the buck does not sink reverse current as a forced-PWM buck can.

D6 B340A-13-F anode is on +6V and cathode is on VIN_20. It gives regen current a path around the U3 high-side body diode. It does not keep SW within VIN+0.3 V. The LMR33630 SW absolute maximum is VIN+0.3 V. B340A VF is 0.50 V maximum at 3 A, and the typical curve is already above 0.30 V below 1 A. A Schottky from SW to VIN would conduct during normal switching, because SW sits at VIN while the high-side FET is on. When VIN_20 has collapsed and the motors regenerate, SW can sit near the motor-rail voltage, which is above VIN+0.3 V. Q1 and Q6 block that voltage from J1 VBUS. The SW limit is not fully met.

Regen estimate: a 2 kg rover at 1 m/s has 1.0 J of kinetic energy. That is an upper bound on the energy a stop can return. The ceramic bank absorbs well under 1 mJ before D2 starts to conduct. If the stop takes 0.2 s, the average power is about 5 W. D2 then has to take most of the returned energy. The SMAJ pulse rating is not a proof that 1 J of repeated braking is safe. On bring-up, brake from a low speed and reverse direction, scope +6V at J3, and confirm the peak stays under 16 V and D2 is not hot.

Motor UVLO uses the LMR33630 precision enable. R34 133 kΩ and R35 10.0 kΩ divide VIN_20 onto EN_MOT. EN rising is 1.20 V to 1.26 V, so the buck starts between about 17.2 V and 18.0 V. At 15.75 V, EN is about 1.10 V and the buck stays off. At 20 V, EN is about 1.40 V. At 28.35 V, EN is about 1.98 V, inside the EN absolute maximum of VIN+0.3 V.

EN is not driven directly by GPIO17. R33 holds Q5 off when GPIO17 floats or is low. Q5 off lets R37 turn Q4 on, and Q4 holds EN_MOT low. GPIO17 high turns Q5 on, Q5 turns Q4 off, and EN_MOT follows the UVLO divider. The rail therefore stays off until both VIN_20 is near 17 V and GPIO17 is high.

J3 pin 1 is +6V. J3 pin 2 is GND. Use wire rated for the current-limit range. The terminal wire openings face the top edge.

## Pinout

| Connector | Pin | Net |
| --- | --- | --- |
| J1 | A4 A9 B4 B9 | VBUS from the power bank |
| J1 | A5 | CC1 |
| J1 | B5 | CC2 |
| J1 | A1 A12 B1 B12 SH | GND |
| J2 | A4 A9 B4 B9 | +5V1_PI |
| J2 | A5 | PI_CC1, 10 kΩ to +5V1_PI |
| J2 | B5 | PI_CC2, 10 kΩ to +5V1_PI |
| J2 | A1 A12 B1 B12 SH | GND |
| J3 | 1 | +6V to MDD3A VB+ |
| J3 | 2 | GND to MDD3A VB- |
| J4 | 1 | GPIO17 |
| J4 | 2 | GND |

J1 D+/D−/SBU and J2 D+/D−/SBU are not connected.

## Bring-up

1. With the board unpowered, check F1, D2 and D4 cathode bands, D5 and D6 polarity, and the Q1 and Q6 pin-1 markings against the silk.
2. Power J1 from a current-limited 5 V supply. VIN_PD should be about 5 V. VIN_20, +5V1_PI, and +6V should stay near 0 V. D10 should be off. Measure 3V3_PD and the PG pin.
3. Connect the Anker 737 and the 5 A cable. After negotiation, VIN_20 should be about 20 V and D10 should light. Scope VIN_PD and VIN_20 during the 5 V to 20 V ramp and confirm Q1 and Q6 stay off until PG is low. +5V1_PRE should be about 5.12 V. +5V1_PI should be a little lower. D11 should light. +6V should stay off while J4 is open.
4. If a 15 V fallback supply is available, confirm both bucks stay off.
5. Set `PSU_MAX_CURRENT=5000` before expecting 5 A from the Pi. Use a short 5 A e-marked cable from J2 to the Pi.
6. At 2 A, 3 A, and 5 A, measure +5V1_PRE, J2, and the Pi inlet. Confirm the copper drop is inside the 15 mΩ budget.
7. Set J4 pin 1 to 3.3 V. +6V should rise to about 6.0 V and D12 should light. Remove the 3.3 V. +6V should fall. Confirm GPIO17 stays at or below 3.3 V.
8. With the motor rail on, stall one motor and confirm the Pi rail stays up. A dual stall should enter sustained current limit. The input fuse should not open. Record whether the motor rail hiccups or holds a sagged voltage.
9. Brake and reverse at low speed. Scope +6V and confirm the peak stays under 16 V.
10. After a 5 A soak, measure case or board temperature at U2, U3, and U4.
11. Power the Pi only through J2. Leave the Pi USB-C inlet free of any second supply while J2 is connected.

Do not inject a bench supply into +5V1_PRE while J1 is unpowered. That voltage back-feeds U2 and, through the load switch, can reach J1.

## Known limitations

- The board has not been built. Thresholds, inrush, thermals, stall behavior, and the high-side-short peak are calculations or simulations.
- Motor continuous rating is 3 A. A dual stall at 4.6 A is an overload. The rail current-limits. Hiccup is guaranteed only if FB falls below about 0.4 V.
- U4 OVLO protects the Pi only while U4 itself still works. OVLO delay is specified as 1.2 µs typical, with no maximum.
- U4 current limit at 549 Ω can reach 6.60 A, above the J2 5 A rating and the U4 5.5 A continuous rating.
- J2 advertises 3 A. `PSU_MAX_CURRENT=5000` is an override, not a 5 A advertisement.
- D1 protects the 20 V input. D4 clamps the first ring on +5V1_PRE. Neither part is a continuous clamp for a sustained short.
- TPS56637 rising EN minimum and numeric load-release overshoot are not in the datasheet.
- CH224A PG sink current is not stated in the extracted datasheet. D10 is a KT-0603R with R60 at 680 Ω, about 1.0 mA to 2.2 mA if PG can sink that current.
- A Schottky on +6V does not keep LMR33630 SW within VIN+0.3 V during regen with VIN_20 low.
- After PG releases, the load switch stays enhanced for about 17 ms in the ngspice model. Back-feed is blocked after that turn-off, not at the instant PG changes.
- A stiff sustained U2 high-side short can exceed the D4 pulse current before F1 opens. With the cable-fed 5 A source, the first ring stays inside the D4 pulse current, and VIN_20 and +5V1_PRE ring below the U2 and U4 pin minimums in the model.
- Whether CH224A asserts PG on a 15 V fallback is not confirmed in the datasheet. UVLO is set so 15.75 V cannot start the bucks if the rising threshold is at or above the typical value.
- The TPS56637 datasheet gives 31.08 µF effective for two of the chosen capacitors at 5 V. The Murata DC-bias curve was not exported.
- 4-layer thermals still need a soak test. The datasheet RθJA figures are comparison values.
- MDD3A local bulk beyond the ceramic bank is not specified by Cytron.
- Several passive prices in `bom.csv` are estimates, and some passive MPNs are still unlocked.
- The PCB is placed, not routed. USB receptacle noses sit at the left and right edges so a plug can mate.
- The local USB4105 footprint shortens the GND pads so NPTH-to-pad clearance is 0.210 mm, above the JLCPCB 0.20 mm minimum. Project hole clearance is 0.20 mm.
- Hand assembly of the VQFN and WSON parts is possible but awkward. JLCPCB SMT is the cheaper and more reliable assembly path. J3, J4, and the fuse can be hand-soldered if the assembler does not fit them.

## Layout notes

Connectors are on the edges: J1 left, J2 right, J3 on the top edge with the wire openings outward, J4 on the right. J1 and J2 mating faces sit on the board edges. `scripts/check_usb_c_orientation.py` checks that. U3 has its input capacitors and boot capacitor beside the IC. U2 boot capacitor C16 stays beside U2. U2 input capacitors C10, C11, and C12 sit below Q6 on VIN_20. Put D2 near J3. D4 and D5 sit below U4. D1 sits at the input, after F1. Q6 sits directly below Q1, and C2 and C4 stay beside that pair. C10, C11, and C12 moved down to clear Q6 and remain on VIN_20. Keep the common source and the shared gate short when routing. Route the Pi 5 A path and the motor path on wide copper, and keep that path inside the 15 mΩ budget. Use In1 and In2 as ground planes. The owner does the routing in KiCad 10.0.9. The board is 4 layers, 1.6 mm, with the JLCPCB JLC04161H-7628 stack: 1 oz outer copper, 0.5 oz inner copper. U4 uses the TI RPW0010A land pattern from drawing 4225183/A. No KiCad library footprint uses that package name.

## Checks

```bash
kicad-cli sch erc --severity-error --exit-code-violations \
  hardware/power-board-v3/nomad-power-board-v3.kicad_sch
kicad-cli pcb drc --severity-error --exit-code-violations \
  hardware/power-board-v3/nomad-power-board-v3.kicad_pcb
python3 scripts/check_kicad_footprints.py
python3 scripts/check_usb_c_orientation.py
```

Unconnected items are warnings because the board is not routed.
