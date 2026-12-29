# Software

Target stack: Ubuntu 26.04 LTS Server (Resolute), ROS 2 Lyrical Luth (LTS until May 2031), `slam_toolbox`, Nav2. Packages live under `ros2_ws/src/`. CI builds and tests them. On 2026-12-29 the five packages in tree built natively on the Pi in 47 s, and `colcon test --python-testing pytest` reported 311 tests and 0 failures. On 2026-12-20 the four packages then in tree built natively on the Pi in 17.7 s and 192/192 native tests passed (38 C++17 `nomad_ld19_driver`, 154 Python 3.14.4 `nomad_motor_driver`). The image script is `scripts/setup-pi5.sh`. That Stage 3 bench run completed it on Ubuntu Server 26.04.1 LTS (kernel `7.0.0-1024-raspi aarch64`). The next gate is Stage 4 LD19 USB-UART bring-up.

| Package | Role |
| --- | --- |
| `nomad_description` | URDF. `base_footprint` → `base_link` → `laser_frame` (with configurable `laser_yaw`). `imu_link` is commented out. |
| `nomad_ld19_driver` | Native ROS 2 Lyrical C++17 UART driver for the LD19 lidar. Publishes fixed-size (`450`-bin), non-overlapping `LaserScan` frames on `/scan`. |
| `nomad_motor_driver` | `/cmd_vel` to MDD3A via 20 kHz RP1 sysfs PWM. Mixer, 50% cap, ramp, and watchdog are pure Python. |
| `nomad_dashboard` | Self-made HTTP and WebSocket dashboard. rclpy plus aiohttp. No rosbridge, Foxglove bridge, or frontend framework. |
| `nomad_bringup` | Launch and parameter files for the description, the LD19 driver, the motor driver, lifecycle-managed `slam_toolbox`, `nomad_health`, and the optional dashboard. |

The LD19 driver is `nomad_ld19_driver` in `ros2_ws/src/nomad_ld19_driver/`, built with `colcon build` alongside the rest of the workspace. There is no `ldlidar_stl_ros2` dependency. The chassis is skid-steer. Track separation and sprocket radius are **TBD**, so the mixer is a normalized arcade mix, not calibrated kinematics.

Bench command sheet: [Quick reference](../quick-reference.md).

## Phase 1 motor policy

The ROB0128 motors are rated 6 V, operating 2–7.5 V. The motor pack is a 3S LiPo (11.1 V nominal, 12.6 V full). Phase 1 still connects that pack to the MDD3A and enforces three limits in `nomad_motor_driver`:

| Limit | Default | Effect |
| --- | --- | --- |
| `max_duty_cycle` | 0.50 | A command of `±1` becomes 50% duty. Average voltage is about 5.6 V nominal and about 6.3 V full. The pulses are still pack voltage. |
| `max_duty_delta_per_sec` | 0.50 | Output duty slews. Stop to the cap takes one second. |
| `cmd_vel_timeout_sec` | 0.5 | If `/cmd_vel` is older than this, both channels go to `(0, 0)` immediately. The next command ramps up from zero. |

`config/motor_driver.yaml` sets those defaults. Both `DriveController` and `SysfsPwmBackend` independently enforce a hard 50% ceiling (`HARD_MAX_DUTY_CYCLE = 0.50`) and reject `max_duty_cycle > 0.50` unless `allow_full_duty_for_6v_rail: true` is explicitly set (only for a regulated 6 V rail). `MotorNode` also rejects startup `max_duty_delta_per_sec > 0.50` and `cmd_vel_timeout_sec > 0.5`, matching `check_params.py` and the safety case. Do not raise 0.50 while the pack is a raw 3S. The MDD3A test buttons are full duty and bypass the cap. Startup parameters are declared read-only, and the watchdog and slew limiter run on a monotonic clock (`STEADY_TIME`). Power and the checklist are on [Power and wiring](../hardware/power-wiring.md).

`dry_run` defaults to true. The node publishes pin duties without opening `/sys/class/pwm`. RP1 PWM0 channel indices (`pwm_m1a`, `pwm_m1b`, `pwm_m2a`, `pwm_m2b`) stay at `-1` until continuity is checked against the [pinout](../hardware/pinout-interfaces.md#mdd3a) table. M1 is the left track and M2 is the right track until the smoke test says otherwise. `invert_left` and `invert_right` flip one side.

Each control cycle writes the hardware backend first and then publishes `std_msgs/Float32MultiArray` on `~/duty` (`/nomad_motor_driver/duty`). The four values are left A, left B, right A, and right B. That is the commanded duty, not a measured current. If a hardware write fails, the node forces a fail-safe stop and publishes all zeros. The SIL test reads `~/duty`.

Live PWM uses Raspberry Pi 5 RP1 4-channel hardware PWM (`rp1_pwm0`, `pwm@98000`) at 20 kHz (`50,000 ns` period, the MDD3A maximum) via Linux sysfs (`/sys/class/pwm/pwmchip*`) on BCM GPIOs 12, 13, 18, and 19 (channels 0–3). `pwm_chip` defaults to `-1` (auto-detects the 4-channel `raspberrypi,rp1-pwm` header controller and refuses the cooling-fan controller or mismatched chips). Overlay source is `hardware/overlays/pwm-4chan-pi5.dts`. `scripts/setup-pi5.sh` compiles and installs it into the active firmware overlays directory (`/boot/firmware/current/overlays/` on Ubuntu 26.04) and `/etc/flash-kernel/dtbs/overlays/`. udev setup is documented under [MDD3A pinout](../hardware/pinout-interfaces.md#pi-5-4-channel-rp1-pwm-overlay-and-udev-permissions). The driver does not use `gpiod` or software PWM.

## Launch arguments

| Argument | Default | Used by |
| --- | --- | --- |
| `dry_run` | `true` | `nomad_motor_driver` |
| `use_lidar` | `true` | starts `ld19_node` |
| `use_slam` | `false` | starts lifecycle `slam_toolbox` |
| `use_health` | `true` | starts `nomad_health` (`/diagnostics` at 1 Hz) |
| `use_dashboard` | `false` | starts `nomad_dashboard` on port 8787 |
| `dashboard_port` | `8787` | dashboard HTTP port |
| `dashboard_bind` | `0.0.0.0` | bind address so a Mac and a phone can connect |
| `dashboard_origins` | empty | extra WebSocket Origin allowlist entries, comma-separated |
| `use_sim_time` | `false` | description, motor, lidar, slam, health |
| `laser_yaw` | `0.0` | xacro yaw of `laser_frame` |

```bash
ros2 launch nomad_bringup bringup.launch.py --show-args
```

## Node graph

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true, "padding": 8}, "themeVariables": {"fontSize": "16px"}}}%%
flowchart LR
  driver["nomad_ld19_driver"] -->|LaserScan| scan["/scan"]
  scan --> slam["slam_toolbox"]
  scan --> odom["laser odometry"]
  scan --> local["Nav2 local costmap"]
  slam -->|OccupancyGrid| map["/map"]
  map --> global["Nav2 global costmap"]
  odom -->|odom TF| tf["TF"]
  slam -->|map TF| tf
  urdf["nomad_description"] -->|static TF| tf
  nav["Nav2 controller"] -->|Twist| cmd["/cmd_vel"]
  cmd --> pwm["nomad_motor_driver"]
  pwm --> mdd["MDD3A"]
```

`/diagnostics` is `diagnostic_msgs/msg/DiagnosticArray` at 1 Hz from the LD19 driver, the motor driver, and `nomad_health`. Hardware IDs are `nomad/ld19`, `nomad/mdd3a`, and `nomad/pi5`. Host diagnostics publish numeric Wi-Fi RSSI in dBm and never SSID, BSSID, MAC, or IP. `nomad_health: pi5_host` is WARN when throttle flags cannot be read (`throttled_hex=unavailable`); a missing `vcgencmd` or a `/dev/vcio` permission error is not a pass.

The LD19 status is ERROR while the serial port is closed or the last scan age is greater than or equal to `serial_timeout_ms`. It is WARN when `scan_hz` is outside 8–12 Hz, the latest scan has no valid points, or `crc_errors` increased since the previous publish. A healthy stream is OK, including after a reconnect. `reconnect_count` and `timeout_count` stay lifetime key-values, so a disconnect, a failed reopen, or repeated flapping remains visible in the counters even after the level returns to OK.

`/scan` is the LaserScan from `ld19.yaml` (`topic_name: scan`, `frame_id: laser_frame`, `scan_bins: 450`, `port_name: /dev/ld19`, `baudrate: 230400`). `header.stamp` is the first ray of the scan, and `time_increment` is `scan_time / (scan_bins - 1)`. `/cmd_vel` is the topic `nomad_motor_driver` subscribes to. The subscription is `geometry_msgs/msg/Twist` with reliable QoS and depth 1, so a stalled executor keeps only the newest command. `~/duty` stays `std_msgs/msg/Float32MultiArray` at depth 10 for SIL and the motor tests. ROS 2 Lyrical Nav2 defaults `enable_stamped_cmd_vel` to `true` (`TwistStamped`). This stack consumes unstamped `Twist`, so Nav2 must set `enable_stamped_cmd_vel: false`. The laser-odometry node in the diagram is not in this repo. Nav2 is installed by the setup script and is not launched by `bringup.launch.py`.

## Latching E-STOP

`nomad_motor_driver` advertises `/nomad_motor_driver/estop` as `std_srvs/srv/SetBool`. `data: true` latches every output at zero immediately and ignores `/cmd_vel` until `data: false`. Release does not resume the previous twist; a fresh command is required. The latch is visible as `estop_latched` on `nomad_motor_driver: drive`, and the drive status is WARN while it is set. `SetBool` is the standard service that can carry both engage and release. Two `Trigger` services would split one latch across two names, and a custom interface is unnecessary. Engage and release are idempotent. The 50% cap, slew, watchdog, fail-closed twists, and `dry_run` path stay in force.

## Dashboard

`nomad_dashboard` is off unless `use_dashboard:=true`. One port serves the static page and a WebSocket. The bridge subscribes only to `/scan`, `/diagnostics`, `/nomad_motor_driver/duty`, `/tf`, and `/tf_static`. `/scan` is packed as a compact `NSCN` binary frame. The browser cannot name a topic or a service. E-STOP is hard-wired to `/nomad_motor_driver/estop`. Any paired client may engage E-STOP. Only the active driver may release it. If that driver disconnects or leaves the seat while the latch is set, the latch stays engaged until a new driver takes the seat and releases. A reconnecting browser is an observer until it claims drive.

The dashboard is for home Wi-Fi or Tailscale. Do not port-forward it and do not expose it to the internet. Binding `0.0.0.0` is what lets a Mac and a phone reach the Pi; a bind address alone does not stop another device on the same LAN from opening the page. Unpaired clients get only the static page. Pair with `ros2 run nomad_dashboard pair`, then enter the one-time code in the browser. Optional `python3-qrcode` prints a terminal QR of that code. The Pi stores a hash of the per-device credential under `~/.config/nomad/dashboard`. List and revoke with `ros2 run nomad_dashboard devices list` and `devices revoke <id>`. Open `http://nomad.local:8787/` or `http://<pi-ip>:8787/`. Prefer Tailscale for anything beyond the bench. The threat model and ASVS checklist are on [Dashboard security](../security.md).

Teleop on the Pi allows one driver. Other tabs observe. Hold-to-drive sends a heartbeat every 0.10 s. If the heartbeat is silent for 0.30 s, the WebSocket drops, the tab hides, or the hold ends, the dashboard publishes one zero `/cmd_vel` and then stops publishing. 0.30 s covers two missed heartbeats and phone Wi-Fi jitter, and it is still inside the motor driver's 0.5 s watchdog, which remains the backstop. Commands are clamped to the operator speed cap, and that cap cannot exceed the driver's normalized `[-1, 1]` limit. A 4.0 /s rate limit keeps a jump from stepping straight to the cap.

```bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=true use_slam:=false use_dashboard:=true
```

The runbook page is [Dashboard](../runbook/dashboard.md).

## TF tree

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true, "padding": 8}, "themeVariables": {"fontSize": "16px"}}}%%
flowchart LR
  map["map"] --> odom["odom"]
  odom --> base_footprint["base_footprint"]
  base_footprint --> base_link["base_link"]
  base_link --> laser_frame["laser_frame"]
```

| Transform | Publisher | State |
| --- | --- | --- |
| `map` → `odom` | `slam_toolbox` (`async_slam_toolbox_node`) | Online async. Config is `nomad_bringup/config/slam_toolbox.yaml`. |
| `odom` → `base_footprint` | Laser odometry | No wheel encoders. Publisher is not in this repo. |
| `base_footprint` → `base_link` | `robot_state_publisher` | Static. Vertical offset is a provisional placeholder. |
| `base_link` → `laser_frame` | `robot_state_publisher` | Static. Mast pose is a provisional placeholder. Yaw is `laser_yaw`. Vendor pitch is 0–2°. |

`base_footprint` stays on the ground plane. `base_link` is the chassis body. `laser_frame` is the LD19 optical center. The numbers in `nomad.urdf.xacro` are placeholders from the ROB0128 listing envelope (225 × 220 × 108 mm) and an unmeasured mast. Verify them after assembly. An identity `odom` → `base_footprint` is not a navigation configuration. `bringup.launch.py` does not publish one.

`imu_link` is in the URDF as a comment. Phase 1 has no IMU.

## Laser odometry

Phase 1 has no wheel encoders on the ROB0128, and none were ordered. `odom` → `base_footprint` comes from scan matching on `/scan`. Wheel ticks are not a source unless encoders are added later. The matching node is not chosen and is not vendored. Leave `use_slam:=false` until that transform is on the wire. `slam_toolbox` publishes `map` → `odom` and expects something else to publish `odom` → `base_footprint`.

## slam_toolbox

`scripts/setup-pi5.sh` installs `ros-lyrical-slam-toolbox`. The bring-up launch starts `async_slam_toolbox_node` as a `LifecycleNode` with automatic configure and activate transitions when `use_slam:=true` (forwarding `use_sim_time`). `use_lifecycle_manager` is false. The parameter file sets `scan_topic: /scan`, `base_frame: base_footprint`, `odom_frame: odom`, and `map_frame: map`. `max_laser_range: 12.0` is the LD19 vendor range, not a measurement of this unit. Other solver knobs stay at the package defaults.

```bash
ros2 lifecycle get /slam_toolbox
```

Pass: `active [3]`. A node that is listed and still `unconfigured` or `inactive` is not mapping.

## Bags and remote view

The repo ships a synthetic scan bag for CI SIL: `ros2_ws/src/nomad_bringup/bags/ld19_synth` (`/scan`, `laser_frame`, 10 Hz, 450 points). Inspect it with `ros2 bag info`. Replay on a workstation with `use_lidar:=false` and, if the replay publishes `/clock`, `use_sim_time:=true`.

On the robot, record a bench bag from a sourced shell:

```bash
ros2 bag record /scan /tf /tf_static /cmd_vel /nomad_motor_driver/duty -o ~/nomad_bags/bench
```

RViz2 stays on the laptop. Same LAN, same `ROS_DOMAIN_ID`. This repo does not install rosbridge or Foxglove. The optional dashboard is the self-made view on port 8787.

## Nav2

`scripts/setup-pi5.sh` installs `ros-lyrical-navigation2` and `ros-lyrical-nav2-bringup`. Bring-up does not launch Nav2. The global costmap uses the slam map. The local costmap uses the laser. The controller is a differential-drive controller for a tracked chassis, after track separation and sprocket radius are measured. No velocity limits, no footprint, and no inflation radius are in this repo.

Do not send Nav2 goals until `/cmd_vel` has been shown, on a raised chassis, to match the direction map from the [motor smoke test](../bringup/index.md). Recovery behaviors that command motion stay off until that test exists. Phase 1 consumes unstamped `Twist` on `/cmd_vel`. ROS 2 Lyrical Nav2 defaults `enable_stamped_cmd_vel` to `true`, so set it to `false` or Nav2 publishes `TwistStamped` that `nomad_motor_driver` does not subscribe to. A later `TwistStamped` subscription can land without changing the `~/duty` layout.

## Phase 2 IMU

No IMU is in the Phase 1 bill of materials. Do not add an EKF that expects one. A later phase can add a BNO085 (UART-RVC or SPI) or an ICM-42688-P. The URDF has a commented `imu_link` for that mount. Uncomment it after the board is fitted and the offset is measured. An EKF waits on that sensor actually publishing.

## Checks

From a checkout, without hardware:

```bash
python3 -m pytest ros2_ws/src/nomad_motor_driver/test
```

On the Pi, after `colcon build` and `source install/setup.bash`. Lidar and TF:

```bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=true use_slam:=false
```

```bash
ros2 topic hz /scan
ros2 run tf2_tools view_frames
```

`/scan` should be `sensor_msgs/msg/LaserScan` with `frame_id` `laser_frame` and 450 ranges. Vendor scan rate is 10 Hz. This unit is unmeasured.

Motor command, chassis raised, `dry_run:=true` until the RP1 PWM channel map is verified. Publish faster than the 0.5 s watchdog. A single message is forced to zero when it goes stale. Ctrl-C stops the publisher, and the watchdog zeros the outputs within 0.5 s.

```bash
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}" --rate 10
```

`linear.x` of 0.2 is inside the normalized mixer, so the duty target is `0.2 × 0.50 = 0.10`, and the ramp approaches it at 0.50 duty per second. Bench steps are on [Bring-up](../bringup/index.md).
