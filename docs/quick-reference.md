# Quick reference

Bench sheet. Procedures stay in the [runbook](runbook/index.md). Datasheet notes stay on the hardware and software pages.

## Source a shell

Every ROS command on the Pi needs both overlays, in this order:

```bash
source /opt/ros/lyrical/setup.bash
source ~/nomad/ros2_ws/install/setup.bash
echo "$ROS_DISTRO"    # lyrical
```

A login shell started after `scripts/setup-pi5.sh` already sources Lyrical from `~/.bashrc`. It does not source the workspace. After `usermod` into `dialout`, `gpio`, and `video`, log out and back in, or reboot. `groups` in the old SSH session is stale. Unprivileged `vcgencmd` needs `/dev/vcio` as group `video` mode `0660` (`udev/99-vcio.rules`).

## Launch arguments

`ros2 launch nomad_bringup bringup.launch.py --show-args`

| Argument | Default | Effect |
| --- | --- | --- |
| `dry_run` | `true` | Publish `/nomad_motor_driver/duty`. Do not open `/sys/class/pwm`. |
| `use_lidar` | `true` | Start `nomad_ld19_driver` on `/dev/ld19`. |
| `use_slam` | `false` | Start lifecycle `slam_toolbox`. Needs `odom` → `base_footprint`. |
| `use_health` | `true` | Start `nomad_health` and publish `/diagnostics` at 1 Hz. |
| `use_dashboard` | `false` | Start the self-made dashboard on port 8787. |
| `dashboard_port` | `8787` | Dashboard HTTP port. LAN or Tailscale only. |
| `dashboard_bind` | `0.0.0.0` | Bind address so a Mac and a phone can connect. |
| `dashboard_origins` | empty | Extra WebSocket origins, comma-separated, for example `http://<tailnet-host>:8787`. |
| `use_sim_time` | `false` | Use `/clock`. Set true only when a bag or simulator publishes `/clock`. |
| `laser_yaw` | `0.0` | Yaw of `laser_frame` relative to `base_link`, radians, CCW positive. |

`description.launch.py` takes `use_sim_time` and `laser_yaw` only.

## Topics and TF

| Name | Type | Publisher |
| --- | --- | --- |
| `/scan` | `sensor_msgs/msg/LaserScan` | `nomad_ld19_driver` (`laser_frame`, 450 bins) |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | teleop, later Nav2 (`enable_stamped_cmd_vel: false`) |
| `/nomad_motor_driver/duty` | `std_msgs/msg/Float32MultiArray` | left A, left B, right A, right B |
| `/diagnostics` | `diagnostic_msgs/msg/DiagnosticArray` | LD19, MDD3A, and Pi 5 health at 1 Hz each |
| `/nomad_motor_driver/estop` | `std_srvs/srv/SetBool` | `true` latches outputs at zero; `false` releases. Dashboard RELEASE is driver-only. |
| `/map` | `nav_msgs/msg/OccupancyGrid` | `slam_toolbox` when active |
| `/tf`, `/tf_static` | TF | slam, laser odometry, `robot_state_publisher` |

```text
map → odom → base_footprint → base_link → laser_frame
```

| Transform | Publisher | Phase 1 state |
| --- | --- | --- |
| `map` → `odom` | `slam_toolbox` | Only after `use_slam:=true` and a real odom source |
| `odom` → `base_footprint` | Laser scan matcher | Not in this repo. Do not fake an identity. |
| `base_footprint` → `base_link` | `robot_state_publisher` | Static. Placeholder z = 0.054 m |
| `base_link` → `laser_frame` | `robot_state_publisher` | Static. Placeholder xyz = 0, 0, 0.10 m. Yaw from `laser_yaw` |

## Assigned pins

Continuity-check before writing yaml. Channel indices stay `-1` until Stage 5.

| MDD3A | RP1 `pwm0` | BCM GPIO | Header pin | Alt |
| --- | --- | --- | --- | --- |
| M1A | 0 | 12 | 32 | `a0` |
| M1B | 1 | 13 | 33 | `a0` |
| M2A | 2 | 18 | 12 | `a3` |
| M2B | 3 | 19 | 35 | `a3` |
| GND | — | Pi GND | TBD until metered | — |
| 5VO | — | leave open | — | — |

LD19: CP2102 USB-UART → `/dev/ld19`, 230400 8N1. Header UART GPIO 14/15 unused. Sensor PWM pin to GND before 5 V.

The optional v1 power-board turret section, when fitted, uses I2C1 with the INA226. INA226 stays at 0x40. PCA9685 is at 0x41. A DNP motor-rail INA226 is at 0x44. GPIO 27, header pin 13, enables the PCA9685 outputs when driven low. GPIO 17 is the motor-rail enable request on v1, v2, v3, and v4. GPIO 22 reads CH224A PG on v1. GPIO 23 is the watchdog heartbeat on v1. GPIO 24 reads INA226 Alert on v1, and the wire-ORed INA226 Alert on v4. GPIO 25, header pin 22, re-arms the watchdog latch on v1. The v1 motor rail also needs the J10 E-STOP closed. A yellow-green LED means CH224A PG is low. An amber LED means the 6.0 V enable pin is high. v2 uses GPIO 2, GPIO 3, and GPIO 17 only. Its Pi supply is J5, and its E-STOP is a mechanical contact on J6. v3 uses GPIO 17 only. Its Pi supply is J2, and J4 carries GPIO17 and GND. v4 uses GPIO 2, GPIO 3, GPIO 17, and GPIO 24. Its INA226 devices are at 0x40, 0x41, and 0x44. Its Pi supply is J2. Phase 1 wiring does not use those pins. Never power the Pi from its own USB-C while a power board is connected.

Full header map: [Pinout and interfaces](hardware/pinout-interfaces.md#pi-5-40-pin-header).

## Motor limits

| Limit | Value |
| --- | --- |
| Carrier | 20 kHz (`pwm_hz: 20000`, 50 000 ns period) |
| Duty cap | `max_duty_cycle: 0.50`, hard unless `allow_full_duty_for_6v_rail` |
| Slew | `max_duty_delta_per_sec: 0.50` |
| Watchdog | `cmd_vel_timeout_sec: 0.5` → both channels `(0, 0)` immediately |
| Control rate | 50 Hz |
| `linear.x: 0.2` | duty target `0.10` after the cap |

Do not press the MDD3A test buttons on a 3S pack. They are full duty.

## Power

| Rail | Phase 1 source |
| --- | --- |
| Pi | Anker 737 USB-C. Expect the 5 A banner and 600 mA USB cap. Never set `usb_max_current_enable=1` on the 737. |
| LD19 | Pi USB-A through the CP2102 adapter, about 180 mA |
| Motors | 3S LiPo → 5–7.5 A fuse → MDD3A VB |
| Logic | 3.3 V RP1 PWM. 10 kΩ pull-downs on M1A–M2B |

Power-up: Pi from the bank, then lidar USB, then pack fuse last. Power-down: stop `/cmd_vel`, pull the fuse, stop the launch, `sudo shutdown -h now`, unplug the bank, cap the pack.

## Commands

```bash
# Workspace
cd ~/nomad/ros2_ws
source /opt/ros/lyrical/setup.bash
rosdep update
rosdep install --from-paths src --ignore-src -y
colcon build --symlink-install
source install/setup.bash
colcon test --event-handlers console_direct+ --python-testing pytest
colcon test-result --verbose

# Lidar
lsusb
ls -l /dev/ld19
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=true use_slam:=false
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=true use_slam:=false use_dashboard:=true
ros2 topic hz /scan
ros2 topic echo /scan --once --field header
ros2 topic hz /diagnostics
ros2 topic echo /diagnostics --once

# Motors, tracks raised
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=false use_slam:=false
ros2 topic echo /nomad_motor_driver/duty
ros2 param get /nomad_motor_driver max_duty_cycle

# TF and SLAM
ros2 run tf2_tools view_frames
ros2 run tf2_ros tf2_echo odom base_footprint
ros2 lifecycle get /slam_toolbox

# Bags
ros2 bag info ~/nomad/ros2_ws/src/nomad_bringup/bags/ld19_synth
ros2 bag record /scan /tf /tf_static /cmd_vel /nomad_motor_driver/duty -o ~/nomad_bags/bench
```

Laptop RViz2, same LAN, same `ROS_DOMAIN_ID` (unset is 0):

```bash
source /opt/ros/lyrical/setup.bash
rviz2
```

Fixed frame `laser_frame` for Stage 4, `map` for Stage 6. The Pi image is Ubuntu Server. Do not run RViz on the Pi.

## Pass flags

| Check | Pass |
| --- | --- |
| `lsb_release -cs` | `resolute` |
| `ls -l /dev/vcio` | `crw-rw---- root video` |
| `vcgencmd get_throttled` | `throttled=0x0` as a `video`-group user. A one-off `sudo vcgencmd get_throttled` is a manual check only. |
| `iw dev wlan0 get power_save` | `Power save: off` |
| `pinctrl get 12,13,18,19` | `a0` on 12–13, `a3` on 18–19 |
| `/scan` | `laser_frame`, 450 ranges, steady near 10 Hz |
| Watchdog | tracks stop within 0.5 s of `/cmd_vel` silence |
