# Stage 5 — MDD3A motor bench test

Tracks off the ground. Both tracks free. The fuse from Stage 2 is in reach. Stage 2 named Path A (3S plus the 50% cap) or Path B (6 V buck or 2S, terminal voltage already measured inside 2–7.5 V).

Reference: [pinout](../hardware/pinout-interfaces.md#mdd3a), [motor policy](../software/index.md#phase-1-motor-policy).

The driver mixes `linear.x` and `angular.z` into left and right commands, multiplies by `max_duty_cycle` (0.50), and slews at 0.50 duty per second. A positive command puts duty on `MxA` and 0 on `MxB`. A negative command does the opposite. Both pins low is the datasheet brake. M1 is left and M2 is right until this stage says otherwise. GPIO numbers in the yaml are `-1` until you write them. `dry_run` does not open GPIO.

Do not press the MDD3A test buttons. They are full duty.

### 5.1 Tracks up { #step-5-raised .nomad-step data-stage="5" data-step="raised" }

Put the chassis on blocks. Both tracks spin without touching the bench. The fuse holder is in your hand's reach. The Anker 737 feeds the Pi. The motor path is the one Stage 2 recorded.

!!! success "Expected result"

    You can spin either track by hand and it hits nothing. A pull on the fuse opens the motor pack. The Pi stays up when you do that, because the Pi is on the bank.

??? failure "If this fails…"

    - **Symptom.** One track kisses the bench and walks the blocks.
    - **Cause.** The chassis is not high enough, or a block is under the track.
    - **Fix.** Raise it again. Stage 5 on the ground is Stage 6's problem, and only after this gate.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 5.1 passed</label></p>

### 5.2 Dry run { #step-5-dry-run .nomad-step data-stage="5" data-step="dry-run" }

Leave the yaml pins at `-1`. Start the driver in `dry_run`. Publish faster than the 0.5 s watchdog or the outputs will already be zero when you look.

```bash
source /opt/ros/lyrical/setup.bash
source ~/nomad/ros2_ws/install/setup.bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=false use_slam:=false
```

```bash
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}" --rate 10
```

`linear.x` of 0.2 is inside the mixer, so each side's duty target is `0.2 × 0.50 = 0.10`. The log approaches that at 0.50 duty per second. It does not step to 0.10 in one tick.

!!! success "Expected result"

    The log shows left and right pin duties at or below 0.10, with the A pin carrying the duty and the B pin at 0. No GPIO errors. The tracks do not move. Pins are still `-1`.

??? failure "If this fails…"

    - **Symptom.** The node exits with "GPIO pins are unset".
    - **Cause.** `dry_run` is false, so `LgpioBackend` rejected `-1`.
    - **Fix.** Relaunch with `dry_run:=true`. Do not put a guess in the yaml to get past the error.
    - **Symptom.** Duties jump to 0.50 on the first message.
    - **Cause.** The cap or the ramp parameter is not the file in `nomad_bringup`.
    - **Fix.** `ros2 param get /nomad_motor_driver max_duty_cycle` prints `0.5`. The delta parameter prints `0.5`. If either is wrong, fix the yaml and relaunch.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 5.2 passed</label></p>

### 5.3 GPIO map and continuity { #step-5-pins .nomad-step data-stage="5" data-step="pins" }

Stop the dry-run launch. Pack fuse open while you ohm the header.

Pick four free BCM numbers you can actually probe on the Armor Fan Case header. The [MDD3A pin table](../hardware/pinout-interfaces.md#mdd3a) is still TBD on purpose. Continuity-check each wire from the header pin to the MDD3A input, then write the numbers into `ros2_ws/src/nomad_bringup/config/motor_driver.yaml`.

| Yaml key | MDD3A pin | BCM |
| --- | --- | --- |
| `gpio_m1a` | M1A, left A until this test says otherwise | measured |
| `gpio_m1b` | M1B | measured |
| `gpio_m2a` | M2A | measured |
| `gpio_m2b` | M2B | measured |

Confirm the gpiochip. The yaml default `gpio_chip: 4` is the Pi 5 RP1 header on current kernels. The setup script's udev rule puts `gpiochip*` in group `gpio`.

```bash
ls -l /dev/gpiochip*
```

Rebuild is unnecessary for a yaml change if the launch reads the source tree through `--symlink-install` and the config install is a copy. The bring-up yaml is installed as a file copy. After editing it, rebuild or edit the installed copy you are actually launching. The source file in the repo is the one that must match the build log.

```bash
cd ~/nomad/ros2_ws
source /opt/ros/lyrical/setup.bash
colcon build --symlink-install --packages-select nomad_bringup
```

!!! success "Expected result"

    The build log lists four BCM numbers, each proved from header to MDD3A screw or pad. None is `-1`. `gpio_chip` matches the `gpiochip` that `ls` shows for the header. `groups` includes `gpio`.

??? failure "If this fails…"

    - **Symptom.** Two yaml keys share one BCM number.
    - **Cause.** A wire was counted twice.
    - **Fix.** The backend rejects duplicate pins. Fix the map. Do not launch live GPIO until the four numbers are distinct.
    - **Symptom.** `gpiochip4` does not exist and `gpiochip0` is the header.
    - **Cause.** This kernel aliases the RP1 lines differently.
    - **Fix.** Set `gpio_chip` to the chip you listed. Write that number in the log. Do not keep 4 because the file shipped with 4.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 5.3 passed</label></p>

### 5.4 Live forward { #step-5-forward .nomad-step data-stage="5" data-step="forward" }

Tracks still on blocks. Fuse in. Launch live GPIO. Publish the same slow forward command.

```bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=false use_lidar:=false use_slam:=false
```

```bash
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}" --rate 10
```

Watch one track, then the other. Stop the publisher with Ctrl-C before you walk away. The watchdog will zero the outputs. The ramp means the tracks do not hit the duty target on the first 20 ms tick.

!!! success "Expected result"

    Both tracks move in the direction you are calling forward, at a creep, not a snap to full cap. No connector is too hot to touch after a short run. If a side is backwards, leave the wires and set `invert_left` or `invert_right`. Do not swap leads and also set the invert.

??? failure "If this fails…"

    - **Symptom.** The node throws and no track moves.
    - **Cause.** A pin is still `-1`, `lgpio` cannot open the chip, or the user is not in `gpio`.
    - **Fix.** Read the exception. `ls -l /dev/gpiochip*` must be group `gpio` and writable by you. Log in again if `groups` is stale.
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

### 5.6 Watchdog { #step-5-watchdog .nomad-step data-stage="5" data-step="watchdog" }

Start the slow forward publisher again at 10 Hz. When the tracks are creeping, Ctrl-C the publisher. Do not send a zero Twist. The timeout must do that.

The controller forces both channels to `(0, 0)` when the last command is 0.5 s old. It does not ramp down on timeout. The next command ramps up from zero.

```bash
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}" --rate 10
```

Time the stop from the moment Ctrl-C returns. A phone timer is enough.

!!! success "Expected result"

    Both tracks stop within 0.5 s of the publisher exiting. They do not coast down over a second. A new publish after that creeps back up instead of snapping to the old duty.

??? failure "If this fails…"

    - **Symptom.** The tracks keep turning after Ctrl-C.
    - **Cause.** Another publisher is still on `/cmd_vel`, the timeout parameter is not 0.5, or the node is not the one from this repo.
    - **Fix.** `ros2 topic info /cmd_vel` shows one publisher, and it is gone after Ctrl-C. `ros2 param get /nomad_motor_driver cmd_vel_timeout_sec` prints `0.5`. Pull the fuse if the tracks are still moving while you read that.
    - **Symptom.** The tracks take about a second to stop.
    - **Cause.** You sent a zero Twist and the ramp slewed down, or you are watching the ramp from a late Ctrl-C that did not kill the process.
    - **Fix.** Repeat with Ctrl-C and no zero message. The pass is an immediate zero, which is what the unit test locks in.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 5.6 passed</label></p>

### 5.7 Stage gate { #step-5-gate .nomad-step .nomad-step--gate data-stage="5" data-step="gate" }

Stop the launch. Pull the fuse if you are leaving the bench. Tracks can come off the blocks only in Stage 6, and only after this gate.

!!! success "Expected result"

    The build log has the four BCM numbers, the direction map, the invert flags, and a watchdog stop inside 0.5 s. `max_duty_cycle` is still 0.50 on Path A. No test button was used.

??? failure "If this fails…"

    - **Symptom.** The gate is ticked from the dry-run log alone.
    - **Cause.** Live GPIO never ran.
    - **Fix.** 5.2 is necessary and not sufficient. 5.4 through 5.6 are the live gate. Leave this unticked until those three are in the log.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Stage 5 gate passed</label></p>
