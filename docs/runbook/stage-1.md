# Stage 1 — Mechanical and mount assembly

Stage 0 is gated. The Pi can reach `ssh nomad@nomad.local`. This stage builds the chassis and records the numbers the URDF is still guessing. Reference: [mounts and CAD](../hardware/mounts-cad.md), [architecture](../architecture/index.md#mass-budget).

<div class="nomad-contract">
  <section>
    <h2>Enter when</h2>
    <p>Stage 0 gate is ticked. The 3S pack stays capped. Motors are not connected to the MDD3A.</p>
  </section>
  <section>
    <h2>Leave when</h2>
    <p>The chassis is one unit, the Pi is in the fan case, the scan plane is clear or the mast is deferred, and every unmeasured offset is written as TBD.</p>
  </section>
</div>

The URDF in `nomad_description` uses the ROB0128 listing envelope, 225 × 220 × 108 mm, and a placeholder mast. Those are not measurements. Write what you measure. Where you have not measured, write TBD. Do not invent a number to make the gate look finished.

### 1.1 Devastator chassis { #step-1-chassis .nomad-step data-stage="1" data-step="chassis" }

Build the ROB0128 with the kit instructions. Metal-gear DC motors, tracks, and idlers. There are no wheel encoders in this kit. Do not add encoder wiring.

Leave the motor leads identifiable as left and right, and do not connect them to the MDD3A yet.

!!! success "Expected result"

    Both tracks turn freely by hand. Left and right motor leads are labeled. The chassis sits as one unit and does not walk when nudged, because it is not powered.

??? failure "If this fails…"

    - **Symptom.** A track skips or a sprocket rubs the frame.
    - **Cause.** A loose axle screw or a track seated off the idler.
    - **Fix.** Rebuild that corner from the kit sheet. Do not continue with a track that binds. Binding shows up later as a motor that stalls under the 50% cap.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 1.1 passed</label></p>

### 1.2 Armor Fan Case { #step-1-case .nomad-step data-stage="1" data-step="case" }

Fit the Pi 5 in the Armor Fan Case (RPI5-ARC-FA), not the official Active Cooler. The case changes the top envelope and how the 40-pin header is reached.

Power the Pi once from the Anker 737 and confirm the fan spins, then shut down.

```bash
ssh nomad@nomad.local
sudo shutdown -h now
```

!!! success "Expected result"

    The fan inlet is clear. The 40-pin header you will use is still reachable with the case closed. The fan spun on the boot you just shut down. Case envelope is written down, or the page in the build log says TBD if you have not measured it.

??? failure "If this fails…"

    - **Symptom.** The fan is silent and the case is hot after a short boot.
    - **Cause.** The fan plug is off the Pi header, or the inlet is blocked by the mast foot you already fitted.
    - **Fix.** Reseat the fan before any longer boot. Move the mast foot. A blocked inlet is a fail even if SSH works.
    - **Symptom.** The header is buried and you cannot probe a pin.
    - **Cause.** The case shell covers the pins you need for the MDD3A.
    - **Fix.** Stop and change the mechanical stack. Stage 5 needs four GPIO wires on known pins. Do not pick pins you cannot continuity-check.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 1.2 passed</label></p>

### 1.3 LD19 mast and deck { #step-1-mast .nomad-step data-stage="1" data-step="mast" }

The scan is one plane. Anything that stays in that plane is a permanent return. Put the optical center above the tracks, with a full 360° clear, or park the sensor on the bench for Stage 4 and write "mast deferred" in the build log.

Vendor pitch is 0–2°. A rigid mast with no shim bakes that tilt into `laser_frame`. Leave a shim or a slot. Shim thickness is TBD until you measure it.

The cable is fixed to the body. The optics spin inside. There is no slip ring.

Check the **0° forward arrow** molded on the LD19 housing ("This forward"). Align that arrow with the chassis forward (`+X`) direction so `laser_frame` yaw stays `0.0` rad. If cable clearance forces a rotated mount (for example 90° or 180°), record the measured mounting yaw (radians, positive counter-clockwise per REP-103) and pass it via the `laser_yaw` xacro/launch argument instead of guessing in Stage 4.

!!! success "Expected result"

    Either the sensor is mounted above the track line with the cable out of the scan plane and the LD19 housing 0° forward arrow aligned with chassis `+X` (or the non-zero `laser_yaw` recorded in radians), or the mount is explicitly deferred and Stage 4 will run the sensor on the bench. Optical-center height is a measured number or the word TBD. It is not the 0.10 m placeholder in the xacro unless you measured 0.10 m.

??? failure "If this fails…"

    - **Symptom.** A case screw, track, or sprocket sits in the scan plane.
    - **Cause.** The deck is too low, or a cable droops through the beam.
    - **Fix.** Raise the sensor or relocate the cable. Confirm by eye at the optical center, then again in Stage 4 when `/scan` shows a fixed close return at the same angle in every revolution.
    - **Symptom.** The LD19 0° housing arrow points backward or sideways instead of along chassis `+X`.
    - **Cause.** The mast bracket was oriented for the cable exit without recording the yaw offset.
    - **Fix.** Either rotate the sensor so the 0° forward arrow points along chassis `+X`, or measure the exact counter-clockwise yaw in radians and pass `laser_yaw:=<rad>` (and record it in Step 1.5). Stage 4 Step 4.5 verifies the 0° forward return against a physical target.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 1.3 passed</label></p>

### 1.4 Cable routing { #step-1-cables .nomad-step data-stage="1" data-step="cables" }

Route three looms so they cannot fall into the tracks:

- Anker 737 USB-C lead to the Pi, with strain relief. This lead is the Pi supply in Phase 1.
- LD19 USB-UART lead. It must not cross the scan plane.
- Later MDD3A motor leads and the four GPIO wires. Leave slack for the header, and do not connect them in this stage.

The pack leads stay capped.

!!! success "Expected result"

    No cable can reach a sprocket or the scan plane when the chassis is lifted and set down. USB-C is the only power lead fitted to the Pi.

??? failure "If this fails…"

    - **Symptom.** The lidar cable rubs a track or hangs in front of the optics.
    - **Cause.** The cable is tied at the mast head instead of down the mast and back along the deck.
    - **Fix.** Retie it below the optical center. A scan that always sees the cable is a failed mount, not a bad lidar.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 1.4 passed</label></p>

### 1.5 Record offsets { #step-1-offsets .nomad-step data-stage="1" data-step="offsets" }

Open `ros2_ws/src/nomad_description/urdf/nomad.urdf.xacro` and the [mounts page](../hardware/mounts-cad.md). Copy the placeholders and your measurements into the build log. Do not change the xacro until a number is a real measurement. Placeholders today:

| Frame | Placeholder | What to write |
| --- | --- | --- |
| `base_link` z | 0.054 m, half the published 108 mm height | Measured chassis height, or TBD |
| `laser_frame` xyz | 0, 0, 0.10 m | Measured optical center relative to `base_link`, or TBD |
| `laser_yaw` | `0.0` rad (LD19 0° housing arrow aligned with `+X`) | Measured counter-clockwise yaw offset (rad) if rotated, or `0.0` once aligned |
| Fan-case envelope | TBD | Measured with the Pi installed, or TBD |
| Pitch shim | TBD | Range you left for the 0–2° vendor pitch, or TBD |

!!! success "Expected result"

    The build log has a line for each row. Every unmeasured cell says TBD. No cell is blank, and none of the xacro placeholders were pasted in as if they had been measured.

??? failure "If this fails…"

    - **Symptom.** The log says the laser is at 0.10 m because that is what the file contains.
    - **Cause.** The placeholder was treated as a measurement.
    - **Fix.** Change the log to TBD. Stage 3's TF view will show the placeholder on purpose. The pass there is that the frames exist, not that the metres are true.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 1.5 passed</label></p>

### 1.6 Stage gate { #step-1-gate .nomad-step .nomad-step--gate data-stage="1" data-step="gate" }

Mechanical work can stop here. Stage 2 is electrical and it is a hard stop. Do not land the pack on the MDD3A while you are still fitting brackets.

!!! success "Expected result"

    The chassis is one unit, the Pi is in the fan case, the lidar cable is out of the scan plane or the mast is explicitly deferred, and the offset table is in the build log with TBD where you have not measured.

??? failure "If this fails…"

    - **Symptom.** You want the lidar numbers from Stage 4 before you call the mast done.
    - **Cause.** The mount is deferred, which 1.3 allows.
    - **Fix.** Tick this gate only if the build log says the mast is deferred. Leave 1.3 unticked if the sensor is neither mounted nor explicitly parked.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Stage 1 gate passed</label></p>

## Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Track binds by hand | Axle or track seating | Rebuild that corner. Do not power a binding track. |
| Fan silent after a short boot | Fan plug or blocked inlet | Reseat the fan. Move the mast foot. |
| Header pins unreachable | Case covers the PWM pins | Change the stack. Stage 5 needs continuity on pins 12, 32, 33, and 35. |
| Scan plane blocked | Cable, screw, or track in the beam | Raise the mast or reroute the cable. |
| 0° arrow not on `+X` | Mount rotated for the cable | Remount, or record `laser_yaw` in radians. |

<div class="nomad-stage-nav">
  <a href="../stage-0/">Stage 0 — Bench prep</a>
  <a href="../stage-2/">Stage 2 — Power gate</a>
</div>
