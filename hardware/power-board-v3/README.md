# NOMAD power board v3

KiCad 10 project for a low-cost integrated power board. It is a design, not a fabricated or commissioned board. Phase 1 wiring stays in force until a board is built and measured.

v1 is [`hardware/power-board/`](../power-board/). v2 is [`hardware/power-board-v2/`](../power-board-v2/). Both stay unchanged. Open `nomad-power-board-v3.kicad_pro` in KiCad 10.0.x. The PCB is placed and not routed. The owner routes it.

Author: FetaCheese420.

## What this board does

An Anker 737 feeds one on-board USB-C receptacle through a 5 A e-marked cable. CH224A requests 20 V. Both bucks stay off until that 20 V is present. The Pi rail is 5.1 V at 5 A through a second USB-C receptacle. The motor rail is 6.0 V, current-limited, and feeds an off-board Cytron MDD3A. Pi GPIO17 enables the motor rail. The rail is off when that pin floats or the cable is unplugged.

Out of scope: current or voltage sensing, I2C, watchdog, latch, physical E-STOP, camera turret, and any other GPIO.

## Requirements trace

| ID | Requirement | How it is met |
| --- | --- | --- |
| 1 | USB-C input from Anker 737, request 20 V, bucks off until then | J1 USB4105-GF-A. CH224A CFG1 tied to GND and CFG2/CFG3 left open, which is the 20 V setting `0 1 1`. Q1 stays off until CH224A PG is low. TPS56637 and LMR33630 UVLO dividers start near 17 V to 18 V, so a 5 V attach and a 15 V fallback cannot start either buck. |
| 2 | Pi rail 5.1 V, 5 A, on-board USB-C | U2 TPS56637 set to 5.1 V. U4 TPS259470 passes the rail to J2. J2 CC1 and CC2 each have a 10 kΩ Rp to +5V1_PI, which advertises 3 A only. The Pi needs `PSU_MAX_CURRENT=5000`. |
| 3 | Motor rail 6 V, 3 A, current-limited, stall must not collapse the Pi rail or trip the input | U3 LMR33630. High-side peak current limit is 3.85 A min, 4.5 A typ, 5.05 A max. Low-side valley limit is 2.9 A min, 3.5 A typ, 4.1 A max. Overload is cycle-by-cycle limit, then hiccup when FB falls to 0.4 V, with about 94 ms between bursts. Two motors at 2.3 A stall are 4.6 A, above the 3 A continuous rating, so a dual stall enters limit and then hiccup. The Pi rail stays up because the motor buck stops delivering. Input current during hiccup is much less than the continuous dual-stall current. |
| 4 | GPIO17 enables the motor rail, default off, nothing above 3.3 V on the GPIO, ground on the same connector | J4 pin 1 is GPIO17, pin 2 is GND. R33 holds Q5 off when the pin floats, and Q4 then holds EN_MOT low. D4 BZX84C3V3 clamps GPIO17. Its C-grade zener voltage is 3.10 V to 3.50 V at 5 mA. R32 limits fault current into Q5. |
| 5 | Input fuse, and Pi-rail overvoltage protection | F1 is a 5 A, 125 V DC fuse ahead of the TVS. U4 disconnects +5V1_PI when +5V1_PRE rises through about 5.49 V to 5.70 V. That covers a TPS56637 high-side short that lifts the buck output. It does not cover a short that also destroys U4, and it is not a clamp. |
| 6 | A few status LEDs | D10 lights when CH224A PG is low. D11 lights when the Pi rail is up. D12 lights when the motor rail is up. |
| 7 | Under EUR 50 in components | `bom.csv` totals 13.68 USD, about 12.83 EUR, for 78 parts at the 2026-12-30 small-quantity prices. PCB and shipping are excluded. |
| 8 | Board at most 85 × 56 mm | Outline is 80 × 52 mm. The PCB is 2 layers, 1.6 mm. |

## Power flow

```mermaid
flowchart LR
  bank["Anker 737"] --> j1["J1 USB-C sink"]
  j1 --> f1["F1 5 A"]
  f1 --> tvs["D1 TVS2200DRVR(ES)"]
  tvs --> pd["U1 CH224A 20 V"]
  pd --> sw["Q1 load switch, gated by PD_PG"]
  sw --> piBuck["U2 TPS56637 5.1 V"]
  sw --> motBuck["U3 LMR33630 6.0 V"]
  piBuck --> efuse["U4 TPS259470 OVLO"]
  efuse --> j2["J2 Pi USB-C"]
  motBuck --> j3["J3 MDD3A"]
  gpio["J4 GPIO17"] --> motBuck
```

## Input and PD

J1 VBUS goes to F1, then VIN_PD. D1 is ElecSuper TVS2200DRVR(ES), LCSC C49383415. The genuine TI TVS2200DRVR, LCSC C523793, had 0 stock on 2026-12-30. The ElecSuper datasheet gives VRWM 22 V and a maximum clamp of 28.6 V at 70 A, 8/20 µs, 25 °C. Pins 1–3 and the exposed pad are GND. Pins 4–6 are the protected input. That matches the TI pin functions by side, so the WSON-6 footprint is electrically correct. The datasheet clamp table is at 25 °C. The text says the clamp stays nearly constant over temperature, but it does not give a 125 °C maximum.

The clamp is below the CH224A VBUS/CC absolute maximum of 32 V and the AO4407A 30 V rating. Margin from 28.6 V to 30 V is 1.4 V. The clamp is above the TPS259470 28 V absolute maximum, which is why U4 is on the 5.1 V rail and not on VBUS.

At 88% efficiency, continuous input current is about 2.47 A for 5.1 V at 5 A plus 6.0 V at 3 A. A dual motor stall at 4.6 A raises that to about 3.02 A. F1 is 5 A, and 75% derating leaves 3.75 A, above both figures. The fuse is ahead of the TVS, so a shorted TVS opens the fuse.

CH224A pin 1 VHV and pin 8 VBUS are both on VIN_PD. C1 is 1 µF from VIN_PD to GND. DP and DM are left open because their absolute maximum is 3.8 V. PG is open-drain and active low. R2 pulls PG up to the local 3.3 V rail.

Attach capacitance on VIN_PD is C1 plus the TVS and the load-switch Coss, well under the USB-C 10 µF limit. The buck input capacitors sit behind Q1. Q1 stays off until PD_PG is low. Buck UVLO does not disconnect those capacitors, so the load switch is required.

Q1 is an AO4407A. Pins 1–3 are source on VIN_PD, pin 4 is the gate, pins 5–8 are drain on VIN_20. R6 100 kΩ and R7 47 kΩ divide the gate. At 20 V, VGS is about −13.6 V. At the 28.6 V clamp, VGS is about −19.5 V, inside the ±25 V rating. C2 is 10 nF from the gate to VIN_20. A gate-to-source capacitor does not set the Miller slope. With C2 on the drain, the calculated gate current is about 0.28 mA, the drain slew is about 28 V/ms, and inrush into about 40 µF is about 1.1 A over about 0.7 ms. Without that capacitor the same gate current into Crss of about 250 pF gives about 45 A.

The local 3.3 V rail is VIN_PD through R1, a 1.50 kΩ 2512 resistor, into D3 BZX84C3V3. At 20 V the resistor dissipates about 0.19 W. At 28.6 V it dissipates about 0.43 W, which is why R1 is a 1 W 2512. At a 5 V attach the zener current is only about 1 mA, so 3V3_PD can sit near 2.6 V to 3.1 V. Q3 still has base current at that voltage: R3 47 kΩ and R4 100 kΩ leave the base above 1.5 V, and the collector current is only about 55 µA.

CH224A falls back to the next lower voltage when 20 V is unavailable. A secondary note says PG asserts only after the requested voltage is reached. The datasheet extract does not confirm PG behavior on fallback. The UVLO dividers are set so a 15 V fallback cannot start either buck even if PG turns Q1 on.

## Pi rail

U2 feedback is R20 75.0 kΩ 0.1% and R21 10.0 kΩ 0.1%. With the TPS56637 0.6 V reference, VOUT = 0.6 × (1 + 75.0/10.0) = 5.10 V. Over the −40 °C to 150 °C reference range 0.591 V to 0.609 V and the 0.1% resistors, the rail is about 5.015 V to 5.186 V. MODE is left open, which selects forced PWM. The Pi is not a regenerative load, and U4 blocks reverse current from the Pi, so FCCM is acceptable.

U2 UVLO is R22 133 kΩ and R23 10.0 kΩ. EN rising is 1.18 V typical and 1.26 V maximum. The rising minimum is not specified. Nominal start is about 16.9 V to 18.0 V. At 19.0 V, worst-case EN is about 1.30 V, above 1.26 V. At 15.75 V, worst-case EN is about 1.12 V, below the typical rising threshold. A unit whose rising threshold is below 1.12 V could still start. That residual is unverified.

L1 is IHLP3232DZER3R3M01, 3.3 µH. Output capacitors are three GRM32ER71E226KE15L, 22 µF 25 V 1210. Nominal Cout is 66 µF. TPS56637 Table 4 requires 20 µF minimum and 100 µF maximum effective capacitance at 5 V. The DC-bias curve was not downloaded. Effective Cout is an estimate and needs a bench check.

U4 is TPS259470A, the OVLO disconnect version. It is not the TPS259472 clamp version. OVLO rising threshold is 1.183 V to 1.223 V. R43 36.5 kΩ 0.1% and R44 10.0 kΩ 0.1% trip at about 5.492 V to 5.696 V. The margin from the 5.186 V rail maximum to the 5.492 V trip minimum is 0.306 V. TPS56637 load-release overshoot is shown on a scope plot and is not given as a number. A 200 mV overshoot on the rail maximum stays below the trip minimum. OVLO at 20 V on +5V1_PRE is about 4.3 V, under the 6.5 V absolute maximum. EN/UVLO uses R41 23.2 kΩ and R42 10.0 kΩ, and D5 clamps EN below its 6.5 V absolute maximum. R40 549 Ω sets the current limit. The datasheet ILIM range for that resistor is 5.40 A to 6.60 A. Recommended continuous switch current is 5.5 A, so 5 A is inside the rating. At 5 A and 45 mΩ, dissipation is about 1.13 W. The 41.7 °C/W figure is a 4-layer number. Two-layer temperature rise is unverified. DVDT is C40 3.3 nF. ITIMER is C43 2.2 nF. AUXOFF and FLT are left open.

A TPS56637 high-side short can pull +5V1_PRE toward VIN_20. U4 then opens because OVLO is exceeded. OVLO response is about 1.2 µs typical. C13–C15 are 25 V and see the negotiated input, at most about 21 V, during that short. C42 is 25 V and sits behind U4, so it stays near 5 V if U4 opens. What this does not cover: a short inside U4 itself, and a fault that holds U4 on.

J2 plugs into the Pi 5 USB-C power inlet. Power the Pi only through J2. Do not connect a second supply to that same inlet, and do not feed the Pi from the GPIO header, while J2 is connected.

Pi 5 configuration, from the Raspberry Pi documentation for `PSU_MAX_CURRENT`: the property is Pi 5 only. If set, firmware skips USB-PD negotiation and assumes the supply can deliver that current. Typical values are 3000 or 5000. Set it with `sudo rpi-eeprom-config --edit`, add `PSU_MAX_CURRENT=5000`, and reboot. Without that override, a 10 kΩ Rp source is treated as a 3 A supply and the Pi limits USB port current.

## Motor rail

U3 feedback is R30 100 kΩ and R31 20.0 kΩ. LMR33630 VFB is 0.985 V to 1.015 V, 1.000 V typical. Nominal VOUT = 1.000 × (1 + 100/20.0) = 6.00 V. RFBT is the datasheet recommended 100 kΩ. Recommended output current is 0 A to 3 A.

L2 is IHLP4040DZER100M5A, 10 µH, Isat 8.5 A, Irms 6.5 A, DCR 30.9 mΩ, LCSC C511353. The datasheet asks for 20% to 40% inductor ripple, with 30% as the usual choice. At 20 V to 6 V, 400 kHz, and 3 A, 10 µH gives about 1.05 A ripple, about 35%. Peak current is about 3.53 A, below the 3.85 A minimum high-side limit. The previous 6.8 µH choice gave about 1.54 A ripple, about 51%, and only about 0.08 A margin to that limit. Isat 8.5 A is above the 5.05 A maximum peak limit.

Output capacitors are four of the same 22 µF 1210 parts, 88 µF nominal. The LMR33630 5 V example uses the same 4 × 22 µF bank. The MDD3A datasheet gives no bulk-capacitor value. Effective capacitance under DC bias was not measured.

D2 SMAJ6.5A cathode is on +6V, anode to GND. The symbol is unidirectional. VRWM is 6.5 V, breakdown is 7.22 V to 7.98 V, and the clamp is 11.2 V at 35.7 A. That clamp is below the MDD3A 16 V absolute maximum. At 11.2 V, LMR FB is about 1.87 V, under the 5.5 V FB absolute maximum. SW at 11.2 V stays under VIN+0.3 V while VIN is 20 V. The LMR33630 light-load mode is diode emulation, so the buck does not sink reverse current as a forced-PWM buck can.

Motor UVLO uses the LMR33630 precision enable. R34 133 kΩ and R35 10.0 kΩ divide VIN_20 onto EN_MOT. EN rising is 1.20 V to 1.26 V, so the buck starts between about 17.2 V and 18.0 V. At 15.75 V, EN is about 1.10 V and the buck stays off. At 20 V, EN is about 1.40 V. At 28.6 V, EN is about 2.00 V, inside the EN absolute maximum of VIN+0.3 V.

EN is not driven directly by GPIO17. R33 holds Q5 off when GPIO17 floats or is low. Q5 off lets R37 turn Q4 on, and Q4 holds EN_MOT low. GPIO17 high turns Q5 on, Q5 turns Q4 off, and EN_MOT follows the UVLO divider. The rail therefore stays off until both VIN_20 is near 17 V and GPIO17 is high.

D4 is BZX84C3V3, cathode on GPIO17, anode to GND. Leakage is 5 µA maximum at 1 V. At 3.3 V the part is near its zener voltage, not in the leakage region. Nexperia Figure 8 shows typical reverse current well below 1 mA at 3.3 V. A C-grade part with the 3.10 V minimum at 5 mA can draw several milliamps. RP1 GPIO source current is selectable at 2 mA, 4 mA, 8 mA, or 12 mA. Use at least 8 mA. Q5 still turns on if the pin stays above about 2 V. An SMAJ3.3A was rejected because its breakdown starts at 4.2 V and its clamp is 8.7 V, which would let more than 3.3 V reach the GPIO.

J3 pin 1 is +6V. J3 pin 2 is GND. Use wire rated for the 4.6 A dual-stall current. The terminal wire openings face the top edge.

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

1. With the board unpowered, check F1, D2 cathode band toward J3 pin 1, D4 cathode on J4 pin 1, and Q1 pin-1 marking against the silk.
2. Power J1 from a current-limited 5 V supply. VIN_PD should be about 5 V. VIN_20, +5V1_PI, and +6V should stay near 0 V. D10 should be off.
3. Connect the Anker 737 and the 5 A cable. After negotiation, VIN_20 should be about 20 V and D10 should light. +5V1_PI should be about 5.1 V and D11 should light. +6V should stay off while J4 is open.
4. Set `PSU_MAX_CURRENT=5000` before expecting 5 A from the Pi.
5. Set J4 pin 1 to 3.3 V. +6V should rise to about 6.0 V and D12 should light. Remove the 3.3 V. +6V should fall.
6. With the motor rail on, stall one motor and confirm the Pi rail stays at 5.1 V. A dual stall should current-limit and may hiccup. The input fuse should not open.
7. Power the Pi only through J2. Leave the Pi USB-C inlet free of any second supply while J2 is connected.

## Known limitations

- The board has not been built. Thresholds, inrush, thermals, and stall behavior are calculations.
- Motor continuous rating is 3 A. A dual stall at 4.6 A is an overload. The rail hiccups rather than holding 6 V.
- U4 OVLO protects the Pi only while U4 itself still works.
- The input TVS protects the 20 V input. It does not protect the Pi rail.
- D1 is an ElecSuper part because LCSC had no stock of TI TVS2200DRVR on 2026-12-30. The ElecSuper clamp table is at 25 °C.
- TPS56637 rising EN minimum and numeric load-release overshoot are not in the datasheet.
- CH224A PG sink current is not stated in the extracted datasheet. D10 uses 4.7 kΩ to keep the LED current small.
- Whether CH224A asserts PG on a 15 V fallback is not confirmed in the datasheet. UVLO is set so 15.75 V cannot start the bucks if the rising threshold is at or above the typical value.
- MLCC DC-bias curves were not downloaded. Effective Cout is an estimate.
- Two-layer thermals for LMR33630 and TPS259470 are unverified. The datasheet RθJA figures are 4-layer comparison values.
- MDD3A local bulk beyond the 88 µF ceramic bank is not specified by Cytron.
- Several passive prices in `bom.csv` are estimates, and some passive MPNs are still unlocked.
- The PCB is placed, not routed. USB receptacle noses sit at the left and right edges so a plug can mate.
- The local USB4105 footprint shortens the GND pads so NPTH-to-pad clearance is 0.210 mm, above the JLCPCB 0.20 mm minimum. Project hole clearance is 0.20 mm.
- Hand assembly of the VQFN and WSON parts is possible but awkward. JLCPCB SMT is the cheaper and more reliable assembly path. J3, J4, and the fuse can be hand-soldered if the assembler does not fit them.

## Layout notes

Connectors are on the edges: J1 left, J2 right, J3 on the top edge with the wire openings outward, J4 on the right. Each buck has its input capacitors and boot capacitor beside the IC. Put D2 near J3. Put D1 at the input, after F1. Route the Pi 5 A path and the motor path on wide copper. The owner does the routing in KiCad 10.0.9. The board is 2 layers.

## Checks

```bash
kicad-cli sch erc --severity-error --exit-code-violations \
  hardware/power-board-v3/nomad-power-board-v3.kicad_sch
kicad-cli pcb drc --severity-error --exit-code-violations \
  hardware/power-board-v3/nomad-power-board-v3.kicad_pcb
python3 scripts/check_kicad_footprints.py
```

Unconnected items are warnings because the board is not routed.
