# Bring-up

Stage 0 has been run on the Pi 5 with Ubuntu Server 26.04.1. Stage 3 bench verification ran on 2026-12-20: Ubuntu Server 26.04.1 LTS (64-bit, kernel `7.0.0-1024-raspi aarch64`), Python 3.14.4, ROS 2 Lyrical Luth. The chassis and MDD3A are not in this record. The LD19 is in hand and has not been powered. The next gate is Stage 4 LD19 USB-UART bring-up. The ordered procedure is the [commissioning runbook](../runbook/index.md). This page stays the reference for the same checks. Power rules are on [Power and wiring](../hardware/power-wiring.md). Pins are on [Pinout and interfaces](../hardware/pinout-interfaces.md). The node graph is on [Software](../software/index.md). Commands: [Quick reference](../quick-reference.md).

The image is Ubuntu 26.04 LTS Server (Resolute), arm64. ROS 2 Lyrical Luth is the distro, LTS until May 2031. The Pi has 4 GB and runs `ros-lyrical-ros-base`, not the desktop variant. RViz stays off the Pi.

## Ubuntu 26.04 and ROS 2 Lyrical

`scripts/setup-pi5.sh` is the provisioning script. It refuses any codename other than `resolute`, installs the ROS 2 apt source for that release, then installs `ros-lyrical-ros-base`, `ros-lyrical-slam-toolbox`, `ros-lyrical-navigation2`, `ros-lyrical-nav2-bringup`, `ros-lyrical-robot-state-publisher`, `ros-lyrical-xacro`, `ros-lyrical-tf2-tools`, `ros-lyrical-teleop-twist-keyboard`, `ros-dev-tools`, `device-tree-compiler`, `avahi-daemon`, and `iw`. Pass `--upgrade` to opt in to `apt-get upgrade`. Default is no upgrade. It installs `udev/99-ld19-lidar.rules`, `udev/99-nomad-pwm.rules`, `udev/99-vcio.rules`, and `systemd/nomad-wifi-powersave-off.service`, runs `rosdep init` when needed, runs `rosdep update` as the login user, adds the user to `dialout`, `gpio`, and `video`, and prints the `colcon build` commands. It is idempotent. The 2026-12-20 Stage 3 bench run completed that script on the Pi.

The script compiles `hardware/overlays/pwm-4chan-pi5.dts` to `pwm-4chan-pi5.dtbo`, installs it into `/boot/firmware/current/overlays/` on the Ubuntu 26.04 `os_prefix=current/` layout (legacy images without that prefix use `/boot/firmware/overlays/`), copies it to `/etc/flash-kernel/dtbs/overlays/`, and enables `dtoverlay=pwm-4chan-pi5` under `[pi5]` in `/boot/firmware/config.txt`. Check the layout with `grep os_prefix /boot/firmware/config.txt`. Motor output on this tree is RP1 sysfs PWM.

The 2026-12-20 Stage 3 bench verification recorded: `pwm-4chan-pi5.dtbo` compiled and installed to `/boot/firmware/current/overlays/` and `/etc/flash-kernel/dtbs/overlays/`, with `[pi5] dtoverlay=pwm-4chan-pi5` active. After reboot, `pwmchip0` mapped to `1f00098000.pwm` (`npwm=4`) and `pwmchip1` to `1f0009c000.pwm` (fan). `pinctrl` showed GPIO12/13=`a0` and GPIO18/19=`a3`. Non-root `root:gpio` export/unexport of `pwmchip0/pwm0` succeeded. Wi-Fi power-save was `off`. `dialout` and `gpio` were active. All 4 ROS 2 Lyrical packages built natively in 17.7 s; 192/192 native tests passed (38 C++17 `nomad_ld19_driver`, 154 Python 3.14.4 `nomad_motor_driver`). Dual-SSID Wi-Fi with `key-management: "psk"` was verified on Site A and Site B. Stage 5 still continuity-checks the header before live PWM. A 2026-12-29 rebuild of `main` built the five packages now in tree in 47 s; `colcon test --python-testing pytest` reported 311 tests and 0 failures.

After the script, log out and back in so `dialout`, `gpio`, and `video` apply. Then:

```bash
source /opt/ros/lyrical/setup.bash
echo "$ROS_DISTRO"
groups
```

The Lyrical documentation is the reference if the script and the release diverge: [ROS 2 Lyrical](https://docs.ros.org/en/lyrical/).

- [ ] Ubuntu 26.04 LTS Server image written to the Pi 5.
- [ ] `scripts/setup-pi5.sh` completed, then a new login so `dialout`, `gpio`, and `video` apply.
- [ ] `ROS_DISTRO` prints `lyrical`.
- [ ] `lsusb` on the LD19 adapter recorded. The udev rule matches CP2102 `10c4:ea60`. A different ID means the rule is edited before `/dev/ld19` is trusted.
- [ ] `ros2_ws` built with `colcon build --symlink-install` (includes `nomad_ld19_driver`). `rosdep update` ran before `rosdep install`. The setup script initializes rosdep and then updates it as the login user.
- [ ] Undervoltage / throttling flag read while the Anker 737 is the source. Result recorded. The command is `vcgencmd get_throttled` from `raspi-utils-core`, as a `video`-group user with `/dev/vcio` mode `0660`. A missing command is not a pass. The pass value is `throttled=0x0`.

## Software checks

These run from a checkout of this repo. They do not need the Pi, the lidar, or ROS.

```bash
python3 -m pytest ros2_ws/src/nomad_motor_driver/test
```

The suite covers skid-steer mixing, the 50% duty cap, the slew limit, the 0.5 s watchdog, and the RP1 PWM backend.

On the Pi, after the workspace build:

```bash
cd ~/nomad/ros2_ws
source /opt/ros/lyrical/setup.bash
source install/setup.bash
colcon test --event-handlers console_direct+ --python-testing pytest
colcon test-result --verbose
```

## LD19 bench verification

Do this only after the [pre-power-on checklist](../hardware/power-wiring.md#pre-power-on-checklist). The sensor PWM pin must be at GND before 5 V is applied. That pin is the LD19 speed input, not the motor PWM.

- [ ] `lsusb` identifies the adapter. `/dev/ld19` appears after the udev rule and a new login.
- [ ] Sensor PWM verified at GND with a meter, then 5 V applied.
- [ ] Voltage at P5V inside 4.5–5.5 V.
- [ ] TX idle level is 3.3 V logic, not 5 V.
- [ ] Bytes at 230400 8N1 contain the `0x54` header.
- [ ] `nomad_ld19_driver` publishes fixed-size (`450`-bin) `sensor_msgs/msg/LaserScan` on `/scan`.
- [ ] `ros2 topic hz /scan` recorded. Vendor scan rate is 10 Hz. This unit is unmeasured. Pass criterion is the recorded rate.
- [ ] `frame_id` is `laser_frame`.
- [ ] One known target distance compared with the scan and written down. Specified range is 0.02–12 m. Forward beam at 0 rad is `ranges[225]` when `laser_yaw` is 0.

```bash
stty -F /dev/ld19 230400 cs8 -cstopb -parenb raw -echo
dd if=/dev/ld19 bs=64 count=4 status=none | od -An -tx1
```

```bash
ros2 topic info /scan
ros2 topic hz /scan
ros2 topic echo /scan --once
```

## MDD3A motor smoke test

Chassis raised. Tracks free. Pack disconnect in reach. The Phase 1 command path is `nomad_motor_driver` with `max_duty_cycle` 0.50, the ramp, and the watchdog. The MDD3A test buttons command full duty and bypass that cap. Do not press them while a 3S pack is connected.

RP1 PWM channel numbers (`pwm_m1a`..`pwm_m2b`) stay at `-1` until the pinout table is verified from a continuity check. Until then, `dry_run:=true`. Live PWM also needs `dtoverlay=pwm-4chan-pi5` and a reboot.

- [ ] Chassis raised, both tracks free, disconnect in reach.
- [ ] VB measured inside 4–16 V. Pack is a 3S. The 50% cap is what keeps the average near 6 V.
- [ ] `dry_run:=true`. A slow `/cmd_vel` logs left and right duties at or below 0.50, slewing rather than stepping.
- [ ] Stopping the publisher zeros both channels within 0.5 s.
- [ ] RP1 4-channel PWM overlay (`dtoverlay=pwm-4chan-pi5`) and `udev/99-nomad-pwm.rules` installed; channels `0`–`3` (GPIOs 12, 13, 18, 19) written into `motor_driver.yaml` after continuity and verified against `/sys/class/pwm/pwmchip*`.
- [ ] `dry_run:=false` with a slow forward `/cmd_vel`. Both tracks move. Direction written down. If a side runs backward, swap that motor's two leads **or** set `invert_left` / `invert_right`. Do not do both. If left and right are swapped, swap the M1/M2 motor connectors.
- [ ] Opposite direction checked.
- [ ] Both inputs low: motor stops (brake, per the datasheet).
- [ ] The undriven channel stays still.
- [ ] No-load current on the driven channel measured and written down. Value is TBD until this item is done.
- [ ] Connectors and the driver checked by hand after a short run. No temperature limit is set. Stop and record it if either is uncomfortable to touch.

## On-robot commands

Source the workspace first. Description and motors, lidar on, slam off until laser odometry is publishing `odom` → `base_footprint`:

```bash
source /opt/ros/lyrical/setup.bash
source ~/nomad/ros2_ws/install/setup.bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=true use_slam:=false
```

```bash
ros2 topic hz /scan
ros2 run tf2_tools view_frames
```

`view_frames` should show `base_footprint` → `base_link` → `laser_frame` from `robot_state_publisher`. `map` → `odom` appears only after `use_slam:=true`, and that mode waits on a real odometry publisher. The URDF offsets are provisional. Pass `laser_yaw:=<rad>` when the housing 0° arrow is not along chassis `+X`.

Publish faster than the watchdog. Ctrl-C stops the stream. The driver then forces the outputs to zero.

```bash
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}" --rate 10
```

Keyboard teleop, same cap and watchdog, once the direction map from the smoke test is written down:

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

Inspect `/scan` or `/map` from laptop RViz2 on the same LAN. Do not start RViz on the Pi.
