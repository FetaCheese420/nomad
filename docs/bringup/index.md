# Bring-up

Nothing in this list has been executed. The Pi, chassis, and MDD3A are not in hand. The LD19 is in hand and has not been powered. Order of operations: image and ROS, then lidar on the bench, then motors with the chassis raised. Power rules are on [Power and wiring](../hardware/power-wiring.md). Pins are on [Pinout and interfaces](../hardware/pinout-interfaces.md).

Ubuntu 24.04 (Noble) is the Jazzy platform. Desktop versus Server is not selected. The ordered Pi has 4 GB. Whether that is enough for a full desktop session, RViz, and Nav2 on the Pi is unmeasured. Running RViz off-board is the likely split, and it is not decided.

## Ubuntu 24.04 and ROS 2 Jazzy

Follow the Jazzy deb install for Ubuntu, not a copied apt recipe: [Ubuntu (deb packages)](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html).

- [ ] Ubuntu 24.04 image written to the Pi 5. Variant (Desktop or Server) recorded.
- [ ] Jazzy installed from the official Ubuntu instructions and present in the shell that will run the stack.
- [ ] `ROS_DISTRO` prints `jazzy`.
- [ ] `ros-jazzy-slam-toolbox`, `ros-jazzy-navigation2`, and `ros-jazzy-nav2-bringup` installed when software bring-up starts. Not before the image exists.
- [ ] Undervoltage / throttling flag read while the Anker 737 is the source. Result recorded. A missing firmware tool is not a pass.
- [ ] Workspace path chosen. This repo does not contain one yet.

```bash
echo "$ROS_DISTRO"
```

## LD19 bench verification

Do this only after the [pre-power-on checklist](../hardware/power-wiring.md#pre-power-on-checklist). PWM must be at GND before 5 V is applied. Device node is **TBD** (`ttyAMA*`, `ttyUSB*`, or `ttyACM*`). Do not guess it.

- [ ] Adapter host connector identified and written into the pinout page.
- [ ] PWM verified at GND with a meter, then 5 V applied.
- [ ] Voltage at P5V inside 4.5–5.5 V.
- [ ] TX idle level is 3.3 V logic, not 5 V.
- [ ] Bytes at 230400 8N1 contain the `0x54` header.
- [ ] Driver package selected (not selected yet). A LaserScan is published.
- [ ] `ros2 topic hz` on that topic recorded. Vendor scan rate is 10 Hz. This unit is unmeasured. Pass criterion is the recorded rate, not an assumed tolerance.
- [ ] `frame_id` is `laser_frame`.
- [ ] One known target distance compared with the scan and written down. Specified range is 0.02–12 m.

Replace `DEVICE` and the topic name. Both are TBD.

```bash
stty -F "$DEVICE" 230400 cs8 -cstopb -parenb raw -echo
dd if="$DEVICE" bs=64 count=4 status=none | od -An -tx1
```

```bash
ros2 topic info "$SCAN_TOPIC"
ros2 topic hz "$SCAN_TOPIC"
ros2 topic echo "$SCAN_TOPIC" --once
```

Expect `sensor_msgs/msg/LaserScan` once a driver exists. Topic name is not reserved.

## MDD3A motor smoke test

Chassis raised. Tracks free. Pack disconnect in reach. Do not run this until the motor-terminal voltage item on the power checklist is signed off. The MDD3A test buttons command **full duty**. They are not a low-speed mode.

- [ ] Chassis raised, both tracks free, disconnect in reach.
- [ ] Motor-terminal voltage measured with the driver powered and both inputs low. Inside 2–7.5 V.
- [ ] Test buttons used one at a time, only after that voltage check.
- [ ] Button-to-track direction written down. Leads may be swapped relative to the datasheet's forward label.
- [ ] Pi PWM applied on one input only, the other input held low, duty well below 100%. This waits on the pinout table being filled in.
- [ ] Opposite direction checked by swapping which input is PWM and which is held low.
- [ ] Both inputs low: motor stops (brake, per the datasheet).
- [ ] The undriven channel stays still.
- [ ] No-load current on the driven channel measured and written down. Value is TBD until this item is done.
- [ ] Connectors and the driver checked by hand after a short run. No temperature limit is set. Stop and record it if either is uncomfortable to touch.
