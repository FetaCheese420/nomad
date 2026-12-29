# Runbook

Commission the vehicle in order. Each stage ends in a gate. Leave the gate unticked until every step above it has passed. Reference pages stay the datasheet and TBD record. This runbook is the procedure.

Ticks live in this browser. They are not a build record. Measurements go in the [build log](../build-log/index.md).

!!! danger "Stage 2 is a hard stop"

    Do not put the 3S pack on the MDD3A until Stage 2 is passed. The board's test buttons are full duty. They bypass the 50% software cap.

57 steps, 7 stages. The bars below read the same browser store as the stage pages.

<div class="nomad-runbook" id="nomad-runbook">
  <div class="nomad-progress">
    <p class="nomad-progress__label" data-runbook-overall-label aria-live="polite">0 / 57 steps complete — 0%</p>
    <div class="nomad-progress__track" aria-hidden="true"><div class="nomad-progress__fill" data-runbook-overall-fill style="width: 0%"></div></div>
  </div>
  <ol class="nomad-runbook-stages">
    <li data-stage="0" data-total="16">
      <a href="stage-0/">Stage 0 — Bench prep and Ubuntu 26.04 SD flash</a>
      <p class="nomad-progress__label" data-runbook-count>0 / 16 steps complete — 0%</p>
      <div class="nomad-progress__track" aria-hidden="true"><div class="nomad-progress__fill" data-runbook-fill style="width: 0%"></div></div>
    </li>
    <li data-stage="1" data-total="6">
      <a href="stage-1/">Stage 1 — Mechanical and mount assembly</a>
      <p class="nomad-progress__label" data-runbook-count>0 / 6 steps complete — 0%</p>
      <div class="nomad-progress__track" aria-hidden="true"><div class="nomad-progress__fill" data-runbook-fill style="width: 0%"></div></div>
    </li>
    <li data-stage="2" data-total="10">
      <a href="stage-2/">Stage 2 — Power and continuity gate</a>
      <p class="nomad-progress__label" data-runbook-count>0 / 10 steps complete — 0%</p>
      <div class="nomad-progress__track" aria-hidden="true"><div class="nomad-progress__fill" data-runbook-fill style="width: 0%"></div></div>
    </li>
    <li data-stage="3" data-total="6">
      <a href="stage-3/">Stage 3 — Pi 5 and ROS 2 Lyrical</a>
      <p class="nomad-progress__label" data-runbook-count>0 / 6 steps complete — 0%</p>
      <div class="nomad-progress__track" aria-hidden="true"><div class="nomad-progress__fill" data-runbook-fill style="width: 0%"></div></div>
    </li>
    <li data-stage="4" data-total="6">
      <a href="stage-4/">Stage 4 — LD19 lidar check</a>
      <p class="nomad-progress__label" data-runbook-count>0 / 6 steps complete — 0%</p>
      <div class="nomad-progress__track" aria-hidden="true"><div class="nomad-progress__fill" data-runbook-fill style="width: 0%"></div></div>
    </li>
    <li data-stage="5" data-total="7">
      <a href="stage-5/">Stage 5 — MDD3A motor bench test</a>
      <p class="nomad-progress__label" data-runbook-count>0 / 7 steps complete — 0%</p>
      <div class="nomad-progress__track" aria-hidden="true"><div class="nomad-progress__fill" data-runbook-fill style="width: 0%"></div></div>
    </li>
    <li data-stage="6" data-total="6">
      <a href="stage-6/">Stage 6 — First SLAM map</a>
      <p class="nomad-progress__label" data-runbook-count>0 / 6 steps complete — 0%</p>
      <div class="nomad-progress__track" aria-hidden="true"><div class="nomad-progress__fill" data-runbook-fill style="width: 0%"></div></div>
    </li>
  </ol>
  <div class="nomad-runbook-controls">
    <button type="button" class="nomad-button" id="nomad-runbook-export">Export progress (JSON)</button>
    <label class="nomad-button nomad-runbook-import">Import progress (JSON)
      <input type="file" id="nomad-runbook-import" accept="application/json,.json">
    </label>
    <button type="button" class="nomad-button" id="nomad-runbook-reset">Reset all</button>
  </div>
  <p class="nomad-runbook-status" data-runbook-status role="status"></p>
</div>

Export writes `nomad-runbook-progress.json`. Import replaces the store in this browser. The file looks like this:

```json
{
  "schema": "nomad-runbook-v1",
  "exportedAt": "2026-12-13T00:00:00.000Z",
  "steps": {
    "0/tools": true,
    "0/safety": false
  }
}
```

Move that file between the laptop and the phone if both browsers should show the same ticks. Reset all clears the store. Reset on a stage page clears only that stage.

## Gates

| Stage | You may leave the stage when |
| --- | --- |
| 0 | `ssh nomad@nomad.local` works on Site A, both `SSID_A` and `SSID_B` are rendered in `/run/netplan/wpa-wlan0.conf` (Site B link check runs on first visit to Site B), the codename is `resolute`, `vcgencmd get_throttled` is `throttled=0x0`, Wi-Fi power save is off, and `rpi-eeprom-update` prints `BOOTLOADER: up to date`. Motors are still disconnected. |
| 1 | The chassis is a single unit. Unmeasured mast and case numbers are written down, including the word TBD. |
| 2 | Pack inspected, shorts open, fuse and alarm fitted, `5VO` open, motor-voltage path chosen, power order written down. The pack is still not armed for driving. |
| 3 | `nomad_description` publishes `base_footprint` → `base_link` → `laser_frame`. |
| 4 | `/scan` is a steady `LaserScan` in `laser_frame`. Record the rate. Vendor figure is 10 Hz. |
| 5 | Tracks were off the ground. Directions are written down. Killing `/cmd_vel` zeros the outputs within 0.5 s. |
| 6 | `odom` → `base_footprint` is a real laser-odometry transform, and `map_saver_cli` wrote a map. |

## Reference pages

- [Architecture](../architecture/index.md) — BOM, power budget, mass, open items
- [Safety case](../architecture/safety-case.md) — Phase 1 invariants, FMEA, verification matrix
- [Dashboard security](../security.md) — pairing, Origin checks, ASVS L1 map
- [ADRs](../adr/index.md) — settled motor, PWM, lidar, and SLAM choices
- [Power and wiring](../hardware/power-wiring.md) — rails, 5VO, pre-power checklist
- [Pinout and interfaces](../hardware/pinout-interfaces.md) — LD19 USB-UART, MDD3A RP1 PWM pinout
- [Mounts and CAD](../hardware/mounts-cad.md) — case, mast, clear scan plane
- [Bring-up](../bringup/index.md) — the same checks as a reference, not the order of work
- [Software](../software/index.md) — packages, 50% cap, TF, laser odometry
- [Quick reference](../quick-reference.md) — pins, topics, launch args, bench commands
