# Stage 4 — LD19 lidar check

Stage 3 is gated. The sensor is a youyeetoo FHL-LD19 on a USB-UART adapter, 230400 baud, 10 Hz vendor scan rate, 5 V. The header UART is not used. Reference: [pinout](../hardware/pinout-interfaces.md#ld19), [bring-up](../bringup/index.md#ld19-bench-verification).

The sensor PWM pin is the speed input. Tie it to GND before 5 V is applied. That is not the motor PWM.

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

Clone the driver into this workspace and build it. It is not vendored. The bring-up file starts `ldlidar_stl_ros2_node` with `ld19.yaml`: product `LDLiDAR_LD19`, topic `scan`, frame `laser_frame`, port `/dev/ld19`, baud 230400.

```bash
cd ~/nomad/ros2_ws/src
git clone https://github.com/ldrobotSensorTeam/ldlidar_stl_ros2.git
cd ~/nomad/ros2_ws
source /opt/ros/lyrical/setup.bash
rosdep install --from-paths src --ignore-src -y
colcon build --symlink-install
source install/setup.bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=true use_slam:=false
```

Leave that launch running for 4.5. `dry_run` stays true. `use_slam` stays false. There is still no odometry publisher.

!!! success "Expected result"

    The launch stays up. The LD19 node does not exit with a port error. `ros2 node list` shows the lidar node and `robot_state_publisher`.

??? failure "If this fails…"

    - **Symptom.** Package `ldlidar_stl_ros2` is not found.
    - **Cause.** The clone or the build did not finish, or `install/setup.bash` was not sourced.
    - **Fix.** `colcon list` must show `ldlidar_stl_ros2`. Source the workspace in the same shell as the launch.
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

!!! success "Expected result"

    The type is `sensor_msgs/msg/LaserScan`. `frame_id` is `laser_frame`. `ros2 topic hz /scan` is a steady rate. The vendor figure is 10 Hz with the sensor PWM pin grounded. This unit is unmeasured. Write the rate you saw in the build log. A steady rate near that figure passes. A silent topic, or a rate under 1 Hz, fails. One known target distance compared with the scan is written down. Specified range is 0.02–12 m.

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
