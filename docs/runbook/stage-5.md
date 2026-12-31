# Stage 5 — MDD3A motor bench test

Tracks off the ground. Both tracks free. The fuse from Stage 2 is in reach. Stage 2 named Path A (3S plus the 50% cap) or Path B (6 V buck or 2S, terminal voltage already measured inside 2–7.5 V).

Reference: [pinout](../hardware/pinout-interfaces.md#mdd3a), [motor policy](../software/index.md#phase-1-motor-policy).

<div class="nomad-contract">
  <section>
    <h2>Enter when</h2>
    <p>Stage 4 gate is ticked. Stage 2 Path A or Path B is named. Overlay is not required for the dry run. Live PWM needs the overlay, udev, gpio group, and continuity-checked channels.</p>
  </section>
  <section>
    <h2>Leave when</h2>
    <p>Tracks stayed off the ground. Direction map and invert flags are written down. Killing <code>/cmd_vel</code> zeros the outputs within 0.5 s.</p>
  </section>
</div>

The driver mixes `linear.x` and `angular.z` into left and right commands, multiplies by `max_duty_cycle` (0.50, hard-capped in both controller and hardware backend unless `allow_full_duty_for_6v_rail` is true), and slews at 0.50 duty per second on a monotonic clock. A positive command puts 20 kHz hardware PWM on `MxA` and 0 on `MxB`, always zeroing the inactive channel before driving the active one on reversals. A negative command does the opposite. Both pins low is the datasheet brake. M1 is left and M2 is right until this stage says otherwise. RP1 PWM channel numbers in the yaml (`pwm_m1a`..`pwm_m2b`) are `-1` until you write them. `dry_run` does not open `/sys/class/pwm`.

Do not press the MDD3A test buttons. They are full duty.

!!! warning "Hardware PWM persists on abrupt crashes (`SIGKILL` / OOM)"

    RP1 hardware PWM continues driving its last waveform in silicon if the driver process is killed abruptly (`SIGKILL`, OOM kill, or kernel hang) instead of stopping cleanly via `SIGINT`/`SIGTERM`. Fit external **10 kΩ pull-down resistors** on M1A, M1B, M2A, and M2B to GND and keep the robot **bench-tethered** (chassis raised, pack fuse in reach) until a hardware watchdog and/or regulated 6 V motor rail is installed.

### 5.1 Tracks up and physical kill path { #step-5-raised .nomad-step data-stage="5" data-step="raised" }

Put the chassis on blocks or chocks so both tracks spin freely without touching the bench and the chassis cannot walk. Leave the motor leads **disconnected** from the MDD3A output terminals until the unloaded bench-supply check in 5.4 passes. Tape or shroud the four MDD3A manual test buttons so they cannot be brushed during live checks.

Prepare a **single-action physical kill path** within one-hand reach before energizing `VB`:

- **First power-on (bench supply):** use a current-limited bench power supply (6.0 V, 0.5 A → 1.0 A limit) with its **Output OFF** button under one finger.
- **Later battery runs (3S LiPo):** fit a dedicated single-action physical kill switch / normally-closed E-STOP (rated ≥ 10 A DC) or a one-hand quick-pull XT60 disconnect in series with the 5–7.5 A inline fuse. An inline automotive blade fuse holder alone often requires two hands and is not rated for load-breaking DC stall current.

Power-up order (Stage 2.9): Pi already up on the Anker 737, `nomad_motor_driver` launched live at zero duty first, and motor power enabled **last** only when ready to test.

!!! success "Expected result"

    You can spin either track by hand and it hits nothing. Motor leads are disconnected for the unloaded check, test buttons are covered, and a single-action physical kill path (bench PSU Output OFF button, or dedicated DC kill switch + fuse on battery) is proved within one-hand reach. Cutting motor power leaves the Pi running on the bank.

??? failure "If this fails…"

    - **Symptom.** One track kisses the bench and walks the blocks.
    - **Cause.** The chassis is not high enough, or a block is under the track.
    - **Fix.** Raise it again. Stage 5 on the ground is Stage 6's problem, and only after this gate.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 5.1 passed</label></p>

### 5.2 Dry run { #step-5-dry-run .nomad-step data-stage="5" data-step="dry-run" }

Leave the yaml PWM channels at `-1`. Start the driver in `dry_run`. Publish faster than the 0.5 s watchdog or the outputs will already be zero when you look.

```bash
source /opt/ros/lyrical/setup.bash
source ~/nomad/ros2_ws/install/setup.bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=false use_slam:=false
```

```bash
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}" --rate 10
```

`linear.x` of 0.2 is inside the mixer, so each side's duty target is `0.2 × 0.50 = 0.10`. `/nomad_motor_driver/duty` approaches that at 0.50 duty per second. It does not step to 0.10 in one tick.

!!! success "Expected result"

    `/nomad_motor_driver/duty` shows left and right pin duties at or below 0.10, with the A channel carrying the duty and the B channel at 0. No PWM errors. The tracks do not move. Channel indices are still `-1`.

??? failure "If this fails…"

    - **Symptom.** The node exits with "pwm_m1a is unset (-1)".
    - **Cause.** `dry_run` is false, so `PwmChannels` rejected `-1`.
    - **Fix.** Relaunch with `dry_run:=true`. Do not put a guess in the yaml to get past the error.
    - **Symptom.** Duties jump to 0.50 on the first message.
    - **Cause.** The cap or the ramp parameter is not the file in `nomad_bringup`.
    - **Fix.** `ros2 param get /nomad_motor_driver max_duty_cycle` prints `0.5`. The delta parameter prints `0.5`. If either is wrong, fix the yaml and relaunch.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 5.2 passed</label></p>

### 5.3 RP1 hardware PWM overlay, udev, and continuity { #step-5-pins .nomad-step data-stage="5" data-step="pins" }

Stop **both** the dry-run launch and the Step 5.2 `/cmd_vel` publisher (`Ctrl-C`). Confirm `ros2 topic info /cmd_vel` prints `Publisher count: 0`. Motor power stays off (fuse open) while you configure the overlay and ohm the header.

`scripts/setup-pi5.sh` already installed `udev/99-nomad-pwm.rules`, compiled `hardware/overlays/pwm-4chan-pi5.dts`, and enabled `dtoverlay=pwm-4chan-pi5` under `[pi5]`. On Ubuntu 26.04 the Pi uses the `piboot-try` A/B layout: `os_prefix=current/` and the firmware loads overlays from `/boot/firmware/current/overlays/`. The same `.dtbo` is copied to `/boot/firmware/new/overlays/` when that slot exists, and to `/etc/flash-kernel/dtbs/overlays/` so a later kernel update or A/B promotion keeps the overlay. Pack fuse open. Confirm the layout and that the overlay is present, then reboot if this boot has not loaded it:

```bash
cd ~/nomad
grep os_prefix /boot/firmware/config.txt
ls -l /boot/firmware/current/overlays/pwm-4chan-pi5.dtbo
ls -l /etc/flash-kernel/dtbs/overlays/pwm-4chan-pi5.dtbo
grep -n 'pwm-4chan-pi5' /boot/firmware/config.txt
sudo install -m 0644 udev/99-nomad-pwm.rules /etc/udev/rules.d/99-nomad-pwm.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=pwm
```

If `os_prefix` is unset and `/boot/firmware/current/overlays/README` is absent, this image is the legacy layout and the `.dtbo` belongs in `/boot/firmware/overlays/` instead.

If the `.dtbo` or the `config.txt` line is missing, rebuild from the packaged source:

```bash
sudo apt-get install -y device-tree-compiler
dtc -@ -I dts -O dtb -o /tmp/pwm-4chan-pi5.dtbo hardware/overlays/pwm-4chan-pi5.dts
sudo install -d -m 0755 /boot/firmware/current/overlays /etc/flash-kernel/dtbs/overlays
sudo install -m 0644 /tmp/pwm-4chan-pi5.dtbo /boot/firmware/current/overlays/pwm-4chan-pi5.dtbo
sudo install -m 0644 /tmp/pwm-4chan-pi5.dtbo /etc/flash-kernel/dtbs/overlays/pwm-4chan-pi5.dtbo
if [[ -d /boot/firmware/new/overlays ]]; then
  sudo install -m 0644 /tmp/pwm-4chan-pi5.dtbo /boot/firmware/new/overlays/pwm-4chan-pi5.dtbo
fi
```

If the grep prints nothing, add the overlay. If `[pi5]` already exists, put the line under that section. Do not append a second `[pi5]`.

```bash
# Only when [pi5] is absent:
printf '\n[pi5]\ndtoverlay=pwm-4chan-pi5\n' | sudo tee -a /boot/firmware/config.txt
```

Confirm `grep -n 'pwm-4chan-pi5' /boot/firmware/config.txt` prints the overlay line, then:

```bash
sudo reboot
```

After the reboot, SSH back in. `groups` must include `gpio`.

Verify the four RP1 `pwm0` header pins and the sysfs chip (`1f00098000.pwm` with `npwm` = `4`, group `gpio`):

```bash
pinctrl get 12,13,18,19
ls -l /sys/class/pwm/pwmchip*/device
cat /sys/class/pwm/pwmchip*/npwm
```

Before live PWM, export one channel as the normal login user and confirm group `gpio` can write it. `udev/99-nomad-pwm.rules` grants that access after export, and `pwm_backend.py` polls for writable `period` / `duty_cycle` / `enable` for up to 1.0 s:

```bash
# Login user, not root. groups must already include gpio.
chip=""
for candidate in /sys/class/pwm/pwmchip*; do
  if readlink -f "$candidate/device" | grep -q '1f00098000.pwm'; then
    chip="$candidate"
    break
  fi
done
test -n "$chip"
echo 0 > "$chip/export"
sleep 1
test -w "$chip/pwm0/duty_cycle"
ls -l "$chip/pwm0/duty_cycle"
echo 0 > "$chip/pwm0/enable"
echo 0 > "$chip/unexport"
```

Verify each PWM line with the multimeter (Pi and motor power off):

1. **Pull-down ohm check (Pi disconnected from M1A–M2B):** measure resistance from each of `M1A`, `M1B`, `M2A`, and `M2B` on the MDD3A to MDD3A `GND`. Every input must read **≤ 10 kΩ** (confirming the external 10 kΩ pull-down resistors on the MDD3A side are fitted and grounded; an open or > 50 kΩ reading fails this check).
2. **Series protection resistor and channel map:** wire each Pi 5 header pin to its MDD3A input through a **1 kΩ inline series protection resistor** (the 10 kΩ pull-down sits on the MDD3A side, giving ~3.0 V logic high while protecting the 3.3 V RP1 GPIO if an MDD3A test button accidentally back-feeds 5 V). Measure end-to-end from each Pi 5 header pin to its MDD3A input (~1 kΩ per wire, open to the other three channels), then write the four RP1 `pwm0` channel indices (`0`–`3`) into `ros2_ws/src/nomad_bringup/config/motor_driver.yaml`. Leave `pwm_chip: -1` to auto-detect the RP1 header PWM controller (or set the verified chip index; the driver validates `raspberrypi,rp1-pwm`, `npwm == 4`, and rejects the cooling-fan `pwm@9c000` controller).

| Yaml key | MDD3A pin | RP1 `pwm0` channel | Pi 5 BCM GPIO (header pin) |
| --- | --- | --- | --- |
| `pwm_m1a` | M1A, left A until this test says otherwise | `0` | GPIO 12 (pin 32, `a0`) |
| `pwm_m1b` | M1B | `1` | GPIO 13 (pin 33, `a0`) |
| `pwm_m2a` | M2A | `2` | GPIO 18 (pin 12, `a3`) |
| `pwm_m2b` | M2B | `3` | GPIO 19 (pin 35, `a3`) |

In `ament_python`, `colcon build --symlink-install` copies `data_files` (`config/*.yaml`) into `build/` and symlinks `install/` → `build/`, not directly to `src/`. After editing `ros2_ws/src/nomad_bringup/config/motor_driver.yaml`, rebuild `nomad_bringup` so the change takes effect:

```bash
cd ~/nomad/ros2_ws
source /opt/ros/lyrical/setup.bash
colcon build --symlink-install --packages-select nomad_bringup
```

!!! success "Expected result"

    `pinctrl get 12,13,18,19` shows `a0` on GPIOs 12–13 and `a3` on GPIOs 18–19. `/sys/class/pwm/pwmchip*` exposes `1f00098000.pwm` (`npwm` = `4`) writable by group `gpio`, and `groups` includes `gpio`. The build log lists all four continuity-checked channel mappings (`0`–`3`), none is `-1`, and `pwm_hz` is `20000`.

??? failure "If this fails…"

    - **Symptom.** Two yaml keys share one PWM channel index.
    - **Cause.** A wire was counted twice.
    - **Fix.** `PwmChannels` rejects duplicate indices. Fix the map before launching live PWM.
    - **Symptom.** No `1f00098000.pwm` chip appears under `/sys/class/pwm/`.
    - **Cause.** `dtoverlay=pwm-4chan-pi5` is missing from `[pi5]` in `/boot/firmware/config.txt` or the `.dtbo` was not installed into `/boot/firmware/current/overlays/` (or the legacy `/boot/firmware/overlays/` path).
    - **Fix.** Run `grep os_prefix /boot/firmware/config.txt`, verify `/boot/firmware/current/overlays/pwm-4chan-pi5.dtbo` and `/etc/flash-kernel/dtbs/overlays/pwm-4chan-pi5.dtbo`, then reboot and recheck `pinctrl get 12,13,18,19`.
    - **Symptom.** `SysfsPwmBackend` rejects the configured `pwm_chip` as the cooling-fan controller (`pwm@9c000`) or non-RP1 chip.
    - **Cause.** `pwm_chip` points at `rp1_pwm1` (cooling fan) or another PWM controller.
    - **Fix.** Set `pwm_chip: -1` for auto-detection or set it to the chip whose `device` symlink points to `1f00098000.pwm`.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 5.3 passed</label></p>

### 5.4 Live bench supply (unloaded, then forward on blocks) { #step-5-forward .nomad-step data-stage="5" data-step="forward" }

Tracks still on blocks. Keep motor power **off** (bench PSU output off / 3S pack capped and off the bench) while launching live mode. First confirm zero `/cmd_vel` publishers exist (stopping any leftover Step 5.2 publisher, teleop, or LAN publisher), then launch live 20 kHz RP1 hardware PWM inside `tmux` (so an SSH disconnect cannot drop the session). Live mode (`dry_run:=false`) starts with E-STOP **latched**, so the node ignores `/cmd_vel` until explicitly released.

```bash
ros2 topic info /cmd_vel   # must print: Publisher count: 0
ros2 launch nomad_bringup bringup.launch.py dry_run:=false use_lidar:=false use_slam:=false
```

Confirm `/nomad_motor_driver/duty` is `[0.0, 0.0, 0.0, 0.0]` and MDD3A inputs `M1A–M2B` read 0.0 V.

**Part A — Unloaded bench-supply check (motors DISCONNECTED, 6.0 V, 0.5 A limit):**

1. Set a current-limited bench power supply to **6.0 V, 0.5 A current limit** with output **OFF**. Verify polarity at the PSU leads, then connect to MDD3A `VB+` / `VB−` with `M1` and `M2` motor terminals still empty.
2. Keep one finger on the PSU **Output OFF** button and enable output. Confirm quiescent current is low (~10–30 mA, not hitting current limit), all four MDD3A direction LEDs are OFF, and the motor output terminals read 0.0 V.
3. Release the startup E-STOP latch and publish slow forward (`linear.x: 0.2`, 10 Hz):

```bash
ros2 service call /nomad_motor_driver/estop std_srvs/srv/SetBool "{data: false}"
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}" --rate 10
```

4. Confirm only the `M1A` and `M2A` LEDs light and average output voltage is ~0.6 V (10% of 6.0 V). While publishing, engage E-STOP (`{data: true}`) and confirm the LEDs extinguish immediately and ignore continued `/cmd_vel`. Stop the publisher (`Ctrl-C`), turn bench PSU **Output OFF**, and confirm `VB = 0 V`.

**Part B — Loaded bench-supply check (motors CONNECTED on blocks, 6.0 V, 1.0 A limit):**

1. With `VB = 0 V`, land the left motor leads on MDD3A `M1` and the right motor leads on `M2` (tracks still raised clear of the bench).
2. Raise the bench PSU current limit to **1.0 A** (keep voltage at **6.0 V**), confirm `ros2 topic info /cmd_vel` prints `Publisher count: 0`, and enable PSU output. Confirm both tracks stay completely still.
3. Release E-STOP (`{data: false}`) and publish the slow forward command above at 10 Hz. Watch one track, then the other, and record no-load running current on the bench supply display. Stop the publisher with `Ctrl-C` before you walk away.

Only after 5.4 through 5.6 pass cleanly on the 6.0 V current-limited bench supply may you transition to a tethered 3S LiPo pack (with the single-action physical kill switch, 5–7.5 A inline fuse, cell alarm, and `max_duty_cycle: 0.50` confirmed).

!!! success "Expected result"

    Unloaded Part A shows ~10–30 mA quiescent draw, `M1A` + `M2A` LEDs only on forward, and immediate LED extinguish on E-STOP. Loaded Part B moves both tracks smoothly at a creep in the forward direction with no current-limit trip or hot connector. If one side is backwards, turn PSU **Output OFF** (or open the kill switch / pull the fuse) first, then either swap that motor's two leads on the MDD3A terminal **or** set `invert_left` / `invert_right` in `ros2_ws/src/nomad_bringup/config/motor_driver.yaml`. Do not do both. After editing `motor_driver.yaml`, rebuild `nomad_bringup` (`colcon build --symlink-install --packages-select nomad_bringup`), relaunch, and verify the live parameter (`ros2 param get /nomad_motor_driver invert_left` / `invert_right`) before re-energizing motor power. If the left command moves the right track, swap the M1 and M2 motor connectors. Invert flags do not fix a left/right swap. Write which correction you used.

??? failure "If this fails…"

    - **Symptom.** The node throws and no track moves.
    - **Cause.** A channel is still `-1`, the RP1 PWM0 overlay is not loaded, `udev/99-nomad-pwm.rules` is not installed, or the user is not in `gpio`.
    - **Fix.** Read the exception. Confirm `ls -l /sys/class/pwm/pwmchip*` is group `gpio` and writable by you. Log in again if `groups` is stale.
    - **Symptom.** One track runs away at a high speed.
    - **Cause.** The test button is held, or `max_duty_cycle` is not 0.50, or the terminal voltage is a raw 3S and something is bypassing PWM.
    - **Fix.** Pull the fuse. Do not debug a runaway with the pack connected. Confirm Path A yaml or Path B terminal voltage from Stage 2 before you insert the fuse again.
    - **Symptom.** Nothing moves and the log is the dry-run line.
    - **Cause.** The launch still has `dry_run:=true`.
    - **Fix.** Stop it and relaunch with `dry_run:=false`.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 5.4 passed</label></p>

### 5.5 Reverse and spin { #step-5-directions .nomad-step data-stage="5" data-step="directions" }

Same launch. One command at a time. Ctrl-C between them.

Reverse:

```bash
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: -0.2, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}" --rate 10
```

Spin, positive yaw, which is counterclockwise when the tracks are on the ground. On blocks you only check that the tracks oppose each other:

```bash
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.0, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.4}}" --rate 10
```

Write the direction map: which way is forward for M1, which way is forward for M2, and whether `invert_left` or `invert_right` is true.

!!! success "Expected result"

    Reverse is the opposite of 5.4 on both tracks. Positive `angular.z` drives the tracks in opposite directions. The build log has that map. Both inputs low, with no publisher running, is a stopped track (brake).

??? failure "If this fails…"

    - **Symptom.** Reverse matches forward.
    - **Cause.** The command did not reach the node, so you are still seeing the previous direction, or a single channel is wired to both pins of one input.
    - **Fix.** `ros2 topic echo /cmd_vel --once` while you publish. Then continuity-check M1A against M1B. They are different header pins.
    - **Symptom.** The undriven side crawls during a spin.
    - **Cause.** A pin map swaps A and B across motors, or both channels share a ground that is not the logic ground.
    - **Fix.** Pull the fuse. Recheck 5.3 before another live command.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 5.5 passed</label></p>

### 5.6 Watchdog, E-STOP, and physical kill path { #step-5-watchdog .nomad-step data-stage="5" data-step="watchdog" }

**Watchdog test:** Start the slow forward publisher again at 10 Hz. When the tracks are creeping, `Ctrl-C` the publisher. Do not send a zero Twist. The timeout must do that.

The controller forces both channels to `(0, 0)` when the last command is 0.5 s old. It does not ramp down on timeout. The next command ramps up from zero.

```bash
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}" --rate 10
```

Time the stop from the moment `Ctrl-C` returns. A phone timer is enough.

**Software E-STOP test:** Start the 10 Hz forward publisher again. While tracks are creeping, engage the latching E-STOP from another sourced shell:

```bash
ros2 service call /nomad_motor_driver/estop std_srvs/srv/SetBool "{data: true}"
```

Confirm both tracks stop immediately and stay stopped even while the 10 Hz `/cmd_vel` publisher keeps running. Stop the publisher (`Ctrl-C`), release the latch (`{data: false}`), and confirm tracks remain stopped until a fresh `/cmd_vel` is published.

**Physical kill test:** Start the 10 Hz forward publisher once more and actuate the single-action physical kill path (press the bench PSU **Output OFF** button, or open the physical DC kill switch). Confirm both tracks de-energize immediately while the Pi stays up on the Anker 737, then `Ctrl-C` the publisher.

!!! success "Expected result"

    Both tracks stop within 0.5 s of the publisher exiting (watchdog), stop immediately and ignore `/cmd_vel` on E-STOP engage (staying at zero after release until a fresh command), and de-energize immediately on the single-action physical kill path while the Pi stays online. A new publish after stop creeps back up instead of snapping to the old duty.

??? failure "If this fails…"

    - **Symptom.** The tracks keep turning after Ctrl-C.
    - **Cause.** Another publisher is still on `/cmd_vel`, the timeout parameter is not 0.5, or the node is not the one from this repo.
    - **Fix.** `ros2 topic info /cmd_vel` shows one publisher, and it is gone after Ctrl-C. `ros2 param get /nomad_motor_driver cmd_vel_timeout_sec` prints `0.5`. Pull the fuse if the tracks are still moving while you read that.
    - **Symptom.** The tracks take about a second to stop.
    - **Cause.** You sent a zero Twist and the ramp slewed down, or you are watching the ramp from a late Ctrl-C that did not kill the process.
    - **Fix.** Repeat with Ctrl-C and no zero message. The pass is an immediate zero, which is what the unit test locks in.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 5.6 passed</label></p>

### 5.7 Stage gate { #step-5-gate .nomad-step .nomad-step--gate data-stage="5" data-step="gate" }

Power down in safe order: stop `/cmd_vel` publishers, confirm `/nomad_motor_driver/duty` is zeros, **cut motor power first** (bench PSU **Output OFF**, or open physical kill switch and pull the fuse), and **only then** stop the launch (`Ctrl-C`). Do not stop `nomad_motor_driver` (unexporting PWM) while `VB` is still energized. Tracks can come off the blocks only in Stage 6, and only after this gate.

!!! success "Expected result"

    The build log has the four continuity-checked RP1 PWM channel mappings (GPIOs 12, 13, 18, 19), the unloaded and loaded 6.0 V bench-supply currents, the direction map, the invert flags, a software E-STOP latch/release pass, a physical kill pass, and a watchdog stop inside 0.5 s. `max_duty_cycle` is still 0.50 on Path A. No test button was used.

??? failure "If this fails…"

    - **Symptom.** The gate is ticked from the dry-run log alone.
    - **Cause.** Live PWM never ran.
    - **Fix.** 5.2 is necessary and not sufficient. 5.4 through 5.6 are the live gate. Leave this unticked until those three are in the log.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Stage 5 gate passed</label></p>

## Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Live node rejects `pwm_m1a` `-1` | Channels not written after continuity | Keep `dry_run:=true` until the four indices are set. |
| No `1f00098000.pwm` | Overlay missing or no reboot | Recheck `.dtbo`, `[pi5]`, reboot. |
| Permission denied on sysfs PWM | Not in `gpio`, or udev rule missing | New login. Reinstall `99-nomad-pwm.rules`. |
| One track backward | Motor leads or invert flag | Fuse out. Swap that motor's leads **or** set invert. Not both. |
| Left/right swapped | M1/M2 connectors swapped | Swap the motor connectors. Do not use invert flags. |
| Tracks keep turning after Ctrl-C | Extra `/cmd_vel` publisher or wrong timeout | `ros2 topic info /cmd_vel`. Pull the fuse if still moving. |
| Runaway speed | Test button or cap not 0.50 | Pull the fuse. Do not debug a runaway live. |

<div class="nomad-stage-nav">
  <a href="../stage-4/">Stage 4 — LD19</a>
  <a href="../stage-6/">Stage 6 — First map</a>
</div>
