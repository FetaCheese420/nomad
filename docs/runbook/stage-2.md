# Stage 2 — Power and continuity gate

Hard safety gate. Stages 0 and 1 are done. Nothing in this stage arms the motors. The pack is handled with the connector open until the checks say otherwise, and even then you do not drive.

Read [power and wiring](../hardware/power-wiring.md) before the first probe. The pre-power checklist on that page is the same physics. This stage is the order.

<div class="nomad-contract">
  <section>
    <h2>Enter when</h2>
    <p>Stages 0 and 1 are gated. Pack capped. Meter proved. No motor command path is live.</p>
  </section>
  <section>
    <h2>Leave when</h2>
    <p>Pack inspected, shorts open, fuse and alarm fitted, common ground proved, <code>5VO</code> open, Path A or Path B named, power order written down. No track has moved under power.</p>
  </section>
</div>

!!! danger "Do not energize the motors in this stage"

    The MDD3A accepts 4–16 V. The ROB0128 motors are 6 V rated and 2–7.5 V operating. A 3S pack is about 11.1 V nominal and 12.6 V full. The MDD3A test buttons command full duty and bypass the 50% cap. Do not press them. `5VO` is 5 V at 200 mA. It does not feed the Pi.

### 2.1 Meter on an unpowered bench { #step-2-meter .nomad-step data-stage="2" data-step="meter" }

Pack disconnected. Anker 737 unplugged from the Pi. MDD3A motor terminals empty. Meter on continuity, proved again by shorting the probes.

```text
Probes shorted: beep. Probes apart: silence. Then start.
```

!!! success "Expected result"

    Every connector you are about to touch is open. The meter still distinguishes a short from an open.

??? failure "If this fails…"

    - **Symptom.** You are about to check continuity with the pack clicked in "just for a second".
    - **Cause.** Continuity mode on a live pack is not a continuity check.
    - **Fix.** Disconnect the pack. If you already clicked it, unplug it before the next step. A live continuity beep is not a pass.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 2.1 passed</label></p>

### 2.2 LiPo inspection, polarity, and storage { #step-2-lipo .nomad-step data-stage="2" data-step="lipo" }

Pack still disconnected from the MDD3A. Read [3S LiPo handling](../hardware/power-wiring.md#3s-lipo-handling).

1. Inspect the wrap, leads, and balance connector. Reject a puffed, torn, or hot pack.
2. Meter on DC volts. Measure pack voltage at the main leads. Write the reading. A full 3S is about 12.6 V. Confirm red is positive at the connector you will use. Do not trust lead color alone.
3. Confirm the pack connector mates with the planned fuse holder and MDD3A input. Write capacity, C-rating, and connector in the build log, or TBD.
4. Note storage: about 3.8 V per cell when the pack will sit unused. Do not leave a full pack on the chassis after this stage.

!!! success "Expected result"

    The pack is undamaged, pack voltage and polarity are written down, and the connector type is written down or TBD. The pack is still not connected to the MDD3A.

??? failure "If this fails…"

    - **Symptom.** The pack is puffed, or the meter shows a cell far below the others.
    - **Cause.** Damage or a failed cell.
    - **Fix.** Do not connect that pack. Move it to a fire-safe container. This gate stays open.
    - **Symptom.** Polarity at the connector disagrees with the MDD3A VB+ / VB− marks.
    - **Cause.** An adapter or a rewired lead.
    - **Fix.** Stop. Rewire so VB+ is pack positive. Do not "try it and see".

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 2.2 passed</label></p>

### 2.3 No 3S-to-GND or 5V-to-GND short { #step-2-shorts .nomad-step data-stage="2" data-step="shorts" }

With the pack and the bank disconnected, measure at the connectors, not through wire color.

| Pair | Required reading |
| --- | --- |
| Pack positive to pack negative | Open |
| Pack positive to Pi GND | Open |
| Pi 5 V (header or USB-C VBUS, unpowered) to Pi GND | Open, after any brief capacitor beep dies |
| Pack positive to Pi 5 V | Open. Phase 1 keeps the pack and the bank apart |

Write the four readings in the build log.

!!! success "Expected result"

    All four pairs are open. A capacitor beep that stops is recorded as open. A beep that holds is a short, and the stage stops.

??? failure "If this fails…"

    - **Symptom.** Pack positive beeps to Pi GND or to Pi 5 V.
    - **Cause.** A motor lead, a GPIO wire, or `5VO` is already tying the rails together.
    - **Fix.** Remove every wire on the MDD3A and the header. Repeat the four pairs. Do not look for the short with the pack connected.
    - **Symptom.** 5 V to GND beeps and keeps beeping.
    - **Cause.** A solder bridge, a pinched USB-C lead, or the lidar 5 V shorted at the adapter.
    - **Fix.** Split the loom until the beep follows one connector. Repair that connector. An unpowered short is the last cheap failure in this build.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 2.3 passed</label></p>

### 2.4 Inline fuse, 5–7.5 A { #step-2-fuse .nomad-step data-stage="2" data-step="fuse" }

Fit an inline **automotive blade fuse (ATC/ATO or mini blade, fast-acting) or fast-blow glass/ceramic fuse rated 5 A to 7.5 A (≥ 32 V DC)** in the pack positive lead, immediately before the MDD3A.

Why this rating — and what it does and does not protect:

- The ROB0128 published stall current at 6 V is 2.3 A per motor (4.6 A across two stalled motors at 6 V). On a full 3S LiPo (12.6 V), peak PWM pulse stall current is roughly **2×** that 6 V figure (~4.6 A per motor during the on-pulse), while the MDD3A is rated **3 A continuous / 5 A peak (< 5 s) per channel**. At the Phase 1 50% duty cap, average dual-motor current stays inside the 5–7.5 A band (5 A is the tight bench limit; 7.5 A avoids nuisance trips on brief dual-track startup transients).
- This inline fuse protects the **3S LiPo pack and wiring harness from dead shorts, sustained over-current, and fire**. It does **not** protect the 6 V motors from 12.6 V over-voltage pulses — that protection is the 50% software duty cap (Path A) or a regulated 6 V buck / 2S supply (Path B) in Step 2.8.

The fuse holder protects the pack and harness; for battery runs, pair it with a dedicated **single-action physical kill switch / normally-closed E-STOP (≥ 10 A DC)** or a one-hand quick-pull XT60 disconnect in reach, because an automotive blade fuse holder often requires two hands and is not rated for load-breaking DC stall current. First live MDD3A bring-up in Stage 5 starts on a current-limited 6.0 V bench supply before a battery is connected.

Record the fitted fuse type and rating in the build log (see also the [pre-power-on checklist](../hardware/power-wiring.md#pre-power-on-checklist)).

!!! success "Expected result"

    The pack positive cannot reach the MDD3A without passing through a pullable fuse holder fitted with an automotive blade or fast-blow fuse rated between 5 A and 7.5 A (≥ 32 V DC). The fitted type and rating are written down in the build log.

??? failure "If this fails…"

    - **Symptom.** The only fuse on the bench is 15 A or larger, or there is no fuse.
    - **Cause.** A pack lead from another model was reused.
    - **Fix.** Fit a fuse inside 5–7.5 A before the pack is connected. A missing fuse is a failed gate, not a note to add later.
    - **Symptom.** The fuse is on the negative lead only.
    - **Cause.** The disconnect does not open the positive feed.
    - **Fix.** Move it to the positive lead.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 2.4 passed</label></p>

### 2.5 LiPo alarm { #step-2-alarm .nomad-step data-stage="2" data-step="alarm" }

Fit a cell-voltage alarm on the pack balance connector. Write the alarm threshold in the build log. The pack's own empty cutoff is still unmeasured. Typical 3S practice is to alarm near 3.5 V per cell. Confirm against the pack label. The alarm is what tells you to stop before you discover that cutoff with a swollen pack.

The alarm is not a substitute for the fuse.

!!! success "Expected result"

    The alarm is on the balance lead, it powers from that lead, and the threshold is written down. Tug the balance plug once. It stays seated.

??? failure "If this fails…"

    - **Symptom.** The alarm is silent and dark with the balance plug fitted.
    - **Cause.** The plug is reversed, or the alarm is a pack-voltage buzzer that needs the main lead.
    - **Fix.** Match the balance polarity to the alarm. If the unit needs the main lead, it still does not replace the balance check. Use an alarm that reads the cells.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 2.5 passed</label></p>

### 2.6 Common ground { #step-2-ground .nomad-step data-stage="2" data-step="ground" }

Tie Pi GND to MDD3A logic GND before any PWM wire is attached. LD19 GND joins the same reference through USB when that loom is fitted. On the MDD3A, confirm continuity between the logic GND pin and VB−. The datasheet draws them as the controller return and the pack return. The [power diagram](../hardware/power-wiring.md#common-ground-and-rails) marks that link as a check, not as a net already traced.

Pack still disconnected while you ohm this out. Write which Pi GND header pin you used. When preparing the four PWM signal leads (`M1A`–`M2B`) for Stage 5, include a **1 kΩ inline series protection resistor** on each line (between Pi GPIO and MDD3A input, to limit fault current if an MDD3A manual test button back-feeds 5 V) and an external **10 kΩ pull-down resistor** from each MDD3A input (MDD3A side of the 1 kΩ resistor) to MDD3A GND. With Pi and motor power disconnected, meter each of `M1A`, `M1B`, `M2A`, and `M2B` to MDD3A GND and confirm **≤ 10 kΩ** before connecting the PWM leads to the Pi header.

!!! success "Expected result"

    Pi GND beeps to MDD3A GND. MDD3A GND to VB− is recorded, whether it beeps or not. If it does not beep, stop and treat the board as untraced before you connect a pack. PWM wires are still off the header. The Pi GND pin number is in the build log.

??? failure "If this fails…"

    - **Symptom.** Pi GND is open to MDD3A GND.
    - **Cause.** The ground wire is on a motor terminal or on `5VO`.
    - **Fix.** Move it to the logic GND pin and prove the beep. Do not add PWM wires to "complete the circuit".
    - **Symptom.** GND to VB− is open.
    - **Cause.** This board does not tie them, or the pin you probed is not VB−.
    - **Fix.** Stop. Photograph the silkscreen into the build log. Do not assume the datasheet drawing matches the received board.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 2.6 passed</label></p>

### 2.7 MDD3A 5VO stays open { #step-2-fivevo .nomad-step data-stage="2" data-step="fivevo" }

`5VO` is a 5 V output rated 200 mA. Meter it against the Pi.

| Pair | Required reading |
| --- | --- |
| `5VO` to Pi 5 V | Open |
| `5VO` to USB-C VBUS | Open |
| `5VO` to the LD19 5 V wire | Open |

The Pi is fed from the Anker 737 USB-C lead only.

!!! success "Expected result"

    `5VO` has no wire on it. All three pairs are open. The build log says `5VO` open.

??? failure "If this fails…"

    - **Symptom.** `5VO` beeps to the Pi 5 V rail.
    - **Cause.** Someone used `5VO` as the logic supply or the lidar supply.
    - **Fix.** Remove that wire. A Pi 5 will not run from 200 mA, and the pin is not a logic reference. Leave it open.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 2.7 passed</label></p>

### 2.8 Choose the motor-voltage path { #step-2-mitigation .nomad-step data-stage="2" data-step="mitigation" }

The motors will not see a legal terminal voltage by wish. Pick one path and write it in the build log. Do not arm the pack in this step.

**Path A — bench policy already in the repo.** Raw 3S into MDD3A VB. `nomad_motor_driver` keeps `max_duty_cycle` at 0.50, the ramp at 0.50 duty per second, and the watchdog at 0.5 s. Average voltage is about 5.6 V on a nominal pack and about 6.3 V on a full pack. The pulses are still pack voltage. Test buttons stay unused. This is the [software policy](../software/index.md#phase-1-motor-policy). It is not a series regulator.

**Path B — terminals inside 2–7.5 V.** A 6 V buck or a 2S pack feeds the motors. Before any PWM exists, measure the voltage that will appear on the motor terminals with both inputs low. The reading is inside 2–7.5 V. Write the number. A raw 3S reading fails Path B.

```bash
# Path A, on the laptop checkout, before you raise the cap:
grep -n max_duty_cycle ros2_ws/src/nomad_bringup/config/motor_driver.yaml
```

!!! success "Expected result"

    The build log names Path A or Path B. Path A still has `max_duty_cycle: 0.50` in `motor_driver.yaml`. Path B has a measured terminal voltage inside 2–7.5 V written next to the path name. The pack is not driving a motor yet.

??? failure "If this fails…"

    - **Symptom.** The log says "3S is fine because of PWM" and the yaml cap is 1.0.
    - **Cause.** The cap was raised to get more speed.
    - **Fix.** Put 0.50 back. The code rejects a cap above 0.50 unless `allow_full_duty_for_6v_rail` is true. Path A without 0.50 is a failed gate.
    - **Symptom.** Path B was chosen and the meter shows about 12 V on the motor terminal.
    - **Cause.** The buck is bypassed or the pack is still 3S.
    - **Fix.** Open the fuse. Do not continue on Path B until the terminal voltage is inside 2–7.5 V with the inputs low.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 2.8 passed</label></p>

### 2.9 Power-up and power-down order { #step-2-order .nomad-step data-stage="2" data-step="order" }

Write the Phase 1 order into the build log. Do not run a motor. The order is also on [Power and wiring](../hardware/power-wiring.md#power-up-and-power-down).

Power-up: Pi from the Anker 737, then lidar USB after the sensor PWM pin is at GND, then pack fuse last and only when a live motor command is about to run.

Power-down: stop `/cmd_vel`, pull the fuse, stop the launch, `sudo shutdown -h now`, unplug the bank, cap the pack.

!!! success "Expected result"

    The build log contains that order. The pack fuse is open or the pack is still capped. The Pi may be on the bank. No track has moved.

??? failure "If this fails…"

    - **Symptom.** The pack was connected so the MDD3A LEDs could be "checked".
    - **Cause.** Power-up order was skipped.
    - **Fix.** Pull the fuse. Treat any twitch as a failed gate. Repeat from 2.1.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 2.9 passed</label></p>

### 2.10 Stage gate { #step-2-gate .nomad-step .nomad-step--gate data-stage="2" data-step="gate" }

Tick this only when 2.1 through 2.9 passed. Stage 3 powers the Pi from the bank and installs ROS. It does not spin a motor. Keep the pack disconnected and capped throughout Stages 3 and 4; motor power is applied only in Stage 5 (starting on a current-limited 6.0 V bench supply).

!!! success "Expected result"

    Pack inspected, shorts open, fuse rating written down, LiPo alarm threshold written down, common ground proved, `5VO` open, Path A or Path B named, power order written down. No track has moved under power.

??? failure "If this fails…"

    - **Symptom.** A track twitched while you were metering.
    - **Cause.** The pack was connected and an input was not low, or a test button was pressed.
    - **Fix.** Open the fuse. This gate is failed. Repeat from 2.1 with the pack out. Do not call a twitch a function check. Function is Stage 5, on blocks, through `nomad_motor_driver`.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Stage 2 gate passed</label></p>

## Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Continuity beep that holds | Shorted rail or swapped ground | Unplug everything. Split the loom. Do not connect the pack. |
| Pack voltage near 0 V or one cell low | Failed pack | Do not use it. |
| Fuse holder not in reach | Disconnect cannot be pulled under a fault | Move the holder before Stage 5. |
| `5VO` wired to the Pi | 200 mA rail used as a supply | Remove the wire. Leave `5VO` open. |

<div class="nomad-stage-nav">
  <a href="../stage-1/">Stage 1 — Mechanical</a>
  <a href="../stage-3/">Stage 3 — Pi and ROS</a>
</div>
