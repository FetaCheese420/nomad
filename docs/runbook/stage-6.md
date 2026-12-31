# Stage 6 — First SLAM map

Stage 5 is gated. The floor is clear. The fuse is in reach. Commands stay slow. The 50% cap and the watchdog are still in force.

<div class="nomad-contract">
  <section>
    <h2>Enter when</h2>
    <p>Stage 5 gate is ticked. Direction map matches the floor plan. A real <code>odom</code> → <code>base_footprint</code> publisher is chosen. Identity odom is not allowed.</p>
  </section>
  <section>
    <h2>Leave when</h2>
    <p><code>odom</code> → <code>base_footprint</code> changes when the chassis moves, <code>slam_toolbox</code> is <code>active</code>, and <code>map_saver_cli</code> wrote a map that matches the inspect step.</p>
  </section>
</div>

Phase 1 has no wheel encoders. `odom` → `base_footprint` has to come from laser scan matching on `/scan`. That publisher is not in this repo. `slam_toolbox` publishes `map` → `odom` and will not build a useful map without the other half. Do not publish an identity static transform and call it odometry. Reference: [software](../software/index.md#laser-odometry), [TF table](../software/index.md#tf-tree).

RViz stays off the Pi. The image is Ubuntu Server and the Pi has 4 GB. Inspect `/map` from a laptop RViz2 on the same LAN and `ROS_DOMAIN_ID`, or from the CLI on the Pi. This repo does not install rosbridge or Foxglove. The optional [dashboard](dashboard.md) is the self-made view.

### 6.1 Laser odometry TF { #step-6-odom .nomad-step data-stage="6" data-step="odom" }

Bring up the lidar as in Stage 4, still with `use_slam:=false`. Start the scan-matching node you have chosen. Then:

```bash
source /opt/ros/lyrical/setup.bash
source ~/nomad/ros2_ws/install/setup.bash
ros2 run tf2_ros tf2_echo odom base_footprint
```

Push the chassis a short distance by hand, fuse open, so the tracks are not powered for this check. The printed translation or yaw must change. Put it back. The numbers must change again.

!!! success "Expected result"

    `tf2_echo` prints a transform, and that transform changes when the chassis moves. The build log names the node that publishes it. An identity transform that never changes is a fail.

??? failure "If this fails…"

    - **Symptom.** `tf2_echo` reports that a frame does not exist.
    - **Cause.** Nothing is publishing `odom` → `base_footprint`. The description launch only publishes the static chain from `base_footprint` down.
    - **Fix.** Leave `use_slam` false. Do not add a static identity publisher. Install a scan matcher, point it at `/scan` and `laser_frame`, and repeat the push test.
    - **Symptom.** The transform changes when the robot is still.
    - **Cause.** The matcher is tracking noise, or the lidar is moving on a loose mast.
    - **Fix.** Tighten the mast. A still robot should hold still in the echo, within a small jitter you write down. A transform that wanders by tens of centimetres at rest will poison the map.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 6.1 passed</label></p>

### 6.2 Start online async SLAM { #step-6-slam .nomad-step data-stage="6" data-step="slam" }

`slam_toolbox.yaml` sets `base_frame: base_footprint`, `odom_frame: odom`, `map_frame: map`, and `scan_topic: /scan`. The launch starts `async_slam_toolbox_node` only when `use_slam:=true`. `max_laser_range: 12.0` is the vendor range, not a measurement of this unit.

Tracks can stay up for this step. You are checking that the node lives, not driving yet.

```bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=true use_slam:=true
```

```bash
ros2 node list
ros2 lifecycle get /slam_toolbox
ros2 topic info /map
ros2 run tf2_tools view_frames
```

The launch configures and activates the lifecycle node. `use_sim_time` stays false on the real robot.

!!! success "Expected result"

    `slam_toolbox` is in the node list. `ros2 lifecycle get /slam_toolbox` prints `active [3]`. `/map` has a publisher. `view_frames` now includes `map` → `odom` and the odom transform from 6.1, plus `base_footprint` → `base_link` → `laser_frame`. `dry_run` is still true, so the motors are not armed.

??? failure "If this fails…"

    - **Symptom.** `slam_toolbox` exits complaining about `base_footprint` or `odom`.
    - **Cause.** 6.1 is not actually publishing, or the laser frame in the scan does not match the URDF.
    - **Fix.** Stop the launch. `tf2_echo odom base_footprint` must work while the lidar is up. `frame_id` on `/scan` must be `laser_frame`. Then relaunch.
    - **Symptom.** `/map` never appears and the node is up.
    - **Cause.** No scans are arriving, or the message frame cannot be transformed.
    - **Fix.** `ros2 topic hz /scan` in the same sourced shell. A live scan and a broken TF is a 6.1 problem, not a reason to edit the solver plugin.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 6.2 passed</label></p>

### 6.3 Drive slowly { #step-6-drive .nomad-step data-stage="6" data-step="drive" }

Put the chassis on the floor only now. Single-action physical kill switch and inline fuse in reach. Clear a few metres. Keep motor power **off** while launching live motors and slam (confirm `ros2 topic info /cmd_vel` prints `Publisher count: 0` first). Live mode starts with E-STOP latched; energize motor power, release `/nomad_motor_driver/estop`, then start teleop and keep `linear.x` small. The cap is still 0.50, so `0.2` is a 0.10 duty target.

```bash
ros2 topic info /cmd_vel   # must print: Publisher count: 0
ros2 launch nomad_bringup bringup.launch.py dry_run:=false use_lidar:=true use_slam:=true
```

After energizing motor power, release the startup E-STOP latch and start teleop:

```bash
ros2 service call /nomad_motor_driver/estop std_srvs/srv/SetBool "{data: false}"
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

Drive a short out-and-back. Stop by releasing the key. The watchdog zeros the motors 0.5 s after teleop stops publishing. If teleop keeps sending zeros, the ramp slews down instead. Either way the robot stops. If it does not, pull the fuse.

!!! success "Expected result"

    The robot creeps, follows the key you pressed, and stops when you stop commanding it. No track is against a wall. The direction matches the Stage 5 map.

??? failure "If this fails…"

    - **Symptom.** The robot leaps or the duty is clearly not a creep.
    - **Cause.** Teleop's speed scale is above the 0.2 you used on the blocks, or the cap was edited.
    - **Fix.** Pull the fuse if it is still moving. Lower the teleop scale. `ros2 param get /nomad_motor_driver max_duty_cycle` must be `0.5` on Path A.
    - **Symptom.** Forward on the keyboard is backward on the floor.
    - **Cause.** Stage 5's invert flags were not the ones in the yaml you just launched.
    - **Fix.** Stop. Fix the flags. Do not finish a map with the signs reversed. The map will still look locally consistent and the goal poses will be wrong.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 6.3 passed</label></p>

### 6.4 Inspect /map { #step-6-inspect .nomad-step data-stage="6" data-step="inspect" }

While the robot is still in the same run, confirm the grid is updating. `map_update_interval` is 1.0 s, so the topic is on the order of 1 Hz, not 10.

```bash
ros2 topic hz /map
ros2 topic echo /map --once --field info
```

On a laptop, same LAN and `ROS_DOMAIN_ID`:

```bash
source /opt/ros/lyrical/setup.bash
rviz2
```

Add Map on `/map` and LaserScan on `/scan`. Fixed frame `map`. The Pi itself does not run RViz. Optional record:

```bash
ros2 bag record /scan /tf /tf_static /map /cmd_vel -o ~/nomad_bags/stage6
```

!!! success "Expected result"

    `/map` is publishing. The echoed `info` has a non-zero `width` and `height`. A wall you drove past shows up as occupied cells, and empty floor shows up as free. A map that is a single blob at the origin after a real drive is a fail.

??? failure "If this fails…"

    - **Symptom.** `hz` on `/map` is silent.
    - **Cause.** Slam is waiting on TF or on scans. The node can be alive and publish nothing.
    - **Fix.** `ros2 topic hz /scan` and `tf2_echo map odom`. Fix the one that is dead. Do not save an empty map to get past 6.5.
    - **Symptom.** The grid is smeared into a spiral.
    - **Cause.** Laser odometry is drifting, or the robot is moving faster than the matcher can track.
    - **Fix.** Slow down. Repeat 6.1's push test. A smeared map is a failed inspect even if the file saves.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 6.4 passed</label></p>

### 6.5 Save the map { #step-6-save .nomad-step data-stage="6" data-step="save" }

`nav2_map_server` is installed with `ros-lyrical-navigation2`. Save from a sourced shell while slam is still running.

```bash
mkdir -p ~/nomad_maps
ros2 run nav2_map_server map_saver_cli -f ~/nomad_maps/first
ls -l ~/nomad_maps/first.yaml ~/nomad_maps/first.pgm
```

Copy the files off the Pi when you want them in the build record. Do not commit them unless you mean to. The repo does not ship a map yet.

!!! success "Expected result"

    `first.yaml` and `first.pgm` exist, the yaml `image:` field points at the pgm, and the picture matches what you saw in 6.4.

??? failure "If this fails…"

    - **Symptom.** `map_saver_cli` times out waiting for `/map`.
    - **Cause.** The topic is namespaced, or slam is not running in this shell's ROS domain.
    - **Fix.** `ros2 topic list` must include `/map`. Source the same setup files as the launch. Save again.
    - **Symptom.** The pgm is a few hundred bytes and almost uniform.
    - **Cause.** You saved before the first map update.
    - **Fix.** Wait until 6.4's `hz` has printed, then save again. Delete the empty pair so the log does not point at it.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 6.5 passed</label></p>

### 6.6 Stage gate { #step-6-gate .nomad-step .nomad-step--gate data-stage="6" data-step="gate" }

Stop teleop, confirm `/nomad_motor_driver/duty` is zeros, **cut motor power first** (open the physical kill switch and pull the fuse), and **only then** stop the launch (`Ctrl-C`). Nav2 goals are not part of this gate. The [software page](../software/index.md#nav2) keeps recovery behaviors off until `/cmd_vel` on the ground matches the Stage 5 direction map. You just did that drive. Navigation bring-up is a later session, with a footprint and velocity limits that this repo does not invent.

!!! success "Expected result"

    The build log names the laser-odometry node, the `/map` check, and the path of `first.yaml`. The robot is stopped. The fuse state is written down. All seven stages are ticked only if their own gates passed.

??? failure "If this fails…"

    - **Symptom.** The map file exists and 6.1 was never ticked.
    - **Cause.** Slam was started on a static identity odom.
    - **Fix.** Delete that map. It is not a commissioning artifact. Repeat from 6.1 with a transform that moves when the robot moves.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Stage 6 gate passed</label></p>

Power-down: stop teleop, pull the fuse, stop the launch, `sudo shutdown -h now`, unplug the bank, cap the pack.

## Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| `odom` frame missing | Scan matcher not running | Leave `use_slam` false. Do not add identity odom. |
| `slam_toolbox` not `active` | Lifecycle configure/activate failed, or TF missing | Read the launch log. `tf2_echo odom base_footprint` must work first. |
| `/map` silent | No scans or broken TF | `ros2 topic hz /scan` and `tf2_echo map odom`. |
| Laptop RViz sees nothing | Different LAN, guest Wi-Fi, or `ROS_DOMAIN_ID` | Same subnet. `echo "$ROS_DOMAIN_ID"` on both sides. |
| Map saved empty | Saved before the first update | Wait for `/map` hz, then save again. |

<div class="nomad-stage-nav">
  <a href="../stage-5/">Stage 5 — Motors</a>
  <a href="../">Runbook overview</a>
</div>
