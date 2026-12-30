# NOMAD power board v3

KiCad 10 project for a low-cost integrated power board. It is a design, not a fabricated or commissioned board. Phase 1 wiring stays in force until a board is built and measured.

v1 is [`hardware/power-board/`](../power-board/). v2 is [`hardware/power-board-v2/`](../power-board-v2/). Both stay unchanged. Open `nomad-power-board-v3.kicad_pro` in KiCad 10.0.x. The PCB is placed and not routed. The owner routes it.

Author: FetaCheese420.

## What this board does

An Anker 737 feeds one on-board USB-C receptacle through a 5 A e-marked cable. CH224A requests 20 V. Both bucks stay off until that 20 V is present. The Pi buck is set to 5.32 V so the Pi still sees a sensible voltage after the eFuse, copper, and a short cable. The Pi rail is delivered at 5 A through a second USB-C receptacle. The motor rail is 6.0 V, current-limited, and feeds an off-board Cytron MDD3A. Pi GPIO17 enables the motor rail. The rail is off when that pin floats or the cable is unplugged.

Out of scope: current or voltage sensing, I2C, watchdog, latch, physical E-STOP, camera turret, and any other GPIO.

## Requirements trace

| ID | Requirement | How it is met |
| --- | --- | --- |
| 1 | USB-C input from Anker 737, request 20 V, bucks off until then | J1 USB4105-GF-A. CH224A CFG1 tied to GND and CFG2/CFG3 left open, which is the 20 V setting `0 1 1`. Q1 stays off until CH224A PG is low. TPS56637 and LMR33630 UVLO dividers start near 17 V to 18 V, so a 5 V attach and a 15 V fallback cannot start either buck. |
| 2 | Pi rail about 5.1 V, 5 A, on-board USB-C | U2 TPS56637 set to 5.32 V. U4 TPS259470 passes the rail to J2. The higher setpoint covers the drop in U4, the copper budget, and a short cable. J2 CC1 and CC2 each have a 10 kΩ Rp to +5V1_PI, which advertises 3 A only. The Pi needs `PSU_MAX_CURRENT=5000` and a short 5 A e-marked cable from J2 to the Pi. |
| 3 | Motor rail 6 V, 3 A, current-limited, stall must not collapse the Pi rail or trip the input | U3 LMR33630. High-side peak current limit is 3.85 A min, 4.5 A typ, 5.05 A max. Low-side valley limit is 2.9 A min, 3.5 A typ, 4.1 A max. Overload is cycle-by-cycle current limit. Hiccup starts only if FB falls below about 0.4 V. A dual stall can stay in sustained current limit with the 6 V rail sagging. Firmware caps motor duty at 50%. The Pi rail stays up because the motor buck has its own current limit. |
| 4 | GPIO17 enables the motor rail, default off, the board does not put more than 3.3 V on the GPIO, ground on the same connector | J4 pin 1 is GPIO17, pin 2 is GND. R33 holds Q5 off when the pin floats, and Q4 then holds EN_MOT low. R32 is 1 kΩ in series between GPIO17 and the Q5 base. The board does not source a voltage onto GPIO17. There is no GPIO clamp. |
| 5 | Input fuse, and Pi-rail overvoltage protection | F1 is a 5 A, 125 V DC fuse ahead of the TVS. U4 disconnects +5V1_PI when +5V1_PRE rises through about 5.60 V to 5.81 V. That covers a TPS56637 high-side short that lifts the buck output. It does not cover a short that also destroys U4, and it is not a clamp. |
| 6 | A few status LEDs | D10 lights when CH224A PG is low. D11 lights when the Pi rail is up. D12 lights when the motor rail is up. |
| 7 | Under EUR 50 in components | `bom.csv` totals 16.10 USD, about 15.10 EUR, for 77 parts at the 2026-12-30 small-quantity prices. PCB and shipping are excluded. |
| 8 | Board at most 85 × 56 mm | Outline is 80 × 52 mm. The PCB is 4 layers, 1.6 mm. |

## Power flow

```mermaid
flowchart LR
  bank["Anker 737"] --> j1["J1 USB-C sink"]
  j1 --> f1["F1 5 A"]
  f1 --> tvs["D1 TVS2200DRVR"]
  tvs --> pd["U1 CH224A 20 V"]
  pd --> sw["Q1 load switch, gated by PD_PG"]
  sw --> piBuck["U2 TPS56637 5.32 V"]
  sw --> motBuck["U3 LMR33630 6.0 V"]
  piBuck --> efuse["U4 TPS259470 OVLO"]
  efuse --> j2["J2 Pi USB-C"]
  motBuck --> j3["J3 MDD3A"]
  gpio["J4 GPIO17"] --> motBuck
```

## Input and PD

J1 VBUS goes to F1, then VIN_PD. D1 is the genuine TI TVS2200DRVR, LCSC C523793. LCSC stock was 0 on 2026-12-30. JLCPCB stock was 379, at 1.888 USD for 1 to 9 pieces. The TI datasheet gives VRWM 22 V and a maximum clamp of 28.35 V at 35 A, 8/20 µs, 125 °C. Pins 1–3 and the exposed pad are GND. Pins 4–6 are the protected input. The WSON-6 footprint matches that pin grouping.

The clamp is below the CH224A VBUS/CC absolute maximum of 32 V and the DMP4015SSS 40 V rating. Margin from 28.35 V to 40 V is 11.65 V. The combined case of a TVS surge and a buck high-side short is outside this review. The clamp is above the TPS259470 28 V absolute maximum, which is why U4 is on the Pi rail and not on VBUS.

At 88% efficiency, continuous input current is about 2.53 A for 5.32 V at 5 A plus 6.0 V at 3 A. F1 is 5 A, and 75% derating leaves 3.75 A, above that figure. The fuse is ahead of the TVS, so a shorted TVS opens the fuse.

CH224A pin 1 VHV and pin 8 VBUS are both on VIN_PD. C1 is 1 µF from VIN_PD to GND. DP and DM are left open because their absolute maximum is 3.8 V. PG is open-drain and active low. R2 pulls PG up to the local 3.3 V rail.

Attach capacitance on VIN_PD is C1 plus the TVS and the load-switch Coss, well under the USB-C 10 µF limit. The buck input capacitors sit behind Q1. Q1 stays off until PD_PG is low. Buck UVLO does not disconnect those capacitors, so the load switch is required.

Q1 is a Diodes DMP4015SSS-13, LCSC C508210, 40 V, VGS ±25 V, SO-8. LCSC and JLCPCB both had stock on 2026-12-30. Pins 1–3 are source on VIN_PD, pin 4 is the gate, pins 5–8 are drain on VIN_20. R6 100 kΩ and R7 47 kΩ divide the gate. At 20 V, VGS is about −13.6 V. At the 28.35 V clamp, VGS is about −19.3 V, inside the ±25 V rating.

C2 is 10 nF from the Q1 gate to VIN_20. C4 is 220 nF from the Q1 gate to VIN_PD. C4 is larger than C2, so a rising VIN_PD pulls the gate up with the source instead of letting C2 pull the gate down. Q1 VGS(th) is −1.5 V to −2.5 V, so the smallest turn-on magnitude is 1.5 V. The DMP4015SSS datasheet gives typical Crss 526 pF and Ciss 4234 pF, with no maximum.

ngspice was used with Vth set to −1.5 V, those typical capacitances, and a 40 µF bank on VIN_20. A 0 V to 20 V attach in 1 µs, with Q1 commanded off, peaked at |VGS| 0.90 V and VIN_20 stayed near 0 V. The attach current peak was 0.21 A, which is capacitor charging. A 5 V to 20 V ramp at 30 mV/µs peaked at |VGS| 0.67 V. With C4 at −10%, C2 at +10%, and Crss at 1.0 nF, the same 20 V attach peaked at |VGS| 1.12 V. A 100 nF gate-source capacitor was not enough: the 20 V attach reached 1.84 V and VIN_20 rose to 2.2 V.

Turn-on into the discharged 40 µF bank peaked at 1.23 A inrush, and |VGS| reached 13.5 V, inside the ±25 V rating. After turn-off, C2 and C4 both have a DC path through the gate resistors, so they reset. A re-enable after the drain had discharged peaked at 1.23 A again. The earlier diode circuit left the capacitor midpoint floating. In the same model, that re-enable peaked at 19.5 A. Turn-off is slow because R6 is 100 kΩ and C4 is 220 nF: |VGS| fell through 1.5 V about 50 ms after the gate command opened. Measure VIN_20, Q1 VGS, and the input current on the first board.

The local 3.3 V rail is VIN_PD through R1, a 1.50 kΩ 2512 resistor, into D3 BZX84C3V3. At 20 V the resistor dissipates about 0.19 W. At 28.35 V it dissipates about 0.42 W, which is why R1 is a 1 W 2512. This is a zener bias rail, not a guaranteed 3.3 V supply. At a 5 V attach the zener current is only about 1 mA, so 3V3_PD can sit near 2.6 V to 3.1 V. The BZX84C3V3 limits are specified at 5 mA. Q3 still has base current at that voltage: R3 47 kΩ and R4 100 kΩ leave the base above 1.5 V, and the collector current is only about 55 µA.

CH224A falls back to the next lower voltage when 20 V is unavailable. A secondary note says PG asserts only after the requested voltage is reached. The datasheet extract does not confirm PG behavior on fallback, and it does not give a PG sink-current figure. The UVLO dividers are set so a 15 V fallback cannot start either buck even if PG turns Q1 on. Bring-up checks PG at 5 V attach, at a 15 V fallback, and after a 20 V contract.

## Pi rail

U2 feedback is R20 75.0 kΩ 0.1% and R21 9.53 kΩ 0.1%. With the TPS56637 0.6 V reference, VOUT = 0.6 × (1 + 75.0/9.53) = 5.322 V. Over the −40 °C to 150 °C reference range 0.591 V to 0.609 V and the 0.1% resistors, the rail is about 5.233 V to 5.411 V. MODE is left open, which selects forced PWM. The Pi is not a regenerative load, and U4 blocks reverse current from the Pi, so FCCM is acceptable.

1% resistors are not enough for this window. With 1% parts the same divider is wider, and the U4 enable divider cannot both guarantee turn-on at the lowest rail and keep EN at or below 5.0 V when +5V1_PRE is 21 V. The feedback, OVLO, and EN dividers therefore stay at 0.1%.

Voltage under a 5 A load, using the TPS259470 maximum RON of 45 mΩ. That maximum is specified at 3 A from −40 °C to 125 °C. The datasheet does not give a 5 A maximum, so 45 mΩ is used as the budget figure. Drop in U4 is 0.225 V. The routing budget for copper and contacts from U2 to J2 is 15 mΩ, which is 0.075 V at 5 A. From the 5.233 V rail minimum, J2 is then about 4.93 V. A short cable budget of 40 mΩ adds 0.20 V, so the Pi inlet is about 4.73 V. The Pi 5 undervoltage warning is near 4.63 V. These drops are a budget, not a measurement. Measure J2 and the Pi inlet at 5 A.

No-load rail maximum is 5.411 V, under the USB 5.5 V limit for a 5 V rail. OVLO rising threshold is 1.183 V to 1.223 V. R43 37.4 kΩ 0.1% and R44 10.0 kΩ 0.1% trip at about 5.599 V to 5.806 V. The margin from the 5.411 V rail maximum to the 5.599 V trip minimum is 0.188 V. TPS56637 load-release overshoot is shown on a scope plot and is not given as a number. A 150 mV overshoot on the rail maximum stays below the trip minimum.

U2 UVLO is R22 133 kΩ and R23 10.0 kΩ, both 1%. EN rising is 1.18 V typical and 1.26 V maximum. The rising minimum is not specified in the TPS56637 table. Nominal start is about 16.9 V to 18.0 V. At 19.0 V, worst-case EN with 1% resistors is about 1.30 V, above 1.26 V. At 15.75 V, worst-case EN is about 1.12 V, below the typical rising threshold. A unit whose rising threshold is below 1.12 V could still start. That residual is unverified.

L1 is IHLP3232DZER3R3M01, 3.3 µH. Output capacitors are three GRM32ER71E226KE15L, 22 µF 25 V 1210. The TPS56637 datasheet says two of these capacitors give 31.08 µF effective at 5 V DC bias. Three therefore give about 46.6 µF at 5 V, inside the Table 4 range of 20 µF to 100 µF effective. At 5.32 V the effective value is a little lower and still above 20 µF. The Murata curve itself was not exported. Confirm Cout on the bench if the loop looks under-damped.

U4 is TPS259470A, the OVLO disconnect version. It is not the TPS259472 clamp version. EN/UVLO recommended maximum is 5.0 V. Absolute maximum is 6.5 V. R41 32.4 kΩ 0.1% and R42 10.0 kΩ 0.1% put EN at or below 4.960 V when +5V1_PRE is 21 V. The same divider reaches the 1.223 V rising maximum at 5.193 V on +5V1_PRE, below the 5.233 V rail minimum. D5 is removed because the divider alone stays inside the recommended EN limit. OVLO at 21 V on +5V1_PRE is about 4.4 V, under the 6.5 V absolute maximum. The OVLO recommended range is 0.5 V to 1.5 V during normal regulation. During a high-side short the pin is above that range and still under the absolute maximum.

R40 549 Ω sets the current limit. The datasheet ILIM range for that resistor is 5.40 A to 6.60 A. That range is kept so the Pi can draw 5 A. The top of the range is above the J2 5 A contact rating and above the U4 5.5 A recommended continuous current. At 5 A and 45 mΩ, dissipation is about 1.13 W. The 41.7 °C/W figure is a 4-layer number. DVDT is C40 3.3 nF. ITIMER is C43 2.2 nF. AUXOFF and FLT are left open.

A TPS56637 high-side short can pull +5V1_PRE toward VIN_20. U4 then opens because OVLO is exceeded. OVLO response is 1.2 µs typical. The datasheet does not give a maximum. With 3.3 µH, about 54 µF effective on the two sides of U4, 21 V on the input, and a 5 A starting current, the rail rises about 0.06 V in 1.2 µs. From the 5.411 V rail maximum, J2 is about 5.48 V at that typical delay. A clamp on +5V1_PI is not added, because that estimate stays near the rail voltage. If the delay were 5 µs, the same model gives about 6.5 V at J2. That longer delay is not a datasheet figure. The high-side-short peak stays a calculation. Bring-up checks the OVLO trip with a current-limited bench supply. What this does not cover: a short inside U4 itself, and a fault that holds U4 on.

J2 plugs into the Pi 5 USB-C power inlet. Use a short 5 A e-marked cable. Power the Pi only through J2. Do not connect a second supply to that same inlet, and do not feed the Pi from the GPIO header, while J2 is connected.

Pi 5 configuration, from the Raspberry Pi documentation for `PSU_MAX_CURRENT`: the property is Pi 5 only. If set, firmware skips USB-PD negotiation and assumes the supply can deliver that current. Typical values are 3000 or 5000. Set it with `sudo rpi-eeprom-config --edit`, add `PSU_MAX_CURRENT=5000`, and reboot. Without that override, a 10 kΩ Rp source is treated as a 3 A supply and the Pi limits USB port current. `PSU_MAX_CURRENT=5000` does not negotiate a 5 A contract. J2 still advertises 3 A. The setting is an explicit override, and the short 5 A cable is required with it.

## Motor rail

U3 feedback is R30 100 kΩ and R31 20.0 kΩ. LMR33630 VFB is 0.985 V to 1.015 V, 1.000 V typical. Nominal VOUT = 1.000 × (1 + 100/20.0) = 6.00 V. RFBT is the datasheet recommended 100 kΩ. Recommended output current is 0 A to 3 A.

L2 is IHLP4040DZER100M5A, 10 µH, Isat 8.5 A, Irms 6.5 A, DCR 30.9 mΩ, LCSC C511353. The datasheet asks for 20% to 40% inductor ripple, with 30% as the usual choice. At 20 V to 6 V, 400 kHz, and 3 A, 10 µH gives about 1.05 A ripple, about 35%. Peak current is about 3.53 A, below the 3.85 A minimum high-side limit. Isat 8.5 A is above the 5.05 A maximum peak limit.

Output capacitors are four of the same 22 µF 1210 parts, 88 µF nominal. At 6 V the effective value is lower than at 5 V. Using the same 5 V figure of 15.54 µF per capacitor as a conservative stand-in, four capacitors are about 62 µF. The LMR33630 5 V example uses a 4 × 22 µF bank. The MDD3A datasheet gives no bulk-capacitor value.

Overload behavior, from the LMR33630 datasheet: cycle-by-cycle current limit is used for overloads. Hiccup is used for sustained short circuits, and it starts when FB falls below about 0.4 V. The minimum average current limit is about (3.85 + 2.9) / 2 = 3.375 A. Two motors at 2.3 A stall are 4.6 A, above that limit. The rail can then sag and stay in current limit. It does not necessarily enter the 94 ms hiccup cycle. Firmware caps motor duty at 50%, which reduces stall current, but the hardware claim is sustained current limit, not guaranteed hiccup. Measure one-motor and two-motor stall current, rail voltage, and input current.

D2 SMAJ6.5A cathode is on +6V, anode to GND. The symbol is unidirectional. VRWM is 6.5 V, breakdown is 7.22 V to 7.98 V, and the clamp is 11.2 V at 35.7 A. That clamp is below the MDD3A 16 V absolute maximum. At 11.2 V, LMR FB is about 1.87 V, under the 5.5 V FB absolute maximum. SW at 11.2 V stays under VIN+0.3 V while VIN is 20 V. The LMR33630 light-load mode is diode emulation, so the buck does not sink reverse current as a forced-PWM buck can.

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

1. With the board unpowered, check F1, D2 cathode band toward J3 pin 1, and Q1 pin-1 marking against the silk.
2. Power J1 from a current-limited 5 V supply. VIN_PD should be about 5 V. VIN_20, +5V1_PI, and +6V should stay near 0 V. D10 should be off. Measure 3V3_PD and the PG pin.
3. Connect the Anker 737 and the 5 A cable. After negotiation, VIN_20 should be about 20 V and D10 should light. Scope VIN_PD and VIN_20 during the 5 V to 20 V ramp and confirm Q1 stays off until PG is low. +5V1_PRE should be about 5.32 V. +5V1_PI should be a little lower. D11 should light. +6V should stay off while J4 is open.
4. If a 15 V fallback supply is available, confirm both bucks stay off.
5. Set `PSU_MAX_CURRENT=5000` before expecting 5 A from the Pi. Use a short 5 A e-marked cable from J2 to the Pi.
6. At 5 A, measure +5V1_PRE, J2, and the Pi inlet. Confirm the copper drop is inside the 15 mΩ budget.
7. Set J4 pin 1 to 3.3 V. +6V should rise to about 6.0 V and D12 should light. Remove the 3.3 V. +6V should fall. Confirm GPIO17 stays at or below 3.3 V.
8. With the motor rail on, stall one motor and confirm the Pi rail stays up. A dual stall should enter sustained current limit. The input fuse should not open. Record whether the motor rail hiccups or holds a sagged voltage.
9. Brake and reverse at low speed. Scope +6V and confirm the peak stays under 16 V.
10. Leave J1 unpowered and leave the Pi disconnected. Apply a current-limited bench supply to +5V1_PRE at C13, with the current limit at 100 mA. Start at 5.0 V and ramp slowly through 5.9 V. Confirm U4 opens and J2 falls before +5V1_PRE reaches 6.0 V.
11. After a 5 A soak, measure case or board temperature at U2, U3, and U4.
12. Power the Pi only through J2. Leave the Pi USB-C inlet free of any second supply while J2 is connected.

## Known limitations

- The board has not been built. Thresholds, inrush, thermals, stall behavior, and the high-side-short peak are calculations or simulations.
- Motor continuous rating is 3 A. A dual stall at 4.6 A is an overload. The rail current-limits. Hiccup is guaranteed only if FB falls below about 0.4 V.
- U4 OVLO protects the Pi only while U4 itself still works. OVLO delay is specified as 1.2 µs typical, with no maximum.
- U4 current limit at 549 Ω can reach 6.60 A, above the J2 5 A rating and the U4 5.5 A continuous rating.
- J2 advertises 3 A. `PSU_MAX_CURRENT=5000` is an override, not a 5 A advertisement.
- The input TVS protects the 20 V input. It does not protect the Pi rail.
- TPS56637 rising EN minimum and numeric load-release overshoot are not in the datasheet.
- CH224A PG sink current is not stated in the extracted datasheet. D10 uses 4.7 kΩ to keep the LED current small.
- Whether CH224A asserts PG on a 15 V fallback is not confirmed in the datasheet. UVLO is set so 15.75 V cannot start the bucks if the rising threshold is at or above the typical value.
- The TPS56637 datasheet gives 31.08 µF effective for two of the chosen capacitors at 5 V. The Murata DC-bias curve was not exported.
- 4-layer thermals still need a soak test. The datasheet RθJA figures are comparison values.
- MDD3A local bulk beyond the ceramic bank is not specified by Cytron.
- Several passive prices in `bom.csv` are estimates, and some passive MPNs are still unlocked.
- The PCB is placed, not routed. USB receptacle noses sit at the left and right edges so a plug can mate.
- The local USB4105 footprint shortens the GND pads so NPTH-to-pad clearance is 0.210 mm, above the JLCPCB 0.20 mm minimum. Project hole clearance is 0.20 mm.
- Hand assembly of the VQFN and WSON parts is possible but awkward. JLCPCB SMT is the cheaper and more reliable assembly path. J3, J4, and the fuse can be hand-soldered if the assembler does not fit them.

## Layout notes

Connectors are on the edges: J1 left, J2 right, J3 on the top edge with the wire openings outward, J4 on the right. Each buck has its input capacitors and boot capacitor beside the IC. Put D2 near J3. Put D1 at the input, after F1. Put C2 and C4 next to Q1. Route the Pi 5 A path and the motor path on wide copper, and keep that path inside the 15 mΩ budget. Use In1 and In2 as ground planes. The owner does the routing in KiCad 10.0.9. The board is 4 layers, 1.6 mm, with the JLCPCB JLC04161H-7628 stack: 1 oz outer copper, 0.5 oz inner copper.

## Checks

```bash
kicad-cli sch erc --severity-error --exit-code-violations \
  hardware/power-board-v3/nomad-power-board-v3.kicad_sch
kicad-cli pcb drc --severity-error --exit-code-violations \
  hardware/power-board-v3/nomad-power-board-v3.kicad_pcb
python3 scripts/check_kicad_footprints.py
```

Unconnected items are warnings because the board is not routed.
