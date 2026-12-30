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
| 1 | USB-C input from Anker 737, request 20 V, bucks off until then | J1 USB4105-GF-A. CH224A CFG1 tied to GND and CFG2/CFG3 left open, which is the 20 V setting `0 1 1`. TPS56637 and LMR33630 each have a VIN UVLO near 16 V, so a 5 V attach cannot start either buck. |
| 2 | Pi rail 5.1 V, 5 A, on-board USB-C | U2 TPS56637 set to 5.1 V. U4 TPS259470 passes the rail to J2. J2 CC1 and CC2 each have a 10 kΩ Rp to +5V1_PI, which advertises 3 A only. The Pi needs `PSU_MAX_CURRENT=5000`. |
| 3 | Motor rail 6 V, 3 A, current-limited, stall must not collapse the Pi rail or trip the input | U3 LMR33630. High-side peak current limit is 3.85 A min, 4.5 A typ, 5.05 A max. Low-side valley limit is 2.9 A min, 3.5 A typ, 4.1 A max. Overload is cycle-by-cycle limit, then hiccup when FB falls to 0.4 V, with about 94 ms between bursts. Two motors at 2.3 A stall are 4.6 A, above the 3 A continuous rating, so a dual stall enters limit and then hiccup. The Pi rail stays up because the motor buck stops delivering. Input current during hiccup is much less than the continuous dual-stall current. |
| 4 | GPIO17 enables the motor rail, default off, nothing above 3.3 V on the GPIO, ground on the same connector | J4 pin 1 is GPIO17, pin 2 is GND. R33 holds Q5 off when the pin floats, and Q4 then holds EN_MOT low. The LMR33630 EN divider also keeps the rail off until VIN_20 is near 16 V. D4 clamps GPIO17 to about 3.3 V. R32 limits fault current into Q5. |
| 5 | Input fuse, and Pi-rail overvoltage protection | F1 is a 5 A, 125 V DC fuse ahead of the TVS. U4 disconnects +5V1_PI when +5V1_PRE rises through about 5.50 V to 5.69 V. That covers a TPS56637 high-side short that lifts the buck output. It does not cover a short that also destroys U4, and it is not a clamp. |
| 6 | A few status LEDs | D10 lights when CH224A PG is low. D11 lights when the Pi rail is up. D12 lights when the motor rail is up. |
| 7 | Under EUR 50 in components | `bom.csv` totals about EUR 14 at the 2026-12-30 small-quantity prices. PCB and shipping are excluded. |
| 8 | Board at most 85 × 56 mm | Outline is 84 × 56 mm. |

## Power flow

```mermaid
flowchart LR
  bank["Anker 737"] --> j1["J1 USB-C sink"]
  j1 --> f1["F1 5 A"]
  f1 --> tvs["D1 TVS2200"]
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

J1 VBUS goes to F1, then VIN_PD. D1 TVS2200 sits on VIN_PD. Its working voltage is 22 V, above the 20 V contract. The datasheet clamp is 28.35 V maximum at 35 A and 125 °C. That is below the CH224A VBUS/CC absolute maximum of 32 V and the AO4407A 30 V rating. It is above the TPS259470 28 V absolute maximum, which is why U4 is on the 5.1 V rail and not on VBUS.

At 88% efficiency, continuous input current is about 2.47 A for 5.1 V at 5 A plus 6.0 V at 3 A. A dual motor stall at 4.6 A raises that to about 3.02 A. F1 is 5 A, and 75% derating leaves 3.75 A, above both figures. The fuse is ahead of the TVS, so a shorted TVS opens the fuse.

CH224A pin 1 VHV and pin 8 VBUS are both on VIN_PD. C1 is 1 µF from VIN_PD to GND. DP and DM are left open because their absolute maximum is 3.8 V. PG is open-drain and active low. R2 pulls PG up to the local 3.3 V rail.

Attach capacitance on VIN_PD is C1 plus the TVS and the load-switch Coss, well under the USB-C 10 µF limit. The buck input capacitors sit behind Q1. Q1 stays off until PD_PG is low.

Q1 is an AO4407A. Pins 1–3 are source on VIN_PD, pin 4 is the gate, pins 5–8 are drain on VIN_20. R6 and R7 divide the gate so VGS stays inside ±25 V when VIN_PD is 20 V. C2 slows the gate. PG high turns Q3 on, which turns Q2 off, which leaves Q1 off. PG low turns Q3 off, Q2 on, and Q1 on.

The local 3.3 V rail is VIN_PD through R1, a 1.50 kΩ 2512 resistor, into D3 BZX84C3V3. At 20 V the resistor dissipates about 0.19 W. At 28 V it dissipates about 0.41 W, which is why R1 is a 1 W 2512 rather than a 0.25 W 1206.

## Pi rail

U2 feedback is R20 75.0 kΩ and R21 10.0 kΩ. With the TPS56637 0.6 V reference, VOUT = 0.6 × (1 + 75.0/10.0) = 5.10 V. MODE is left open, which selects forced PWM.

U2 UVLO is R22 294 kΩ and R23 23.2 kΩ. The same divider as v1 starts the buck near 15.8 V and stops it near 13.8 V. EN at 28 V is about 2.2 V.

L1 is IHLP3232DZER3R3M01, 3.3 µH, 9.2 A heating current, 20 A saturation. Output capacitors are three GRM32ER71E226KE15L, 22 µF 25 V 1210. Nominal Cout is 66 µF. TPS56637 Table 4 requires 20 µF minimum and 100 µF maximum effective capacitance at 5 V. Murata's 0 V small-signal model for this part is 16.8 µF. The DC-bias curve was not downloaded. If each part keeps 12 µF at 5.1 V, effective Cout is about 36 µF. If each part keeps only 9 µF, effective Cout is about 27 µF, still above 20 µF. That derating is an estimate and needs a bench check.

U4 is TPS259470A, the OVLO disconnect version. It is not the TPS259472 clamp version. LCSC catalog text that calls this part an overvoltage clamp is wrong. OVLO rising threshold is 1.183 V to 1.223 V. R43 36.5 kΩ and R44 10.0 kΩ trip at 5.50 V to 5.69 V. EN/UVLO uses R41 23.2 kΩ and R42 10.0 kΩ, and D5 clamps EN below its 6.5 V absolute maximum. R40 549 Ω sets the current limit. The datasheet ILIM range for that resistor is 5.40 A to 6.60 A. DVDT is C40 3.3 nF. ITIMER is C43 2.2 nF, which blanks a short overload for about 1.8 ms before current limit engages. AUXOFF and FLT are left open.

A TPS56637 high-side short can pull +5V1_PRE toward 20 V. U4 then opens because OVLO is exceeded. The Pi sees the OVLO response, not a TVS clamp. What this does not cover: a short inside U4 itself, a fault that holds U4 on, and reverse current from a Pi that is also powered from its own USB-C. Do not power the Pi from its own USB-C while J2 is connected.

Pi 5 configuration, from the Raspberry Pi documentation for `PSU_MAX_CURRENT`: the property is Pi 5 only. If set, firmware skips USB-PD negotiation and assumes the supply can deliver that current. Typical values are 3000 or 5000. Set it with `sudo rpi-eeprom-config --edit`, add `PSU_MAX_CURRENT=5000`, and reboot. Without that override, a 10 kΩ Rp source is treated as a 3 A supply and the Pi limits USB port current.

## Motor rail

U3 feedback is R30 100 kΩ and R31 20.0 kΩ. LMR33630 VFB is 0.985 V to 1.015 V, 1.000 V typical. Nominal VOUT = 1.000 × (1 + 100/20.0) = 6.00 V. The FB tolerance alone moves that to about 5.91 V to 6.09 V, before resistor tolerance. RFBT is the datasheet recommended 100 kΩ.

L2 is IHLP3232DZER6R8M01, 6.8 µH, 5.7 A heating current, 15.2 A saturation. LCSC C2051933 was out of stock on 2026-12-30. DigiKey listed stock. Output capacitors are four of the same 22 µF 1210 parts. D2 SMAJ6.5A cathode is on +6V, anode to GND, next to J3. Its 11.2 V clamp is below the MDD3A 16 V absolute maximum. The LMR33630 light-load mode is the default diode-emulation behavior, so the buck does not sink reverse current back into VIN_20 the way a forced-PWM buck can.

Motor UVLO uses the LMR33630 precision enable. R34 120 kΩ and R35 10.0 kΩ divide VIN_20 onto EN_MOT. EN rising is 1.20 V to 1.26 V, so the buck starts between about 15.6 V and 16.4 V. At 12 V, EN is about 0.92 V and the buck stays off. At 20 V, EN is about 1.54 V. At 28 V, EN is about 2.15 V, inside the EN absolute maximum of VIN+0.3 V.

GPIO17 does not drive EN directly. R33 holds Q5 off when GPIO17 floats or is low. Q5 off lets R37 turn Q4 on, and Q4 holds EN_MOT low. GPIO17 high turns Q5 on, Q5 turns Q4 off, and EN_MOT follows the UVLO divider. The rail therefore stays off until both VIN_20 is near 16 V and GPIO17 is high.

J3 pin 1 is +6V. J3 pin 2 is GND. Use wire rated for the 4.6 A dual-stall current.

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

1. Inspect the unpowered board. Confirm F1, D1 polarity is not applicable for the TVS, D2 cathode band toward J3 pin 1, and Q1 orientation.
2. Power J1 from a current-limited 5 V supply. VIN_PD should be about 5 V. VIN_20, +5V1_PI, and +6V should stay near 0 V. D10 should be off.
3. Connect the Anker 737 and the 5 A cable. After negotiation, VIN_20 should be about 20 V and D10 should light. +5V1_PI should be about 5.1 V and D11 should light. +6V should stay off while J4 is open.
4. Set `PSU_MAX_CURRENT=5000` before expecting 5 A from the Pi.
5. Drive J4 pin 1 to 3.3 V. +6V should rise to about 6.0 V and D12 should light. Remove the 3.3 V. +6V should fall.
6. With the motor rail on, stall one motor and confirm the Pi rail stays at 5.1 V. A dual stall should current-limit and may hiccup. The input fuse should not open.
7. Do not connect the Pi's own USB-C supply while J2 is feeding the Pi.

## Known limitations

- The board has not been built. Thresholds, inrush, thermals, and stall behavior are calculations.
- Motor continuous rating is 3 A. A dual stall at 4.6 A is an overload. The rail hiccups rather than holding 6 V.
- U4 OVLO protects the Pi only while U4 itself still works.
- TVS2200 does not protect the Pi rail. It protects the 20 V input.
- LCSC had no stock of TI TVS2200DRVR or IHLP3232DZER6R8M01 on 2026-12-30. Use the genuine TI TVS, not an ElecSuper or Maxinmicro part with the same marking. Buy L2 from a distributor that has the Vishay part.
- Several passive prices in `bom.csv` are estimates.
- MLCC DC-bias curves were not downloaded. Effective Cout is an estimate.
- J3 is rotated so the wire openings face the top edge. Confirm that during routing.
- CH224A PG sink current is not stated in the extracted datasheet. D10 uses 4.7 kΩ to keep the LED current small.
- The PCB is placed, not routed. USB receptacle noses sit at the left and right edges so a plug can mate. Confirm the GCT overhang against the drawing during routing.
- KiCad USB4105 hole-to-pad clearance is 0.194 mm, so this project sets minimum hole clearance to 0.15 mm.
- Hand assembly of the VQFN and WSON parts is possible but awkward. JLCPCB SMT is the cheaper and more reliable assembly path. J3, J4, and the fuse can be hand-soldered if the assembler does not fit them.

## Layout notes

Connectors are on the edges: J1 left, J2 right, J3 and J4 on the remaining edges. Keep each buck input loop tight: input capacitor, IC, and the IC ground. Place D2 at J3. Place D1 at the input, after F1. Route the Pi 5 A path and the motor path on wide copper. The owner does the routing in KiCad 10.0.9.

## Checks

```bash
kicad-cli sch erc --severity-error --exit-code-violations \
  hardware/power-board-v3/nomad-power-board-v3.kicad_sch
kicad-cli pcb drc --severity-error --exit-code-violations \
  hardware/power-board-v3/nomad-power-board-v3.kicad_pcb
python3 scripts/check_kicad_footprints.py
```

Unconnected items are warnings because the board is not routed.
