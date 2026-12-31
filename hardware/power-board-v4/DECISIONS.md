# Power board v4 design decisions

Each entry is one decision. The index maps every fitted reference to the decision that chose it. Owner-specified means the 31 Dec 2026 feature set or the v4 costing base. Agent choice means the owner left the part, value, or topology open.

Author: FetaCheese420.

## Refdes index

| Refdes | Decisions |
| --- | --- |
| C1 | D-04 |
| C4 | D-10 |
| C10 | D-18 |
| C11 | D-18 |
| C12 | D-18 |
| C13 | D-15 |
| C14 | D-15 |
| C15 | D-15 |
| C16 | D-15 |
| C17 | D-16 |
| C20 | D-29 |
| C22 | D-29 |
| C23 | D-25 |
| C24 | D-25 |
| C25 | D-25 |
| C26 | D-25 |
| C27 | D-29 |
| C28 | D-29 |
| C41 | D-37 |
| C51 | D-37 |
| C61 | D-37 |
| D1 | D-03 |
| DZ1 | D-12, D-13 |
| D2 | D-27 |
| D10 | D-39, D-40 |
| D11 | D-39 |
| D12 | D-39 |
| F1 | D-02 |
| H1 | D-43 |
| H2 | D-43 |
| H3 | D-43 |
| H4 | D-43 |
| J1 | D-01, D-44 |
| J2 | D-23, D-24, D-44 |
| J3 | D-42, D-44 |
| J4 | D-41 |
| L1 | D-15 |
| L2 | D-25 |
| Q1 | D-09, D-11 |
| Q7 | D-12 |
| Q8 | D-19, D-21 |
| Q9 | D-19, D-20 |
| Q10 | D-30, D-32 |
| Q11 | D-30, D-32 |
| RS1 | D-34 |
| RS2 | D-34 |
| RS3 | D-34 |
| R6 | D-10 |
| R7 | D-10 |
| R20 | D-16 |
| R21 | D-16 |
| R22 | D-17 |
| R23 | D-17 |
| R24 | D-16 |
| R30 | D-26 |
| R31 | D-26 |
| R32 | D-30, D-31 |
| R33 | D-30, D-31 |
| R34 | D-30, D-31 |
| R35 | D-30, D-31 |
| R36 | D-30, D-31 |
| R50 | D-23 |
| R51 | D-23 |
| R60 | D-40 |
| R61 | D-39 |
| R62 | D-39 |
| R70 | D-14 |
| R71 | D-14 |
| R77 | D-14 |
| R72 | D-19 |
| R73 | D-20, D-22 |
| R74 | D-20, D-22 |
| R75 | D-20, D-22 |
| R76 | D-20, D-22 |
| R80 | D-36 |
| U1 | D-06, D-07, D-08 |
| U2 | D-15 |
| U3 | D-25 |
| U4 | D-33, D-35 |
| U5 | D-33, D-35 |
| U6 | D-33, D-35 |
| U7 | D-20 |

## Input

### D-01 USB-C sink receptacle

- **Requirement / why it exists**: One cable from the Anker 737 enters the board on USB-C.
- **Decision**: J1 is GCT USB4105-GF-A. VBUS is `VBUS_RAW`. CC1 and CC2 go to CH224A. USB2 data and SBU pins are open. Shield and GND pins go to GND.
- **Alternatives considered**: A barrel jack or a screw terminal would drop USB-PD. A 24-pin receptacle adds unused SuperSpeed pads.
- **Evidence**: USB4105 drawing. v3 already uses this receptacle and the local NPTH footprint.
- **Risk accepted**: The plug only mates if the receptacle faces the board edge. A reversed placement blocks the cable.
- **How to verify**: `scripts/check_usb_c_orientation.py` checks the v4 mating face on X = 20 mm. Bench: plug the Anker cable and confirm it seats without hitting the enclosure.
- **Owner-specified or agent choice**: Owner-specified input. Receptacle reuse is an agent choice.

### D-02 Input fuse

- **Requirement / why it exists**: The base board keeps an input fuse ahead of the TVS.
- **Decision**: F1 is Littelfuse 0451005.MRL, 5 A, 125 V DC, between `VBUS_RAW` and `VIN_PD`.
- **Alternatives considered**: A 3 A fuse is closer to the continuous current, but the 20 V contract can draw a short peak above 3 A while both rails start. No fuse leaves a shorted TVS on the cable.
- **Evidence**: Continuous input is about 2.5 A at 20 V for the Pi rail plus a 3 A motor rail. 75% of 5 A is 3.75 A. Same fuse as v3.
- **Risk accepted**: A stiff short can pass more than 5 A until the fuse opens. The fuse is not a current limiter.
- **How to verify**: Confirm F1 is in series before D1 on the schematic. Bench: measure input current at 5 A Pi load plus a motor stall and confirm it stays below 3.75 A after startup.
- **Owner-specified or agent choice**: Owner-specified base feature.

### D-03 Input TVS

- **Requirement / why it exists**: The base board keeps an input TVS. Standoff must be at least 21 V, and the clamp must stay inside the parts on `VIN_PD`.
- **Decision**: D1 is TI TVS2200DRVR, LCSC C523793, the same part, footprint, and LCSC number used on v3. Pins 1-3 and the exposed pad are GND. Pins 4-6 are `VIN_PD`. D1 stays on `VIN_PD`, upstream of Q1, as a transient clamp.
- **Alternatives considered**: SMAJ22A is rejected because its clamp is 35.5 V at 11.3 A, above the CH224A 32 V absolute maximum. SMAJ18A is rejected because VRWM is 18.0 V, below the 21 V top of a 20 V contract. SMAJ20A is rejected because VRWM is 20.0 V, below 21 V, and its clamp is 32.4 V, above 32 V. No TVS leaves CH224A and Q1 exposed to cable spikes. Moving D1 onto `VIN_20` would let Q1 disconnect a sustained overvoltage, and it would leave CH224A on `VIN_PD` without this clamp. The owner kept D1 on `VIN_PD`.
- **Evidence**: TI SLVSED5C: VRWM 22 V, VBR 24.6 V to 27.6 V at 1 mA, IBR absolute maximum 18 mA DC. Clamp maximum is 27.7 V at 24 A 8/20 µs and 27 °C, 28.0 V at 40 A, and 28.35 V at 35 A with VIN biased at VRWM and 125 °C. Capacitance is 105 pF. CH224A VBUS, PG, VHV, and CC absolute maximum is 32 V. TPS56637 VIN absolute maximum is 32 V and recommended maximum is 28 V. LMR33630 VIN absolute maximum is 38 V. INA226 bus and common-mode range is 36 V, absolute maximum 40 V. Q1 is 40 V. C1 is 50 V. On 2026-12-31 LCSC retail stock was 0 and JLCPCB stock was 270.
- **Risk accepted**: 28.35 V is 0.35 V above the TPS56637 28 V recommended maximum. It stays under the 32 V absolute maximum. U4 and both bucks sit behind Q1, so they see the clamp only after Q1 is on. A sustained voltage above VBR cooks D1 even after Q1 opens, because D1 is on `VIN_PD`. F1 is a 5 A fuse and does not open quickly at 5 A. A D1 that fails short still clamps `VIN_PD` and protects the parts behind it. The Anker 737 offers 28 V only on an EPR request. CH224A is configured for 20 V and does not make that request. The input OVP window overlaps VBR minimum. D-12 records why that window stays.
- **How to verify**: Check D1 pinout against the v3 TVS2200 footprint. Bench: do not apply a surge on the first board. Measure `VIN_PD` during a normal 20 V contract and confirm it stays near 20 V. The input OVP sweep is done with D1 unpopulated, or with the supply current limit at 10 mA or less.
- **Owner-specified or agent choice**: Owner-specified. The owner chose TVS2200DRVR on 31 Dec 2026, and kept it on `VIN_PD` as a transient-only clamp.

### D-04 Attach capacitance

- **Requirement / why it exists**: USB-C sink bulk at attach must stay at or below 10 µF.
- **Decision**: C1 is 1 µF 50 V X7R from `VIN_PD` to GND. Buck input capacitors sit behind Q1.
- **Alternatives considered**: 10 µF on `VIN_PD` uses the whole attach budget once TVS and FET capacitance are counted. No local capacitor leaves CH224A without a nearby bypass.
- **Evidence**: USB Type-C cSnkBulk maximum is 10 µF. After the contract, cSnkBulkPd may rise to 100 µF. C1 plus D1 and Q1 Coss is well below 10 µF while Q1 is off.
- **Risk accepted**: If Q1 turns on at 5 V attach, the buck capacitors appear on VBUS and the attach limit fails.
- **How to verify**: Confirm C10, C11, C12, C20, and C22 are on `VIN_BUCK`, not `VIN_PD`. Bench: measure `VIN_20` during a 5 V attach and confirm it stays near 0 V until PG asserts.
- **Owner-specified or agent choice**: Agent choice. The 10 µF limit is a USB-C requirement.

### D-05 No input reverse-polarity FET

- **Requirement / why it exists**: USB-C VBUS polarity is fixed by the receptacle. The owner asked to keep the board simple.
- **Decision**: There is no series diode and no reverse-polarity FET on the input.
- **Alternatives considered**: A series Schottky drops voltage and dissipates heat at 3 A. A second FET pair blocks back-feed, which is D-11.
- **Evidence**: USB-C pinout. The costing base has no polarity part.
- **Risk accepted**: A damaged cable or a non-compliant source is not blocked by a polarity circuit.
- **How to verify**: Schematic has no diode between F1 and Q1 except D1 to GND. Bench: confirm `VIN_PD` is positive relative to GND with the cable plugged.
- **Owner-specified or agent choice**: Owner-specified simplicity. The omission is recorded because a reviewer will look for it.

## PD

### D-06 CH224A requests 20 V

- **Requirement / why it exists**: The sink must request 20 V from the Anker 737.
- **Decision**: U1 is CH224A. CFG1 is tied to GND. CFG2 and CFG3 are open. That is the 20 V setting `0 1 1`.
- **Alternatives considered**: CH224K is the older pin-compatible part. A PD trigger board adds a second cable path. Requesting 15 V leaves less UVLO margin and less buck headroom.
- **Evidence**: CH224A datasheet configuration table, and the v3 wiring that already requests 20 V. Anker 737 PDOs include 20 V at 5 A.
- **Risk accepted**: If 20 V is unavailable, fallback behavior and PG timing are not fully stated in the extracted datasheet.
- **How to verify**: Confirm U1 pin 9 is GND and pins 2 and 3 have no-connect marks. Bench: measure `VIN_PD` after attach and confirm 20 V.
- **Owner-specified or agent choice**: Owner-specified.

### D-07 CFG1 tied directly to GND

- **Requirement / why it exists**: The 20 V setting needs CFG1 low.
- **Decision**: U1 pin 9 is wired to GND with no resistor.
- **Alternatives considered**: A pull-down resistor adds a part and is unnecessary for a hard strap.
- **Evidence**: v3 ties CFG1 to GND. CH224A treats CFG1 as a configuration pin, not a high-current pin.
- **Risk accepted**: A solder bridge from CFG1 to a neighbor can change the requested voltage.
- **How to verify**: Netlist: U1 pin 9 is GND. Bench: if the contract is not 20 V, check CFG1 before changing firmware.
- **Owner-specified or agent choice**: Agent choice. v3 reuse.

### D-08 DP and DM left open

- **Requirement / why it exists**: The board is a power sink. It does not use USB data.
- **Decision**: U1 pins 4 and 5 are no-connect. J1 D+, D-, SBU1, and SBU2 are no-connect.
- **Alternatives considered**: Tying DP and DM together is a BC1.2 habit and is not required for this PD sink.
- **Evidence**: CH224A DP and DM absolute maximum is 3.8 V. Leaving them open avoids a 5 V data-line fault.
- **Risk accepted**: Some sources use data-line signaling for legacy charging. This board relies on CC and PD.
- **How to verify**: ERC shows those pins unconnected. Bench: the 20 V contract must succeed with data pins open.
- **Owner-specified or agent choice**: Agent choice.

This entry is the data-pin decision. Sustained overvoltage on `VIN_PD`, and the D1 current limit, are recorded in D-03. The Q1 gate rating sentence is in D-10. Diodes DS35416 Rev. 12-2 rates DMP4015SSS VGSS at ±25 V.

## Soft-start

### D-09 Single P-FET load switch

- **Requirement / why it exists**: The base board uses one 40 V P-FET, gated by CH224A PG, so the bucks stay off VBUS at attach.
- **Decision**: Q1 is DMP4015SSS-13. Pins 1-3 are the source on `VIN_PD`. Pins 5-8 are the drain on `VIN_20`. PG low turns Q1 on.
- **Alternatives considered**: AO4407A is 30 V and has less VGS margin at the TVS clamp. A back-to-back pair is D-11.
- **Evidence**: Diodes DMP4015SSS: 40 V, VGS ±25 V, RDS(on) max 11 mΩ at -10 V and 15 mΩ at -4.5 V. VGS(th) -1.5 V to -2.5 V.
- **Risk accepted**: One body diode can feed `VIN_PD` from `VIN_20` if the cable is removed while `VIN_20` is still up.
- **How to verify**: Netlist source and drain nets. Bench: at 5 V attach, `VIN_20` stays low. After the 20 V contract, `VIN_20` rises and Q1 VGS is about -8 V.
- **Owner-specified or agent choice**: Owner-specified.

### D-10 Soft-start gate network

- **Requirement / why it exists**: PG sink current is not published. The gate network must turn Q1 on without demanding a large PG current, and it must turn Q1 off when PG releases.
- **Decision**: R6 is 100 kΩ from Q1 gate to `VIN_PD`. R7 is 150 kΩ from Q1 gate to `PD_PG`. C4 is 220 nF from Q1 gate to `VIN_PD`.
- **Alternatives considered**: The v3 network used 33 kΩ and 47 kΩ because a transistor drove the gate. Those values ask PG for about 250 µA. A smaller R6 turns Q1 off sooner but lowers on-state VGS.
- **Evidence**: At 20 V, divider current is 20 / 250 kΩ = 80 µA. |VGS| = 20 × 100/250 = 8.0 V. At the 28.35 V clamp, |VGS| = 11.34 V, inside ±25 V. Turn-off time constant is R6 × C4 = 22 ms.
- **Risk accepted**: Attach VGS peak is not simulated on this revision. If C4 is too small, an attach ramp can enhance Q1 before PG asserts.
- **How to verify**: Check the three values on the schematic. Bench: scope Q1 VGS during a 5 V attach and during the 5 V to 20 V ramp. Peak |VGS| must stay below 1.5 V while PG is high.
- **Owner-specified or agent choice**: Agent choice. The costing note asked to keep PG current near 80 µA.

### D-11 No second FET for back-feed

- **Requirement / why it exists**: The owner chose the single-FET base. v3 used a back-to-back pair to block back-feed.
- **Decision**: Q6 is omitted. Q1 body diode is the only reverse path from `VIN_20` to `VIN_PD`.
- **Alternatives considered**: Restoring the v3 pair blocks back-feed and doubles the switch drop. That drop is not in the Pi inlet budget, but it is extra loss and two more gate parts.
- **Evidence**: Costing base and the first-principles review both accept one P-FET. DMP4015SSS body diode is intrinsic to the SO-8 device.
- **Risk accepted**: Unplugging J1 while a buck or a held-up `VIN_20` is present can put voltage back onto the receptacle.
- **How to verify**: Schematic has one DMP4015SSS on the input switch. Bench: after unplug, measure J1 VBUS and confirm it falls. If it stays up, the body diode is feeding the connector.
- **Owner-specified or agent choice**: Owner-specified base. The back-feed risk is an agent record.

## Input OVP

### D-12 Discrete input overvoltage cutoff

- **Requirement / why it exists**: Input OVP is a PNP plus a zener near 24 V that turns Q1 off.
- **Decision**: Q7 is MMBT3906. DZ1 is BZX84C24LT1G. Q7 emitter is `VIN_PD`. DZ1 cathode is `Q7_B`. DZ1 anode is GND. R77 is between `Q7_B` and the Q7 base.
- **Alternatives considered**: A supervisor IC adds cost and a supply pin. A 22 V zener can trip inside the 20 V contract tolerance. No input OVP leaves a failed PD contract able to pass 28 V toward the bucks. TPS56637 recommended VIN is 28 V.
- **Evidence**: BZX84C24 grade C VZ is 22.80 V to 25.60 V at 5 mA and 22.70 V to 25.50 V at 1 mA. SZ is +18.4 mV/K to +22.0 mV/K. With the D-14 current limit, trip current is about 0.65 mA to 0.70 mA. The 25 °C trip is about 23.3 V to 26.3 V.
- **Risk accepted**: At -40 °C the 1 mA minimum, the 250 Ω knee, and 22.0 mV/K give a VZ bound of about 21.20 V, still above 21 V before VEB. The trip itself is higher. The 25 °C trip window, about 23.3 V to 26.3 V, overlaps the TVS2200 VBR minimum of 24.6 V. A hot trip can sit near 27.8 V. A trip window entirely below 24.6 V is not feasible with this zener family and a 21 V contract. BZX84C22LT1G VZ minimum at 1 mA is 20.7 V, and the maximum temperature coefficient is 20.0 mV/K, so the cold 1 mA minimum is about 19.4 V, below 21 V. The C24 window stays. The OVP sweep is done with D1 unpopulated, or with the supply limited to 10 mA or less, because D1 is on `VIN_PD`.
- **How to verify**: Check Q7 emitter is `VIN_PD` and DZ1 polarity. Bench: with D1 unpopulated, or with the supply limited to 10 mA or less, raise `VIN_PD` with PG held in the on state and record the voltage where `VIN_20` collapses. Repeat cold and hot if the chamber is available.
- **Owner-specified or agent choice**: Owner-specified topology. Zener grade and trip estimate are agent work.

### D-13 Input OVP senses VIN_PD

- **Requirement / why it exists**: OVP must turn Q1 off. The sense point has to see the input even when Q1 is on.
- **Decision**: DZ1 and Q7 sense `VIN_PD`, the source side of Q1.
- **Alternatives considered**: Sensing `VIN_20` cannot see an overvoltage until Q1 is already on, and it cannot turn Q1 off if the sense node collapses with the switch.
- **Evidence**: Q1 source is `VIN_PD`. The OVP collector pulls the Q1 gate toward that source.
- **Risk accepted**: A fault that raises only `VIN_20` is not an input-OVP event. The bucks still see that node.
- **How to verify**: Netlist: Q7 emitter is `VIN_PD`. DZ1 cathode is `Q7_B`. Bench: the trip test in D-12.
- **Owner-specified or agent choice**: Agent choice.

### D-14 Input OVP resistor values

- **Requirement / why it exists**: The PNP needs a base-emitter resistor, and the collector needs a path to the Q1 gate that can override the PG pull-down.
- **Decision**: R70 is 1.00 kΩ from `VIN_PD` to `Q7_B`. R77 is 10.0 kΩ from `Q7_B` to the Q7 base. R71 is 1.50 kΩ from Q7 collector to Q1 gate.
- **Alternatives considered**: The old 100 kΩ R70 let Q7 turn on near a few microamps, where VZ is unpublished and the cold bound can fall to the 21 V contract top. A 130 Ω R70 sets about 5 mA at trip, but it does not limit current after the trip. R71 at 10 kΩ left Q1 |VGS| near 1.4 V to 1.6 V while OVP was trying to turn Q1 off.
- **Evidence**: R77 limits base current. Trip current is about 0.65 mA to 0.70 mA. With Q7 saturated, PG at 0 V, VCE(sat) 0.3 V, and 1% resistors, |VGS| of Q1 stays under 0.58 V at 28.35 V. PG sink current during the trip is about 185 µA at 28.35 V. At the clamp, zener current is about 5.7 mA and dissipation is about 128 mW.
- **Risk accepted**: The trip uses the 1 mA VZ limits and the knee impedance, because 0.65 mA is not a published test current. CH224A PG sink current is unpublished, so 185 µA still has to be measured. C4 is 220 nF and discharges through R71 at 1.50 kΩ, a time constant of 330 µs. Falling from 8 V to the 1.5 V threshold takes about 550 µs. A fast step toward 28 V can reach `VIN_BUCK` during that interval. 28 V stays under the 32 V TPS56637 absolute maximum. R71 stays 1.50 kΩ because that value is what holds Q1 |VGS| under 0.58 V while OVP is on.
- **How to verify**: Values on the schematic. Bench: during the D-12 trip, Q1 |VGS| must stay well below 1.0 V and `VIN_20` must fall. Measure PG current while OVP holds Q1 off.
- **Owner-specified or agent choice**: Agent choice. The costing note named the old R70 and left R71 as the collector resistor.

## 5 V buck

### D-15 TPS56637 Pi buck

- **Requirement / why it exists**: The Pi rail is 5 V at 5 A.
- **Decision**: U2 is TPS56637RPAR. L1 is 3.3 µH. MODE is open, which selects forced PWM. C13, C14, and C15 are Murata GRM32ER71E226KE15L, 22 µF 25 V X7R, 1210, 2.5 mm high.
- **Alternatives considered**: A 3 A buck cannot supply the Pi 5 A request. A module is larger and was the v2 approach. A review asked to replace thin 1206 16 V output capacitors. The fitted parts are already the full-height 1210 25 V parts, so the part change is not applied.
- **Evidence**: TPS56637 is the v3 5 V buck. v3 README records the 5 A role. MODE open is the v3 setting. TI SLVSEG1A Table 4: at 5 V, effective COUT is 20 µF minimum and 30 µF typical. The same datasheet says two GRM32ER71E226KE15L capacitors give 31.08 µF at 5 V DC bias, about 15.54 µF each. Three capacitors give about 46.6 µF at that 5 V figure, above both limits. A 10% tolerance on that figure still leaves about 42 µF.
- **Risk accepted**: Forced PWM has higher light-load loss. The Pi rail is not a light-load rail in normal use.
- **How to verify**: U2 value and L1 value. Bench: load J2 at 5 A and confirm the rail stays in regulation after the drop budget.
- **Owner-specified or agent choice**: Owner-specified.

### D-16 5.118 V feedback

- **Requirement / why it exists**: The Pi inlet must stay above 4.63 V at 5 A after the series drops.
- **Decision**: R20 is 76.8 kΩ 0.1% and R21 is 10.2 kΩ 0.1%. R24 is 20.0 kΩ and C17 is 100 pF, in series from `+5V1_PRE` to `FB_5V` on net `FF_5V`. Nominal output is 0.6 × (1 + 76.8/10.2) = 5.118 V.
- **Alternatives considered**: A 5.00 V setpoint leaves less inlet margin. 1% feedback widens the rail window into the OVP and inlet calculations.
- **Evidence**: TPS56637 VFB is 0.591 V to 0.609 V from -40 °C to 150 °C. With 0.1% resistors the rail window used here is 5.032 V to 5.204 V, the same window as v3.
- **Risk accepted**: The window is a calculation. DC bias of the output capacitors and load regulation are not measured yet.
- **How to verify**: Feedback values and 0.1% BOM lines. Netlist: R24 is between `+5V1_PRE` and `FF_5V`, and C17 is between `FF_5V` and `FB_5V`. Bench: measure `+5V1_PRE` at no load and at 5 A.
- **Owner-specified or agent choice**: Agent choice. The 5 V / 5 A rail is owner-specified. The setpoint reuses v3 because the inlet budget needs the 5.032 V minimum.

### D-17 Pi buck UVLO near 17 V

- **Requirement / why it exists**: A 5 V attach or a 15 V fallback must not start the Pi buck.
- **Decision**: R22 is 133 kΩ and R23 is 10.0 kΩ from `VIN_BUCK` to U2 EN.
- **Alternatives considered**: Tying EN to VIN starts the buck at 5 V. A lower divider can start on a 15 V fallback.
- **Evidence**: v3 used the same divider. TPS56637 EN rising is 1.26 V maximum. Start is about 1.18 V × (133+10)/10 = 16.9 V typical, and about 18.0 V at the maximum rising threshold.
- **Risk accepted**: The rising minimum is not published. If the actual rising threshold is well below typical, a high 15 V fallback could start the buck.
- **How to verify**: Divider values. Bench: apply 15 V on `VIN_BUCK` and confirm `+5V1_PRE` stays off. Apply 20 V and confirm it starts.
- **Owner-specified or agent choice**: Agent choice. v3 reuse.

### D-18 Two 10 µF input capacitors on the Pi buck

- **Requirement / why it exists**: The buck needs local input capacitance above 10 µF after DC bias.
- **Decision**: C10 and C11 are 10 µF 50 V 1210, and C12 is 100 nF, all on `VIN_BUCK` beside U2.
- **Alternatives considered**: One 10 µF capacitor matches the costing base and falls below the TI recommendation at 20 V.
- **Evidence**: TI SLVSEG1A recommends a ceramic capacitor over 10 µF, plus 0.1 µF. The reference design uses two 10 µF capacitors and 0.1 µF. Samsung CL32B106KBJNNNE DC-bias curve: at 20 V the capacitance is about 40% low, so one capacitor is about 6 µF effective and two are about 12 µF. C10 and C11 are CL32B106KBJNNNE, LCSC C138687.
- **Risk accepted**: The 40% figure is read from the Samsung curve, not from a measured board. Input ripple still has to be scoped.
- **How to verify**: BOM has C10 and C11. Bench: scope `VIN_BUCK` at 5 A Pi load and confirm the TPS56637 input stays above its UVLO.
- **Owner-specified or agent choice**: Agent choice.

## Pi OVP

### D-19 Series P-FET on the Pi rail

- **Requirement / why it exists**: Pi output OVP is a series P-FET with a cutoff circuit.
- **Decision**: Q8 is the series P-FET. Source is `+5V1_PRE`. Drain is `+5V1_FET`. R72 22 kΩ pulls the gate to GND, so Q8 is on while the cutoff is idle. Q9 turns Q8 off by pulling the gate up to the source.
- **Alternatives considered**: A high-side load-switch IC is the v3 approach and missed the inlet budget. A low-side switch lifts the Pi ground.
- **Evidence**: Costing Pi OVP path. Q8 must pass 5 A.
- **Risk accepted**: Q8 body diode can feed `+5V1_PRE` if the Pi is powered from another source. The bring-up rule is to power the Pi only from J2.
- **How to verify**: Q8 source and drain nets. Bench: with the rail at 5.12 V, Q8 VGS is about -5.1 V and J2 is powered. Force the trip and confirm J2 falls.
- **Owner-specified or agent choice**: Owner-specified topology. The default-on gate resistor is an agent choice.

### D-20 ATL431 Pi OVP reference

- **Requirement / why it exists**: The Pi OVP reference must stay off at the 5.204 V rail maximum, and it must not bias Q9 on during normal 5.12 V operation.
- **Decision**: U7 is ATL431AIDBZR, LCSC C134067. R75 12.4 kΩ and R76 10.0 kΩ set the reference. R74 10.0 kΩ 0805 feeds the cathode. R73 10.0 kΩ drives Q9 from the cathode.
- **Alternatives considered**: TL431AIDBZR was the previous reference. TI SLVS543S Figure 6-4 shows cathode current of about 200 µA at 2.0 V and about 300 µA near 2.3 V when VKA equals VREF. Ioff of 0.5 µA is specified only at VREF = 0. At the normal rail, REF is about 2.285 V to 2.349 V. That current through the old 2.20 kΩ R74 is enough to bias Q9, especially when hot. BZX84C5V1 plus VEB has a wide window and can false-trip below 5.204 V when hot. A supervisor IC is tighter and adds a part the owner did not require. If C134067 is unavailable at order time, ATL431BIDBZR and ATL431AQDBZR are pin-compatible SOT-23 alternates. The fitted part stays ATL431AIDBZR.
- **Evidence**: TI SLVSCV5E: ATL431A Vref 2.475 V to 2.525 V at 25 °C, VI(dev) 15 mV maximum from -40 °C to 85 °C, Iref 150 nA maximum, Imin 35 µA maximum, Ioff 0.2 µA maximum. Figure 5-5 shows about 12 µA to 15 µA near 2.30 V to 2.35 V. Pinout is pin 1 cathode, pin 2 REF, pin 3 anode, the same as the TL431 DBZ symbol. Conservative Vref used here is 2.460 V to 2.540 V. With 1% resistors, trip minimum is 2.460 × (1 + 12.276/10.10) = 5.450 V. Trip maximum is 2.540 × (1 + 12.524/9.90) + 150 nA × 12.524 kΩ = 5.755 V. Both sit above 5.204 V and below 6.0 V. Nominal trip is 2.500 × (1 + 12.4/10.0) = 5.600 V. At trip, cathode current through R74 is about 0.36 mA, above 35 µA. About 15 µA through 10.0 kΩ is 0.15 V, below the Q9 emitter-base voltage. On 2026-12-31 JLC stock was 53143 at 0.1769 USD for 1 to 49.
- **Risk accepted**: VI(dev) is a span, not a guaranteed offset from the 25 °C limits. The 2.460 V to 2.540 V band is the conservative reading used for the window. ATL431 stability with the Q9 load is not simulated. The first board still has to show that Q8 |VGS| stays near 5.1 V at the normal rail.
- **How to verify**: Divider values and U7 pinout. Bench: at 5.12 V, measure Q8 |VGS| and confirm it stays near the rail. Raise `+5V1_PRE` slowly and record the voltage where J2 turns off. The trip must stay above the measured rail maximum and below 6.0 V. The 6.0 V figure is the Pi 4 inlet absolute maximum. The Pi 5 datasheet does not publish that limit.
- **Owner-specified or agent choice**: Agent choice. The owner allowed a shunt reference when the window needs it. The ATL431 replacement follows the sub-threshold check.

### D-21 Q8 is NTTFS015P03P8ZTWG

- **Requirement / why it exists**: Worst-case Pi inlet voltage at 5 A must stay above 4.63 V. Q8 must also survive a buck high-side short that puts about 20 V on its source while the gate is still near GND. The owner asked for about 5 mΩ or less at the actual gate voltage, about -5 V.
- **Decision**: Q8 is onsemi NTTFS015P03P8ZTWG, LCSC C893905, WDFN-8. RDS(on) maximum used in the budget is 12 mΩ at -4.5 V. The Q8/Q9/U7 chain is unchanged. The land keeps the CASE 511AB drain copper. Pads 5-8 are copper and mask only. Drain paste is four 0.95 mm by 0.90 mm apertures. `duplicate_pad_numbers_are_jumpers` is no, because pad 5 overlaps the drain copper.
- **Alternatives considered**: DMP4015SSS is 15 mΩ maximum at -4.5 V and leaves less inlet margin. NTTFS008P03P8Z is 6.5 mΩ maximum at -4.5 V, 30 V, and VGS 25 V, but LCSC and JLC stock were 2 on 2026-12-31. NVMFWS2D3P04M8LT1G is 3.3 mΩ maximum at -4.5 V, but VGS is ±20 V and stock was 4. AGM30P05A is 11.3 mΩ maximum at -4.5 V and in stock, but VGS is ±20 V. FDMC013P030Z, FDMS6681Z, DMP3007SCG-7, and the SI4459ADY listing C7494507 had stock 0. A gate-source zener or a parallel FET would change the chain the owner kept. No in-stock part met both about 5 mΩ at -4.5 V and a gate rating above 21 V.
- **Evidence**: NTTFS015P03P8Z/D Rev. 2: 30 V, VGS ±25 V, RDS(on) maximum 7.5 mΩ at -10 V and 12 mΩ at -4.5 V, Qg 37 nC at -4.5 V, Ciss 2706 pF. A 20 V contract can be 21 V, so the fault |VGS| and |VDS| can reach about 21 V. 25 °C inlet: 5.032 - 5 × (0.012 + 0.002 + 0.015 + 0.040) = 4.687 V. Hot inlet, with 88 °C/W, 0.0045 /°C, and copper at +40 °C: 4.663 V. LCSC and JLC stock were 100.
- **Risk accepted**: 12 mΩ misses the 5 mΩ target. The hot RDS(on) uses a temperature-coefficient bound, not a datasheet maximum. The 88 °C/W figure is a bound for 1 oz copper. The soak measurement decides the inlet.
- **How to verify**: Q8 BOM line is NTTFS015P03P8ZTWG. Check the WDFN pinout: source on `+5V1_PRE`, gate on `Q8_G`, drain on `+5V1_FET`. Bench: at 5 A, measure Q8 drop and the Pi inlet. Inlet must stay above 4.63 V after the board and cable are warm. Force the Pi OVP and confirm J2 falls.
- **Owner-specified or agent choice**: Owner-specified chain and resistance target. The fitted part is an agent choice because no stocked part met the 5 mΩ target and the fault ratings together.

### D-22 Pi OVP divider and bias

- **Requirement / why it exists**: The ATL431 trip must sit between the rail maximum and 6.0 V, the cathode must have enough current to regulate, and R74 must stay inside its power rating on a 20 V to 28 V fault.
- **Decision**: R75 12.4 kΩ, R76 10.0 kΩ, R74 10.0 kΩ 0805, R73 10.0 kΩ, R72 22 kΩ.
- **Alternatives considered**: 11.5 kΩ / 10.0 kΩ lowers the trip toward the rail. 13.3 kΩ / 10.0 kΩ raises the maximum trip toward 6.0 V. The old R74 of 2.20 kΩ in 0603 dissipates about 164 mW at 21 V and about 316 mW at 28.35 V, above the 100 mW 0603 rating. A 4.70 kΩ 0805 dissipates about 148 mW at 28.35 V, above the 125 mW 0805 rating. R74 is 10.0 kΩ 0805, LCSC C17414, 125 mW. At 28.35 V, with the cathode near 2 V, dissipation is about 69 mW. R72 at 22 kΩ stiffens the gate pull-down. At 21 V, R72 dissipates about 20 mW.
- **Evidence**: The D-20 calculation. Nominal trip is 2.500 × (1 + 12.4/10.0) = 5.600 V.
- **Risk accepted**: 1% resistors are assumed. A wrong stuffed value moves the trip.
- **How to verify**: BOM values. Bench: the D-20 trip measurement.
- **Owner-specified or agent choice**: Agent choice.

## Pi output

### D-23 J2 advertises 3 A

- **Requirement / why it exists**: The Pi output is USB-C. The port advertises 3 A. The Pi uses `PSU_MAX_CURRENT=5000`.
- **Decision**: J2 is USB4105-GF-A. R50 and R51 are 10.0 kΩ from `+5V1_PI` to CC1 and CC2.
- **Alternatives considered**: A 5 A advertisement needs a PD source controller, which the owner excluded. No Rp leaves the Pi looking for a default USB source.
- **Evidence**: USB-C Rp for 3 A is 10 kΩ to 5 V. v3 used the same pair.
- **Risk accepted**: The advertisement is 3 A. 5 A depends on the Pi override and a 5 A cable.
- **How to verify**: R50 and R51 values. Bench: confirm the Pi boots with `PSU_MAX_CURRENT=5000` and a short 5 A cable.
- **Owner-specified or agent choice**: Owner-specified.

### D-24 No PD source chip

- **Requirement / why it exists**: The owner excluded a PD source chip on the Pi port.
- **Decision**: J2 has Rp resistors only. There is no source controller.
- **Alternatives considered**: A source controller can advertise 5 A and adds cost and firmware pins.
- **Evidence**: Owner feature set.
- **Risk accepted**: A Pi without `PSU_MAX_CURRENT=5000` may limit itself to 3 A.
- **How to verify**: Schematic has no source controller. Bench: the D-23 boot check.
- **Owner-specified or agent choice**: Owner-specified.

## 6 V buck

### D-25 LMR33630 motor buck

- **Requirement / why it exists**: The motor rail is 6 V for the Cytron MDD3A. The buck switch limits bound the inductor current.
- **Decision**: U3 is LMR33630ADDAR. L2 is 10 µH. Output capacitors C23 through C26 are Murata GRM32ER71E226KE15L, 22 µF 25 V X7R, 1210.
- **Alternatives considered**: A 2 A buck cannot cover one motor stall. A second TPS56637 can make 6 V, but the v3 motor buck is already the LMR33630. A review asked to replace thin 1206 16 V capacitors. The fitted parts are already the 1210 25 V parts.
- **Evidence**: LMR33630 Rev. F: high-side peak limit 3.85 A minimum, 4.5 A typical, 5.05 A maximum. Low-side valley limit 2.9 A minimum, 3.5 A typical, 4.1 A maximum. Those are inductor peak and valley limits, tested open loop. Using the minima, approximate maximum output current is (2.9 + 3.85) / 2 = 3.375 A. Two 6 V motors stall at about 2.3 A each, 4.6 A together. The LMR33630 example asks for 52 µF effective COUT, and it meets that with four 22 µF 1210 capacitors. TI's TPS56637 example gives 15.54 µF effective at 5 V for this same Murata part. Four capacitors are about 62 µF at that 5 V figure. At 6 V the retention is lower than at 5 V. The Murata curve was not retrieved here. The 25 V rating is above the 16 V parts in the LMR33630 example. A 10% tolerance on the 5 V figure still leaves about 56 µF. The first-board load step decides the 6 V droop.
- **Risk accepted**: 3.85 A is not a calibrated motor-current limit. A dual stall reaches the switch limits and the 6 V rail sags or hiccups. Firmware still caps duty at 50%. The Pi rail stays up because the motor buck has its own limit.
- **How to verify**: U3 and L2 values. Bench: command a dual stall at 50% duty and confirm the Pi rail stays up while the motor rail sags or hiccups.
- **Owner-specified or agent choice**: Owner-specified.

### D-26 6.00 V feedback

- **Requirement / why it exists**: The motor rail setpoint is 6 V.
- **Decision**: R30 is 100 kΩ and R31 is 20.0 kΩ. Nominal output is 1.0 × (1 + 100/20) = 6.00 V, using the LMR33630 1.0 V reference.
- **Alternatives considered**: 6.2 V reduces MDD3A margin. The motors are 6 V parts.
- **Evidence**: v3 used the same divider. LMR33630 feedback reference is 1.0 V.
- **Risk accepted**: 1% resistors widen the rail. The motor TVS is SMAJ6.5A, so the rail must stay below that standoff in normal regulation.
- **How to verify**: Divider values. Bench: measure `+6V` at no load and at 3 A.
- **Owner-specified or agent choice**: Agent choice. v3 reuse.

### D-27 Motor-rail TVS

- **Requirement / why it exists**: The base board keeps SMAJ6.5A on the 6 V rail.
- **Decision**: D2 is SMAJ6.5A from `+6V` to GND, near J3.
- **Alternatives considered**: SMAJ6.0A can conduct in normal regulation. No TVS leaves the MDD3A exposed to a cable spike.
- **Evidence**: SMAJ6.5A VRWM 6.5 V. v3 used the same part on the motor rail.
- **Risk accepted**: The TVS is a pulse clamp, not a continuous regulator.
- **How to verify**: D2 polarity and net. Bench: `+6V` stays below 6.5 V in normal regulation.
- **Owner-specified or agent choice**: Owner-specified.

### D-28 No motor regen Schottky

- **Requirement / why it exists**: v3 fitted a Schottky that a later review judged unnecessary for this motor load.
- **Decision**: There is no Schottky from `+6V` to `VIN_BUCK`.
- **Alternatives considered**: A Schottky can carry regen into the input capacitors. It also adds a part and a leakage path.
- **Evidence**: v3 review note that the motor regen diode was not required for the MDD3A case used there. D2 still clamps `+6V`.
- **Risk accepted**: Regen can lift `+6V` until D2 conducts. It does not have a dedicated path back to 20 V.
- **How to verify**: Schematic has no diode from `+6V` to `VIN_BUCK`. Bench: spin a motor and watch `+6V` stay inside the D2 clamp.
- **Owner-specified or agent choice**: Agent choice.

### D-29 Motor buck support parts

- **Requirement / why it exists**: LMR33630 needs boot, VCC, and input capacitors.
- **Decision**: C20 10 µF and C22 220 nF on `VIN_BUCK`. C27 100 nF boot. C28 1 µF on VCC. These match the v3 motor buck.
- **Alternatives considered**: A smaller input bank saves area and raises ripple.
- **Evidence**: v3 motor-buck values. LMR33630 datasheet application circuit.
- **Risk accepted**: DC bias reduces ceramic capacitance.
- **How to verify**: BOM values. Bench: the rail starts when EN is high and `VIN_BUCK` is 20 V.
- **Owner-specified or agent choice**: Agent choice. v3 reuse.

## Enable

### D-30 GPIO17 drives the motor-buck enable

- **Requirement / why it exists**: GPIO17 enables the 6 V buck. The rail is off by default. EN must stay inside VIN + 0.3 V when the board input is unpowered.
- **Decision**: J4 pin 5 is GPIO17. R32 10.0 kΩ goes to the Q10 base. R33 100 kΩ holds that base low. Q10 is MMBT3904. Q10 collector drives the Q11 base through R35 20.0 kΩ. R34 100 kΩ holds the Q11 base at `VIN_BUCK`. Q11 is MMBT3906. Q11 emitter is `VIN_BUCK`. Q11 collector is `EN_MOT`. R36 100 kΩ holds `EN_MOT` low.
- **Alternatives considered**: The old divider, R32 1.00 kΩ and R33 10.0 kΩ, put EN at 3.0 V when GPIO17 was high and VIN was 0 V. A Schottky from EN to `VIN_BUCK` does not hold EN at 0 V when VIN is 0 V and the GPIO is 3.3 V. A BSS138 follower was not used. An always-on motor rail violates the default-off requirement.
- **Evidence**: LMR33630 EN rising threshold is 1.20 V to 1.26 V. EN absolute maximum is -0.3 V to VIN + 0.3 V. When `VIN_BUCK` is 0 V, Q11 cannot source and R36 holds EN at 0 V. When GPIO17 is high and `VIN_BUCK` is present, Q11 saturates and EN sits near `VIN_BUCK`.
- **Risk accepted**: Q11 forward base-emitter voltage clamps near 0.75 V. R35 limits that base current to about 1 mA. Firmware must still set GPIO17, and the floating case must leave the rail off.
- **How to verify**: Netlist: GPIO17 reaches Q10, and `EN_MOT` is Q11 collector with R36 to GND. Bench: with J1 unpowered and GPIO17 high, `EN_MOT` stays near 0 V. With GPIO17 floating and 20 V present, `+6V` stays off. With GPIO17 high and 20 V present, `+6V` starts.
- **Owner-specified or agent choice**: Owner-specified enable and default-off. The level shift is an agent choice required by the EN absolute maximum.

### D-31 Enable resistor values

- **Requirement / why it exists**: The base resistor limits GPIO current. The pull-downs set the default-off state.
- **Decision**: R32 10.0 kΩ, R33 100 kΩ, R34 100 kΩ, R35 20.0 kΩ, R36 100 kΩ.
- **Alternatives considered**: The old 1.00 kΩ / 10.0 kΩ divider cannot stay inside the EN rating when VIN is 0 V. No pull-down leaves EN floating, which the LMR33630 datasheet forbids.
- **Evidence**: GPIO17 at 3.3 V turns Q10 on through R32. R33 holds Q10 off when GPIO17 is low or floating. R34 holds Q11 off when Q10 is off. R36 holds EN low when Q11 is off.
- **Risk accepted**: A Pi internal pull on GPIO17 can fight R33. Firmware must drive the pin.
- **How to verify**: Values. Bench: leave J4 pin 5 open and confirm `+6V` is off.
- **Owner-specified or agent choice**: Agent choice.

### D-32 Enable stays inside the EN rating when VIN is 0 V

- **Requirement / why it exists**: LMR33630 EN absolute maximum is VIN + 0.3 V. GPIO17 can be high while the board input is unpowered.
- **Decision**: EN is driven from `VIN_BUCK` through Q11. When `VIN_BUCK` is 0 V, R36 holds EN at 0 V.
- **Alternatives considered**: A bring-up rule alone leaves a hardware path that can exceed the rating. A Schottky clamp does not keep EN at 0 V when the GPIO is high and VIN is 0 V.
- **Evidence**: With `VIN_BUCK` at 0 V, the Q11 emitter is at 0 V, so the collector cannot pull EN up. R36 holds `EN_MOT` at GND.
- **Risk accepted**: The first board still has to show EN stays near 0 V in that unpowered case.
- **How to verify**: Schematic has Q11 between `VIN_BUCK` and `EN_MOT`. Bench: drive GPIO17 high with J1 unpowered and measure `EN_MOT`.
- **Owner-specified or agent choice**: Agent choice. The hardware fix is required by the EN absolute maximum.

## Sensing

### D-33 Three INA226 monitors

- **Requirement / why it exists**: Current and voltage sensing is required on the 20 V input, the 5 V Pi rail, and the 6 V motor rail.
- **Decision**: U4 measures the input after Q1. U5 measures the Pi rail after Q8. U6 measures the motor rail. All three are INA226AIDGSR on one I2C bus.
- **Alternatives considered**: One input monitor leaves the output rails unmeasured. INA219 has a lower common-mode range and is a poor fit for 20 V.
- **Evidence**: INA226 SBOS547C: bus voltage 0 V to 36 V, common-mode 0 V to 36 V independent of VS, VS 2.7 V to 5.5 V.
- **Risk accepted**: The monitors are dark until the Pi 3.3 V rail is up. They cannot supervise startup before the Pi boots.
- **How to verify**: Three INA226 symbols and the shunt order. Bench: `i2cdetect` shows 0x40, 0x41, and 0x44 after the Pi boots.
- **Owner-specified or agent choice**: Owner-specified.

### D-34 Shunt values

- **Requirement / why it exists**: The owner suggested 10 mΩ, 2 mΩ, and 5 mΩ and asked for a re-derivation.
- **Decision**: RS1 is 10 mΩ on the input, PSA FMF25FPJR010-LH, LCSC C105366. RS2 is 2 mΩ on the Pi rail, TA-I Tech RLP25FEER002, LCSC C160590. RS3 is 5 mΩ on the motor rail, RALEC LR2512-22R005F4, LCSC C108931. All three are 2512, 1%, 2 W. RS2 uses the TA-I land for R ≤ 4 mΩ: pads 3.1 mm by 4.0 mm, inner gap 1.3 mm. RS1 uses the PSA FMF25 land for 3 mΩ to 220 mΩ. RS3 uses the RALEC land for 4.1 mΩ to 75 mΩ. Each footprint has only the two datasheet pads. Kelvin sense traces leave the inner edges of pads 1 and 2. `duplicate_pad_numbers_are_jumpers` is no. RS2 is at (75.00, 49.20) and RS3 is at (74.20, 55.20). Center spacing is 6.05 mm.
- **Alternatives considered**: 5 mΩ on the Pi rail drops 25 mV at 5 A and spends 0.125 V of a 0.127 V series budget. 10 mΩ on the motor rail drops 46 mV at 4.6 A and dissipates 0.21 W. 2 mΩ on the input gives only 5 mV at 2.5 A, close to the INA226 offset.
- **Evidence**: INA226 shunt range is ±81.92 mV. LSB is 2.5 µV. Offset is ±10 µV. RS1 at 5 A is 50 mV and 0.25 W. RS2 at 5 A is 10 mV, 0.05 W, LSB 1.25 mA, offset ±5 mA. RS3 at 4.6 A is 23 mV and 0.106 W. All three stay inside ±81.92 mV and 2 W.
- **Risk accepted**: RS2 resolution is coarse. Routing still has to take each Kelvin trace from the inner pad edge to the matching INA226 input, separate from the high-current copper on the outer pad edge.
- **How to verify**: Shunt values and order in the power path. `scripts/check_v4_footprint_jumpers.py` fails if any v4 footprint sets `duplicate_pad_numbers_are_jumpers yes`. Bench: compare INA226 current with a meter at 1 A and at the rail maximum.
- **Owner-specified or agent choice**: Agent choice after re-derivation. The chosen values match the suggestion.

### D-35 INA226 address straps

- **Requirement / why it exists**: Three devices share one bus and need different addresses.
- **Decision**: U4 is 0x40, A1 = GND and A0 = GND. U5 is 0x41, A1 = GND and A0 = VS. U6 is 0x44, A1 = VS and A0 = GND. Straps go to GND or to the INA226 VS pin. There are no strap resistors.
- **Alternatives considered**: Resistor straps add six parts. Address 0x45 needs both pins at VS and is unused.
- **Evidence**: SBOS547C address table: A1/A0 GND/GND = 0x40, GND/VS = 0x41, VS/GND = 0x44.
- **Risk accepted**: A wrong strap collides with another monitor. v1 already used 0x40 and 0x44, so firmware addresses stay familiar.
- **How to verify**: Netlist straps. Bench: `i2cdetect -y 1` shows exactly those three addresses.
- **Owner-specified or agent choice**: Agent choice.

### D-36 Shared ALERT on GPIO24

- **Requirement / why it exists**: Three ALERT pins are open-drain and wire-ORed to one GPIO with one pull-up. The owner left the GPIO open.
- **Decision**: U4, U5, and U6 ALERT pins join `ALERT`. R80 is 10.0 kΩ from `ALERT` to `3V3_PI`. J4 pin 6 carries ALERT. The Pi pin is GPIO24, header pin 18.
- **Alternatives considered**: Three GPIO pins use more header pins. GPIO22 and GPIO23 are v1 functions and are unused on v4, but GPIO24 is the v1 INA226 alert pin.
- **Evidence**: SBOS547C: Alert is open-drain. v1 README: Alert pull-up 10 kΩ, GPIO24.
- **Risk accepted**: One GPIO cannot say which monitor asserted. Firmware must read all three status registers. R80 stays 10.0 kΩ. If GPIO24 still has a 50 kΩ pull-down before firmware starts, the divider sits near 2.75 V, above a 2.0 V high. A 4.7 kΩ pull-up is optional and is not fitted.
- **How to verify**: One pull-up, three alert pins on `ALERT`, J4 pin 6. Bench: force a bus undervoltage limit and confirm GPIO24 falls.
- **Owner-specified or agent choice**: Shared pull-up is owner-specified. GPIO24 is an agent choice.

### D-37 INA226 supply is Pi 3.3 V

- **Requirement / why it exists**: The monitors are powered from Pi 3V3.
- **Decision**: J4 pin 1 is `3V3_PI`. Each INA226 has a 100 nF bypass: C41, C51, and C61.
- **Alternatives considered**: A local 3.3 V regulator lets the monitors run before the Pi boots and adds parts. The owner specified Pi 3V3.
- **Evidence**: INA226 VS range 2.7 V to 5.5 V. Pi 3.3 V is inside that range.
- **Risk accepted**: No telemetry exists until the Pi has booted from the 5 V rail.
- **How to verify**: VS pins are `3V3_PI`. Bench: monitors answer on I2C only after the Pi is powered.
- **Owner-specified or agent choice**: Owner-specified.

### D-38 No extra I2C pull-ups

- **Requirement / why it exists**: SDA and SCL go to the Pi. Extra pull-ups can overload the open-drain drivers.
- **Decision**: J4 pin 3 is SDA and pin 4 is SCL. The board has no I2C pull-up resistors.
- **Alternatives considered**: 2.2 kΩ pull-ups on the board, in parallel with the Pi pull-ups, raise the sink current.
- **Evidence**: v1 README: Pi 5 I2C1 already has pull-ups. Confirm the fitted Pi value before adding more.
- **Risk accepted**: A Pi image or carrier without I2C pull-ups leaves the bus idle.
- **How to verify**: No resistor from SDA or SCL to 3V3. Bench: `i2cdetect` succeeds on the Pi that will fly.
- **Owner-specified or agent choice**: Agent choice. v1 reuse.

## LEDs

### D-39 Three status LEDs

- **Requirement / why it exists**: Status LEDs are required for PD OK, the Pi rail, and the motor rail.
- **Decision**: D10, D11, and D12 are KT-0603R. D11 is fed from `+5V1_PI` through R61 1.00 kΩ. D12 is fed from `+6V` through R62 1.00 kΩ.
- **Alternatives considered**: One LED cannot show three rails. A GPIO LED needs firmware and a Pi pin.
- **Evidence**: v3 used the same LED part. At 5.1 V, R61 current is about 3 mA. At 6 V, R62 current is about 4 mA.
- **Risk accepted**: LED current is part of the rail load. It is small next to 5 A.
- **How to verify**: LED nets. Bench: D11 lights only when J2 is powered. D12 lights only when the motor rail is on.
- **Owner-specified or agent choice**: Owner-specified.

### D-40 PD LED is fed from VIN_20

- **Requirement / why it exists**: The PD OK LED must not depend on an unpublished PG sink current.
- **Decision**: D10 is fed from `VIN_20` through R60 10.0 kΩ. It lights when Q1 has turned on, not when PG itself sinks LED current.
- **Alternatives considered**: Driving D10 from PG, as v3 did, needs PG to sink about 2 mA. That current is unverified.
- **Evidence**: At 20 V, R60 current is about 1.8 mA. PG only has to sink the R7 current, about 80 µA.
- **Risk accepted**: D10 shows that `VIN_20` is up. It does not prove the negotiated voltage is 20 V if Q1 were on at a lower voltage.
- **How to verify**: R60 is on `VIN_20`. Bench: D10 stays off at 5 V attach and lights after the 20 V contract.
- **Owner-specified or agent choice**: Agent choice.

## Connectors

### D-41 J4 pinout

- **Requirement / why it exists**: The Pi connector carries GND, GPIO17, 3V3, SDA, SCL, and ALERT. The owner listed the signals and left the pin order open.
- **Decision**: J4 is JST B6B-XH-A. Pin 1 `3V3_PI`, pin 2 GND, pin 3 SDA, pin 4 SCL, pin 5 GPIO17, pin 6 ALERT.
- **Alternatives considered**: The v1 10-pin order does not fit six signals. Putting GPIO17 on pin 1 matches v3 and splits the power pins.
- **Evidence**: v1 J4 pin 1 is 3V3 and pin 6 is Alert. This order keeps those two positions.
- **Risk accepted**: A cable built to the v3 2-pin order will not fit J4. The pinout is in the README.
- **How to verify**: J4 pin nets. Bench: continuity from J4 to the named Pi header pins before power is applied.
- **Owner-specified or agent choice**: Signal list is owner-specified. Pin order is an agent choice.

### D-42 J3 has no polarity protection

- **Requirement / why it exists**: The owner excluded polarity protection on the motor terminal and excluded an eFuse.
- **Decision**: J3 is the Phoenix MKDS 1,5/2-5,08 terminal. Pin 1 is `+6V`. Pin 2 is GND. There is no series diode.
- **Alternatives considered**: A series diode drops voltage at motor current. An eFuse is the part v4 removed to recover the Pi inlet budget.
- **Evidence**: Owner feature set. MDD3A supply is 6 V.
- **Risk accepted**: A reversed motor cable reverse-biases the MDD3A input. The board does not block that.
- **How to verify**: J3 nets and no series diode. Bench: confirm polarity with a meter before connecting the MDD3A.
- **Owner-specified or agent choice**: Owner-specified.

## Layout

### D-43 Board size and stack

- **Requirement / why it exists**: The three-rail board target is about 72 × 48 mm, 4 layers.
- **Decision**: Outline is 72 × 48 mm, from (20, 20) to (92, 68). Stack is 4 layers, 1.6 mm, JLCPCB JLC04161H-7628, 1 oz outer copper and 0.5 oz inner copper. H1-H4 are M3 holes.
- **Alternatives considered**: 70 × 45 mm was the motor-only estimate. Two layers cannot hold the 5 A return and the ground plane as cleanly.
- **Evidence**: Owner message accepting about 72 × 48 mm with all three rails. v3 used the same stack.
- **Risk accepted**: Placement is legal and not a finished floorplan. The owner routes the board. Copper drop still has to stay inside the 15 mΩ budget. The 2 oz outer evaluation is in D-46. The stack stays 1 oz outer.
- **How to verify**: PCB outline coordinates. Bench: after routing, measure the Pi path resistance.
- **Owner-specified or agent choice**: Size target is owner-specified. The exact outline origin is an agent choice so the USB check can use fixed edges.

### D-44 USB-C orientation and unrouted placement

- **Requirement / why it exists**: The board is placed and not routed, like v3. USB-C receptacles must face outward.
- **Decision**: J1 is at (23.675, 44) rotated -90°. J2 is at (88.325, 44) rotated +90°. Mating faces sit on X = 20 mm and X = 92 mm. J3 is on the top edge, rotated 180°. J4 is on the bottom edge.
- **Alternatives considered**: Inboard USB connectors cannot mate. A routed board is outside this revision.
- **Evidence**: USB4105 mating line is local y = +3.675 mm. The orientation script checks both boards.
- **Risk accepted**: courtyard packing is legal. L1 is at (67.10, 40.80) rotated 180° (pad 1 `SW_5V` facing U2) and L2 is at (44.90, 49.20), against the U2 and U3 courtyards. C51 moved to (68.00, 54.50) beside U5 so L1 could close on U2. C27 is at (39.40, 42.20) so L2 could close on U3, and C28 sits at (36.75, 52.75) rotated 180° directly below U3 pin 6 (`VCC_6V`, pad-to-pad 3.1 mm) with no courtyard overlap. R73 is at (59.20, 37.40) beside Q9. R36 is at (29.40, 49.63) beside U3. R33 is at (55.75, 62.20) beside Q10. Center-to-center distances are U2 to L1 8.7 mm, U3 to L2 10.4 mm, U5 to RS2 9.3 mm, U6 to RS3 4.3 mm, R50 to J2 6.8 mm, R77 to Q7 5.7 mm, D2 to J3 10.8 mm, R73 to Q9 4.0 mm, R36 to U3 5.1 mm, and R33 to Q10 4.3 mm. D2 already sits against the J3 courtyard. Routing still has to keep the 5 A path, the buck loops, and the shunt Kelvin connections short.
- **How to verify**: `scripts/check_usb_c_orientation.py`. Visual check that J3 wire openings face the top edge. Bench: plugs mate after routing and assembly.
- **Owner-specified or agent choice**: Placed-not-routed is owner-specified. Connector coordinates are an agent choice.

### D-45 JLC placement file

- **Requirement / why it exists**: JLCPCB places parts from `jlc-cpl.csv`. The file has to match the Gerber origin and the EasyEDA footprint orientation.
- **Decision**: `jlc-cpl.csv` is written by `export_jlc_cpl.py`. The script runs `kicad-cli pcb export pos`, which already negates KiCad Y. Rotation starts from that native angle. SOIC, SSOP, TSSOP, WSON-6, and WDFN-8 add 270°. SOT-23 adds 180°. HSOP-8 and the other packages keep the native angle. J3 and J4 use the pad centroid, with Y negated. Mid Y is negative.
- **Alternatives considered**: Copying KiCad `(at)` coordinates leaves Mid Y positive and mirrors the board against the Gerbers. The older community table used SOT-23 -90°. That angle does not match the EasyEDA SOT-23 footprint, which puts pin 1 at the bottom-right. A +90° offset for D1 is the opposite of the SOIC convention already used on this board. U3 stays at 0° because the EasyEDA HSOP-8 footprint for C841384 puts pin 1 at the top-left.
- **Evidence**: Native export of C1 is Mid Y -22.225. EasyEDA C523793 and C893905 put pin 1 on the bottom edge. EasyEDA C20526 and C134067 put pin 1 at the bottom-right. J3 pad centroid is (49.46, 25.80). J4 pad centroid is (44.25, 63.50). The review centroids (49.46, 26.10) and (44.25, 64.03) do not match the pads.
- **Risk accepted**: The offsets follow the EasyEDA footprints checked for these LCSC numbers. JLCPCB can change a library footprint. J1 and J2 EasyEDA heads sit 1.32 mm closer to the signal row than the KiCad origin. The Q8 EasyEDA head is offset 0.735 mm toward pins 1-4. The CPL keeps the KiCad origins. The 3D assembly preview is the check at order time.
- **How to verify**: `python3 hardware/power-board-v4/export_jlc_cpl.py`. Confirm every Mid Y is negative, D1 and Q8 are 270°, U3 is 0°, SOT-23 parts are 180°, and J3/J4 match the centroids above. At order time, check the JLC 3D preview for U1-U7, D1, D2, D10-D12, Q1, Q7-Q11, DZ1, J1, and J2. On J1 and J2, look for a 1.32 mm shift toward the board edge. On Q8, look for a 0.735 mm shift toward pins 1-4.
- **Owner-specified or agent choice**: Agent choice.

### D-46 Buck thermal placement and copper

- **Requirement / why it exists**: The board must survive 5 A on the Pi rail. Realistic Pi load is under 3 A. U2 has no thermal pad, and the LMR33630 thermal curves assume heavier copper than this stack.
- **Decision**: U2 is at (74.60, 36.40). Its courtyard top is 14.2 mm inboard from Y = 20. Three GND vias stitch U2: (74.395, 34.15) beside PGND pad 9, (73.075, 32.45) beside C11 pad 2, and (76.975, 31.58) beside C12 pad 2. U3 keeps the eight thermal vias already in its footprint. The stack stays JLC04161H-7628, 1 oz outer and 0.5 oz inner. Bring-up adds an IR check after 30 minutes at 5 A Pi and 3 A motor.
- **Alternatives considered**: JLC multilayer boards can use 2 oz outer copper. The capability page lists 2 oz outer copper and a 0.15 mm minimum track and space on multilayer 2 oz. A live 2 oz quote was not obtained. Halving the 15 mΩ copper budget would gain about 37 mV at 5 A. That gain is not taken, because the quote and the routed resistance are both unknown, and the present inlet budget already clears 4.63 V.
- **Evidence**: TPS56637 RθJA is 49.1 °C/W on the JEDEC board, and the package has no thermal pad. U2 previously sat about 1.2 mm from the top edge. LMR33630 Figure 9-3 assumes 2 oz outer and 1 oz inner copper, and the recommended junction limit is 125 °C. The review junction temperatures were not re-derived as measurements.
- **Risk accepted**: Moving U2 inboard and adding vias improves the heat path. It does not prove the 5 A junction temperature. The IR check decides. Realistic load under 3 A has more margin than the 5 A survival check.
- **How to verify**: U2 courtyard top is at least 10 mm from Y = 20. The three standalone vias are GND and sit beside U2 pad 9, C11 pad 2, and C12 pad 2. Bench: the README IR step.
- **Owner-specified or agent choice**: Agent choice. The 5 A survival requirement is owner-specified.

## Unverified / open questions

- CH224A PG sink current is not in the extracted datasheet. D-10 keeps the normal on-state PG current at 80 µA. D-14 needs about 185 µA while OVP holds Q1 off. The first board still has to show that PG can sink that current.
- CH224A PG behavior at 5 V attach and on a 15 V fallback is not confirmed. D-04 and D-17 depend on Q1 staying off until the 20 V contract, and on the bucks staying off at 15 V. Bring-up scopes PG and `VIN_20` through that ramp.
- Q1 attach VGS was not simulated on this revision. D-10 needs a scope capture.
- BZX84C24LT1G trip at about 0.65 mA, including the cold knee, is not measured. D-12 uses the 1 mA limits, the knee impedance, and the temperature coefficient.
- ATL431 trip window uses a conservative reading of VI(dev). D-20 needs a measured trip on the first board, and a check that Q8 |VGS| stays near 5.1 V at the normal rail.
- NTTFS015P03P8Z RDS(on) at temperature is not a datasheet maximum. D-21 uses a 0.0045 /°C bound. The hot inlet margin is 33 mV before measurement.
- TVS2200 clamp maximum is 28.35 V. That is under the CH224A 32 V absolute maximum and 0.35 V above the TPS56637 28 V recommended maximum. D-03 records that.
- LMR33630 switch limits are not a calibrated motor-current limit. D-25 records the dual-stall check.
- Pi 5 absolute maximum inlet voltage is not published. The 6.0 V ceiling used here is the Pi 4 figure.
- Copper drop of 15 mΩ and the 40 mΩ path from the J2 pads to the Pi inlet are budgets, not measurements.
- BOM total is 17.6941 USD, about 16.60 EUR. D1 and U7 are priced from JLCPCB.
- The PCB is placed and not routed. Silkscreen overlaps are warnings. Kelvin routing of RS1, RS2, and RS3 is still required, from the inner edges of pads 1 and 2.
- JLC placement offsets are in D-45. Check the JLC 3D assembly preview before ordering, including the J1/J2 1.32 mm head offset and the Q8 0.735 mm head offset.
- Output-capacitor effective capacitance at 6 V is scaled from the TI 5 V figure for the same Murata part. The Murata curve was not retrieved. D-25 records that.
- A live JLC quote for 2 oz outer copper was not obtained. D-46 keeps the 1 oz stack.
