# Stage 3 — Pi 5 and ROS 2 Lyrical bring-up

Stage 2 is gated. SSH from Stage 0 still works. This stage installs Lyrical and proves the static TF. It does not start the lidar node and it does not open PWM sysfs. Reference: [software](../software/index.md), [bring-up](../bringup/index.md#ubuntu-2604-and-ros-2-lyrical), [quick reference](../quick-reference.md).

<div class="nomad-contract">
  <section>
    <h2>Enter when</h2>
    <p>Stage 2 gate is ticked. SSH works. Pack fuse open. Tracks cannot move under power.</p>
  </section>
  <section>
    <h2>Leave when</h2>
    <p>A fresh login prints <code>ROS_DISTRO=lyrical</code>, the five packages are built, and <code>view_frames</code> shows <code>base_footprint</code> → <code>base_link</code> → <code>laser_frame</code>.</p>
  </section>
</div>

`scripts/setup-pi5.sh` refuses any codename other than `resolute`. It installs `ros-lyrical-ros-base`, slam_toolbox, Nav2, `robot_state_publisher`, `xacro`, `tf2_tools`, `teleop_twist_keyboard`, `ros-dev-tools`, `device-tree-compiler`, `avahi-daemon`, `iw`, and `python3-aiohttp`. Pass `--upgrade` to also run `apt-get upgrade`. Default is no upgrade. It installs `udev/99-ld19-lidar.rules`, `udev/99-nomad-pwm.rules`, `udev/99-vcio.rules`, and `systemd/nomad-wifi-powersave-off.service`, runs `rosdep init` when the default list is missing, then runs `rosdep update` as the login user, and adds the user to `dialout`, `gpio`, and `video`. It compiles `hardware/overlays/pwm-4chan-pi5.dts` to `pwm-4chan-pi5.dtbo`, installs it into the active firmware overlays directory (`/boot/firmware/current/overlays/` on Ubuntu 26.04 when `os_prefix=current/`), persists it under `/etc/flash-kernel/dtbs/overlays/`, and enables `dtoverlay=pwm-4chan-pi5` under `[pi5]`. Confirm the layout with `grep os_prefix /boot/firmware/config.txt`. Stage 5 still verifies the overlay after reboot and continuity-checks the header. Stage 0 already installed `avahi-daemon`, `iw`, and that unit. The script applies them again. Motor output on this tree is RP1 sysfs PWM.

### 3.1 SSH into nomad { #step-3-ssh .nomad-step data-stage="3" data-step="ssh" }

Power the Pi from the Anker 737. Keep the motor pack disconnected and capped throughout Stages 3 and 4 (do not connect VB while installing overlays, rebooting, or reloading udev rules).

```bash
ssh nomad@nomad.local
hostname
lsb_release -cs
whoami
```

!!! success "Expected result"

    Hostname `nomad`, codename `resolute`, user `nomad`.

??? failure "If this fails…"

    - **Symptom.** The host key changed after the re-flash.
    - **Cause.** `known_hosts` still has the previous card.
    - **Fix.** Remove that line with `ssh-keygen -R nomad.local` and connect again. Confirm you meant to replace the card.
    - **Symptom.** The codename is not `resolute`.
    - **Cause.** Stage 0 was ticked on the wrong image.
    - **Fix.** Stop. The setup script will exit. Go back to Stage 0.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 3.1 passed</label></p>

### 3.2 Clone the repo { #step-3-clone .nomad-step data-stage="3" data-step="clone" }

The setup script finds `udev/99-ld19-lidar.rules`, `udev/99-vcio.rules`, and `systemd/nomad-wifi-powersave-off.service` relative to itself. Clone onto the Pi. If `scripts/setup-pi5.sh` is missing, the revision is older than this runbook.

```bash
git clone https://github.com/FetaCheese420/nomad.git ~/nomad
cd ~/nomad
test -f scripts/setup-pi5.sh && test -f udev/99-vcio.rules && test -f systemd/nomad-wifi-powersave-off.service && echo "setup script present"
```

!!! success "Expected result"

    `~/nomad/scripts/setup-pi5.sh` exists and is executable. `udev/99-vcio.rules` and `systemd/nomad-wifi-powersave-off.service` are next to it. `ros2_ws/src` contains `nomad_description`, `nomad_ld19_driver`, `nomad_motor_driver`, `nomad_dashboard`, and `nomad_bringup`.

??? failure "If this fails…"

    - **Symptom.** `test -f` prints nothing.
    - **Cause.** The default branch does not contain the script yet.
    - **Fix.** Check out the revision this runbook came from, then run `test -f` again. Do not copy the script onto the Pi without the `udev/` and `systemd/` directories next to it. The script installs those files.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 3.2 passed</label></p>

### 3.3 Run the setup script { #step-3-setup .nomad-step data-stage="3" data-step="setup" }

Run it as `nomad`, not as root. It calls sudo. It is idempotent. When it finishes, log out and back in, or reboot, so `dialout`, `gpio`, and `video` apply. The script also appends `source /opt/ros/lyrical/setup.bash` to `~/.bashrc`. Use `--upgrade` only when you intend a full package upgrade.

```bash
cd ~/nomad
bash scripts/setup-pi5.sh
# optional: bash scripts/setup-pi5.sh --upgrade
```

New login, then:

```bash
echo "$ROS_DISTRO"
groups
ls -l /dev/vcio
vcgencmd get_throttled
iw dev wlan0 get power_save
```

!!! success "Expected result"

    The script exits 0. After a new login, `ROS_DISTRO` is `lyrical`. `groups` includes `dialout`, `gpio`, and `video`. `ls -l /dev/vcio` shows `crw-rw---- root video`. `vcgencmd get_throttled` prints `throttled=0x0`, the same pass as Stage 0 step 0.11. `iw dev wlan0 get power_save` prints `Power save: off`.

??? failure "If this fails…"

    - **Symptom.** The script says it expected `resolute` and exits.
    - **Cause.** `/etc/os-release` is not Ubuntu 26.04.
    - **Fix.** Do not bypass the check. Reflash Stage 0.
    - **Symptom.** `ROS_DISTRO` is empty in the new login.
    - **Cause.** The bashrc line was not sourced. Login shells read it. `sh -c` does not.
    - **Fix.** `source /opt/ros/lyrical/setup.bash` and confirm the bashrc contains that line once.
    - **Symptom.** `vcgencmd` is missing, or `get_throttled` is not `throttled=0x0`.
    - **Cause.** `raspi-utils-core` is not installed, or the 5 V rail sagged after Stage 0.
    - **Fix.** `sudo apt install -y raspi-utils-core`. Read `vcgencmd get_throttled` again. A missing binary is not a pass. A non-zero flag goes back to Stage 0 step 0.11.
    - **Symptom.** `vcgencmd get_throttled` says permission denied, or `Can't open device file: /dev/vcio`.
    - **Cause.** `udev/99-vcio.rules` is not installed, this login is not in `video`, or the session started before `usermod`.
    - **Fix.** Re-run `scripts/setup-pi5.sh`, then log out and SSH in again. Confirm `ls -l /dev/vcio` is group `video` mode `0660` and `groups` includes `video`. A one-off `sudo vcgencmd get_throttled` is only a manual check. `nomad_health` runs unprivileged.
    - **Symptom.** Apt cannot find `ros-lyrical-ros-base`.
    - **Cause.** The Resolute ROS source deb did not install, or the mirror has not published that package.
    - **Fix.** Read the "ROS apt source" lines the script prints. Compare with the [Lyrical documentation](https://docs.ros.org/en/lyrical/). Do not point apt at a Jazzy noble list.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 3.3 passed</label></p>

### 3.4 colcon build { #step-3-build .nomad-step data-stage="3" data-step="build" }

Build the five NOMAD packages (`nomad_description`, `nomad_ld19_driver`, `nomad_motor_driver`, `nomad_dashboard`, and `nomad_bringup`). The motor tests do not need ROS and can run on the laptop. On the Pi, the colcon build is the gate. Source the underlay before `rosdep` and `colcon`.

```bash
cd ~/nomad/ros2_ws
source /opt/ros/lyrical/setup.bash
rosdep update
rosdep install --from-paths src --ignore-src -y
colcon build --symlink-install
source install/setup.bash
colcon list
colcon test --event-handlers console_direct+ --python-testing pytest
colcon test-result --verbose
```

!!! success "Expected result"

    `colcon list` shows `nomad_description`, `nomad_ld19_driver`, `nomad_motor_driver`, `nomad_dashboard`, and `nomad_bringup`. The build exits 0. `colcon test-result --verbose` reports 0 failures. A skipped ament linter on a Pi that lacks those packages is recorded; it is not a substitute for a failed test.

??? failure "If this fails…"

    - **Symptom.** `colcon: command not found`.
    - **Cause.** `ros-dev-tools` is missing, or the shell is not the login that ran the script.
    - **Fix.** Re-run `scripts/setup-pi5.sh`. Open a new SSH session.
    - **Symptom.** `package 'nomad_description' not found` later, after a build that looked fine.
    - **Cause.** The workspace `install/setup.bash` was not sourced after the underlay.
    - **Fix.** Source `/opt/ros/lyrical/setup.bash`, then `~/nomad/ros2_ws/install/setup.bash`, in that order.
    - **Symptom.** `rosdep` cannot resolve `slam_toolbox` or `xacro`.
    - **Cause.** The setup script did not finish, or `rosdep update` was never run.
    - **Fix.** Re-run `scripts/setup-pi5.sh`. Then `rosdep install` again. The script already ran `rosdep update` as the login user.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 3.4 passed</label></p>

### 3.5 Static TF { #step-3-frames .nomad-step data-stage="3" data-step="frames" }

In one SSH session start the description. In a second session, with the workspace sourced, write the TF PDF.

```bash
source /opt/ros/lyrical/setup.bash
source ~/nomad/ros2_ws/install/setup.bash
ros2 launch nomad_description description.launch.py laser_yaw:=0.0
```

If Stage 1 recorded a non-zero `laser_yaw`, pass that value instead of `0.0`.

```bash
source /opt/ros/lyrical/setup.bash
source ~/nomad/ros2_ws/install/setup.bash
ros2 run tf2_tools view_frames
```

!!! success "Expected result"

    `frames.pdf` shows `base_footprint` → `base_link` → `laser_frame`, published by `robot_state_publisher`. The metres are the xacro placeholders until Stage 1's measurements replace them. `map` and `odom` are absent. That absence is correct. This stage does not fake an identity odom.

??? failure "If this fails…"

    - **Symptom.** `view_frames` waits and the PDF is empty.
    - **Cause.** The launch is not running, or the second shell did not source the workspace.
    - **Fix.** Confirm `ros2 node list` shows `robot_state_publisher`. Source both setup files. Run `view_frames` again.
    - **Symptom.** `xacro` is not found and the launch dies.
    - **Cause.** `ros-lyrical-xacro` is missing.
    - **Fix.** Re-run `scripts/setup-pi5.sh`. It installs `xacro` and `robot_state_publisher`.
    - **Symptom.** A frame named `imu_link` appears.
    - **Cause.** The commented IMU block in the xacro was uncommented.
    - **Fix.** Comment it again. There is no IMU in Phase 1. An EKF that expects one does not belong in this bring-up.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Step 3.5 passed</label></p>

### 3.6 Stage gate { #step-3-gate .nomad-step .nomad-step--gate data-stage="3" data-step="gate" }

ROS is on the Pi. GPIO has not been claimed. The lidar node has not been started.

!!! success "Expected result"

    A fresh SSH session prints `lyrical` for `ROS_DISTRO`, the five packages are built, and `view_frames` shows the three static frames. The pack has not turned a motor.

??? failure "If this fails…"

    - **Symptom.** You sourced a Jazzy underlay out of habit and `ROS_DISTRO` flipped.
    - **Cause.** Another distro is on the machine.
    - **Fix.** This image should have one distro. Remove the extra source line from `~/.bashrc`. The only line this stage adds is Lyrical.

<p class="nomad-pass"><label><input type="checkbox" autocomplete="off"> Stage 3 gate passed</label></p>

## Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| `ROS_DISTRO` empty | New login skipped, or bashrc line missing | `source /opt/ros/lyrical/setup.bash`. Confirm the bashrc line exists once. |
| `groups` lacks `dialout`, `gpio`, or `video` | Session started before `usermod` | Log out and SSH in again. |
| `vcgencmd` cannot open `/dev/vcio` | udev rule missing, or not in `video` | Re-run setup, new login. One-off `sudo vcgencmd` is a manual check only. |
| `view_frames` empty | Description launch not running, or workspace not sourced | `ros2 node list` must show `robot_state_publisher`. |
| Setup script exits on codename | Image is not Resolute | Reflash Stage 0. Do not bypass the check. |

<div class="nomad-stage-nav">
  <a href="../stage-2/">Stage 2 — Power gate</a>
  <a href="../stage-4/">Stage 4 — LD19</a>
</div>
