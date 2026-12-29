# Stage 4 — LD19 lidar check

Stage 3 is gated. The sensor is a youyeetoo FHL-LD19 on a USB-UART adapter, 230400 baud, 10 Hz vendor scan rate, 5 V. The header UART is not used. Reference: [pinout](../hardware/pinout-interfaces.md#ld19), [bring-up](../bringup/index.md#ld19-bench-verification).

<div class="nomad-contract">
  <section>
    <h2>Enter when</h2>
    <p>Stage 3 gate is ticked. Workspace sourced. New login after <code>dialout</code>. Pack fuse open. Sensor PWM pin at GND before 5 V.</p>
  </section>
  <section>
    <h2>Leave when</h2>
    <p><code>/scan</code> is a steady 450-bin <code>LaserScan</code> in <code>laser_frame</code>, the rate is written down, and one known forward range is written down.</p>
  </section>
</div>

The sensor PWM pin is the speed input. Tie it to GND before 5 V is applied. That is not the motor PWM. Power-up order: Pi already on the bank, then this USB adapter.

### 4.1 lsusb the adapter { #step-4-lsusb .nomad-step data-stage="4" data-step="lsusb" }

Plug the USB-UART adapter into the Pi. The LD19 PWM pin is at GND. Then:

```bash
lsusb
```

`udev/99-ld19-lidar.rules` matches CP2102 `10c4:ea60`. Other Silicon Labs devices share that ID. If `lsusb` shows a different id, edit the rule in the repo before you trust `/dev/ld19`. Write the id you actually saw into the build log.

!!! success "Expected result"

    The build log has the VID:PID from this adapter. It is either `10c4:ea60`, or the udev rule in the repo now matches the id you read and no longer claims `10c4:ea60`.

??? failure "If this fails…"

    - **Symptom.** `lsusb` does not change when you plug the adapter in.
    - **Cause.** The adapter is unpowered, or the cable is charge-only.
    - **Fix.** Use the cable that came with the kit. Confirm 5 V only after the sensor PWM pin is at GND. A 5 V UART must not land on a Pi pin. This path is USB, so the Pi header stays out of it.
    - **Symptom.** Two devices show `10c4:ea60`.
    - **Cause.** Another CP2102 is on the bus. Both would claim `/dev/ld19`.
    - **Fix.** Add `ATTRS{serial}` from `udevadm info -a` on the lidar tty, as the comment in the rules file says. Unplug the other device until that match exists.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 4.1 passed</label></p>

### 4.2 /dev/ld19 { #step-4-devnode .nomad-step data-stage="4" data-step="devnode" }

The setup script copies the rule and adds `dialout`. A login from before that script cannot open the device. Install the edited rule if 4.1 changed it, then replug.

```bash
cd ~/nomad
sudo install -m 0644 udev/99-ld19-lidar.rules /etc/udev/rules.d/99-ld19-lidar.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=tty
ls -l /dev/ld19
```

!!! success "Expected result"

    `/dev/ld19` is a symlink to a `ttyUSB*` node, group `dialout`, mode `0660`. Your SSH session's `groups` includes `dialout`.

??? failure "If this fails…"

    - **Symptom.** `/dev/ld19` is missing and `/dev/ttyUSB0` exists.
    - **Cause.** The rule's id does not match 4.1, or udev was not reloaded after the edit.
    - **Fix.** Compare `lsusb` with the rule. Reinstall the file. Unplug the adapter and plug it back. Do not chmod 777 the tty.
    - **Symptom.** `ls -l` shows the symlink and `groups` does not include `dialout`.
    - **Cause.** This SSH session started before `usermod`.
    - **Fix.** Log out and SSH in again. `newgrp dialout` is a check, not a substitute for the new login you will use tomorrow.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 4.2 passed</label></p>

### 4.3 Bytes at 230400 { #step-4-bytes .nomad-step data-stage="4" data-step="bytes" }

Before the ROS driver claims the port, look for the `0x54` header. That byte is how you know the UART is the lidar and the baud is right.

```bash
stty -F /dev/ld19 230400 cs8 -cstopb -parenb raw -echo
dd if=/dev/ld19 bs=64 count=4 status=none | od -An -tx1
```

!!! success "Expected result"

    The dump contains `54`. Voltage at the sensor 5 V pin, if you can reach it, is inside 4.5–5.5 V. TX is 3.3 V logic. Both electrical notes are in the build log if you measured them, or explicitly unmeasured if you did not.

??? failure "If this fails…"

    - **Symptom.** `dd` returns nothing, or the bytes have no `54`.
    - **Cause.** The port is the wrong tty, the baud is 115200, or the sensor PWM pin is floating and the head is not scanning.
    - **Fix.** Confirm PWM is at GND and power-cycle the sensor. Repeat `od`. Do not start the ROS node against a silent port and call the topic a pass.
    - **Symptom.** `device or resource busy`.
    - **Cause.** A leftover driver still has the port.
    - **Fix.** Stop that process. Nothing in Stage 3 should have opened `/dev/ld19`.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 4.3 passed</label></p>

### 4.4 Launch the driver { #step-4-launch .nomad-step data-stage="4" data-step="launch" }

`nomad_ld19_driver` is built as part of `ros2_ws/src/` (no external `ldlidar_stl_ros2` clone is required). It builds cleanly under ROS 2 Lyrical and publishes fixed-size (`450`-bin), non-overlapping `LaserScan` frames compatible with `slam_toolbox`. The bring-up file starts `ld19_node` (`nomad_ld19_driver`) with `ld19.yaml`: port `/dev/ld19`, baud 230400, topic `scan`, frame `laser_frame`, 450 bins, 0.02–12.0 m range.

```bash
cd ~/nomad/ros2_ws
source /opt/ros/lyrical/setup.bash
source install/setup.bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=true use_slam:=false laser_yaw:=0.0
```

Pass the Stage 1 `laser_yaw` if it is not `0.0`. `use_sim_time` stays false on the real sensor.

Leave that launch running for 4.5. `dry_run` stays true. `use_slam` stays false. There is still no odometry publisher.

!!! success "Expected result"

    The launch stays up. The `nomad_ld19_driver` node does not exit with a port error. `ros2 node list` shows `/nomad_ld19_driver` and `/robot_state_publisher`.

??? failure "If this fails…"

    - **Symptom.** Package `nomad_ld19_driver` is not found.
    - **Cause.** The workspace build did not finish, or `install/setup.bash` was not sourced.
    - **Fix.** `colcon list` must show `nomad_ld19_driver`. Source the workspace in the same shell as the launch.
    - **Symptom.** The node exits because it cannot open `/dev/ld19`.
    - **Cause.** The symlink is missing, or this shell is not in `dialout`.
    - **Fix.** Repeat 4.2 from a fresh login. Do not point `port_name` at `/dev/ttyUSB0` and leave the udev rule for later. The yaml and the rule are the same contract.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 4.4 passed</label></p>

### 4.5 Rate and frame { #step-4-scan .nomad-step data-stage="4" data-step="scan" }

In a second shell:

```bash
source /opt/ros/lyrical/setup.bash
source ~/nomad/ros2_ws/install/setup.bash
ros2 topic info /scan
ros2 topic hz /scan
ros2 topic echo /scan --once
```

Place a flat target (such as a box or wall) at a known measured distance directly in front of the LD19 housing **0° forward arrow** (chassis `+X`). With `scan_bins: 450` and `angle_min: -pi`, the straight-ahead (`0` rad) beam is `ranges[225]` (halfway through the array). Confirm that the distance at `0` rad matches your measured target distance — this verifies both range scaling and that the housing 0° forward arrow matches `laser_frame` `+X` (if the target instead appears at index `0` or another azimuth, set `laser_yaw` in radians on `nomad.urdf.xacro` / launch).

!!! success "Expected result"

    The type is `sensor_msgs/msg/LaserScan`. `frame_id` is `laser_frame`. `len(ranges)` is constant on every message (`450` bins, with `angle_max = angle_min + angle_increment * 449`, no 0°/360° overlap). `ros2 topic hz /scan` is a steady rate. The vendor figure is 10 Hz with the sensor PWM pin grounded. This unit is unmeasured. Write the rate you saw in the build log. A steady rate near that figure passes. A silent topic, or a rate under 1 Hz, fails. One known target distance directly along the LD19 0° forward arrow compared with the `0` rad beam is written down, confirming both range (0.02–12 m) and forward orientation (`laser_yaw`).

??? failure "If this fails…"

    - **Symptom.** `hz` prints no messages.
    - **Cause.** The driver is publishing a different topic name, or it is wedged on the serial port.
    - **Fix.** `ros2 topic list`. `ld19.yaml` sets `topic_name: scan`, which is `/scan` in the root namespace. If the driver used another name, fix the yaml and relaunch. Do not retarget the rest of the stack to a private topic.
    - **Symptom.** `frame_id` is `base_laser` or `laser_link`.
    - **Cause.** The upstream launch default was used instead of `nomad_bringup`.
    - **Fix.** Stop that launch. The URDF frame is `laser_frame`. Relaunch `nomad_bringup`. A scan in the wrong frame will pass `hz` and fail every later TF lookup.
    - **Symptom.** One angle is always a close return.
    - **Cause.** The cable or the case is in the scan plane. Stage 1.3.
    - **Fix.** Move the cable. Confirm the fixed return is gone before you call the scan clean.
    - **Symptom.** The target directly ahead of the chassis does not appear at the `0` rad beam (`ranges[225]`).
    - **Cause.** The LD19 housing 0° forward arrow is rotated relative to chassis `+X`, or `laser_yaw` is wrong.
    - **Fix.** Check the 0° forward arrow on the LD19 housing (Stage 1.3). Either remount it facing `+X` or pass the measured counter-clockwise offset via `laser_yaw:=<rad>` and verify the target aligns with `+X` in TF.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 4.5 passed</label></p>

### 4.6 Stage gate { #step-4-gate .nomad-step .nomad-step--gate data-stage="4" data-step="gate" }

Stop the launch when you are done looking. The port should be free for the next session.

!!! success "Expected result"

    The build log has the adapter id, the `/scan` rate, the frame `laser_frame`, and one range check against a known distance. Slam was not started.

??? failure "If this fails…"

    - **Symptom.** You ticked the gate from `ros2 topic list` alone.
    - **Cause.** A topic can exist with no messages.
    - **Fix.** The pass is `ros2 topic hz /scan` plus one echoed scan whose `frame_id` is `laser_frame`. Untick this until both are in the log.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Stage 4 gate passed</label></p>

## Inspect the scan

From a laptop on the same LAN, same `ROS_DOMAIN_ID`:

```bash
source /opt/ros/lyrical/setup.bash
rviz2
```

Add a LaserScan display on `/scan`, fixed frame `laser_frame`. After this stage, the optional [dashboard](dashboard.md) can show the same scan in a browser. Optional bag:

```bash
ros2 bag record /scan /tf /tf_static -o ~/nomad_bags/stage4
ros2 bag info ~/nomad_bags/stage4
```

## Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| No `/dev/ld19` | udev ID mismatch, or rule not installed | Compare `lsusb` with the rule. Reinstall. Replug. |
| Permission denied on `/dev/ld19` | Session not in `dialout` | New login. Do not chmod 777. |
| Bytes with no `0x54` | Baud, floating PWM pin, or silent sensor | Ground PWM, power-cycle, repeat `od`. |
| ModemManager grabs the tty | Rule missing `ID_MM_DEVICE_IGNORE` | Reinstall `udev/99-ld19-lidar.rules`. |
| `/scan` silent | Driver not launched, or port busy | `ros2 node list`. Stop any leftover reader. |
| Forward target not at `ranges[225]` | Housing arrow not on `+X`, or wrong `laser_yaw` | Remount or pass the measured yaw. |

<div class="nomad-stage-nav">
  <a href="../stage-3/">Stage 3 — Pi and ROS</a>
  <a href="../stage-5/">Stage 5 — Motors</a>
</div>
