# Software

Target stack: Ubuntu 24.04, ROS 2 Jazzy, `slam_toolbox`, Nav2. No workspace is in this repo. No package is installed. Node names below are roles, not committed package names.

The chassis is skid-steer and will be modeled as differential drive once track separation and sprocket radius exist. Both are **TBD**. The ROB0128 listing does not include wheel encoders, and none were ordered. `odom` will not come from wheel ticks unless encoders are added.

No IMU is in the BOM. Do not add an EKF that expects one.

## Node graph

```mermaid
flowchart LR
  driver["LD19 driver, package TBD"] -->|LaserScan| scan["scan topic"]
  scan --> slam["slam_toolbox"]
  scan --> local["Nav2 local costmap"]
  slam -->|OccupancyGrid| map["/map"]
  map --> global["Nav2 global costmap"]
  odom["odom source, TBD"] -->|Odometry and TF| tf["TF"]
  slam -->|map to odom| tf
  urdf["robot_state_publisher, URDF TBD"] -->|static TF| tf
  nav["Nav2 controller"] -->|Twist| cmd["/cmd_vel"]
  cmd --> pwm["skid-steer PWM node, not written"]
  pwm --> mdd["MDD3A"]
```

`/scan` is the conventional LaserScan name and is not reserved. The driver topic is whatever bring-up records. `/cmd_vel` is the command the PWM node will subscribe to. That node does not exist.

A known LD19 candidate is `ldlidar_stl_ros2`. It is not vendored and it has not been built here. Pick a driver at the [lidar bench check](../bringup/index.md), then name it on this page.

## TF tree

```mermaid
flowchart LR
  map["map"] --> odom["odom"]
  odom --> base_footprint["base_footprint"]
  base_footprint --> base_link["base_link"]
  base_link --> laser_frame["laser_frame"]
```

| Transform | Publisher | State |
| --- | --- | --- |
| `map` → `odom` | `slam_toolbox` | Mode and config TBD |
| `odom` → `base_footprint` | Odometry source | No encoders in the BOM. Source TBD. |
| `base_footprint` → `base_link` | `robot_state_publisher` | Static. Vertical offset TBD. |
| `base_link` → `laser_frame` | `robot_state_publisher` | Static. Pose TBD. Vendor pitch is 0–2°. |

`base_footprint` stays on the ground plane, no roll or pitch. `base_link` is the chassis body. `laser_frame` is the LD19 optical center. None of those poses have been measured. An identity `odom` → `base_footprint` is not a navigation configuration.

## slam_toolbox

Install `ros-jazzy-slam-toolbox` with the image. Not installed.

`slam_toolbox` publishes `map` → `odom` and expects something else to publish `odom` → base. With no wheel encoders that second transform has no publisher. The open choice is scan-matching odometry in its own node, or encoders added later. `sync` versus `async` is not selected. Do not treat "async is usual" as a decision already made.

The laser frame in the slam config must be `laser_frame`, matching the URDF.

## Nav2

Install `ros-jazzy-navigation2` and `ros-jazzy-nav2-bringup` with the image. Not installed.

The global costmap uses the slam map. The local costmap uses the laser. The controller is a differential-drive controller for a tracked chassis, after track separation and sprocket radius are measured. No velocity limits, no footprint, and no inflation radius are in this repo. Inventing them would be a guess.

Do not send Nav2 goals until `/cmd_vel` has been shown, on a raised chassis, to match the direction map from the [motor smoke test](../bringup/index.md). Recovery behaviors that command motion stay off until that test exists.
