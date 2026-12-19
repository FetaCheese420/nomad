# NOMAD

Navigation & Odometry Mobile Autonomous Demonstrator. Tracked mobile base for exercising ROS 2 localization and navigation on real hardware: a Raspberry Pi 5 (4 GB), one LD19 360° DToF lidar, a DFRobot Devastator chassis, and a Seeed Studio MAKER MDD3A dual-channel motor driver.

Owner: [FetaCheese420](https://github.com/FetaCheese420)

Target stack: Ubuntu 26.04 LTS (Resolute), ROS 2 Lyrical Luth (LTS until May 2031), `slam_toolbox`, Nav2.

**TBD** means this build has not measured or assigned the value. Vendor and datasheet figures are labeled as such. They are not measurements of the received parts. The only mass treated as given is the LD19 at 47 g.

## Build status

Current summary — see the [build log](build-log/index.md) for the dated bench record and measurements.

| Area | State |
| --- | --- |
| Mechanical | Chassis and Armor Fan Case assembly not yet recorded in the build log. Mounts not designed. |
| Compute | Pi 5 received; Ubuntu Server 26.04.1 LTS (Resolute) flashed and Stage 0 bench bring-up run on the Anker 737 (see [2026-12-17](build-log/index.md#2026-12-17)). |
| Sensing | LD19 on hand since 2026-12-12. Not yet powered. CP2102 USB-UART adapter not yet confirmed with `lsusb`. |
| Actuation | MDD3A not yet powered or wired. RP1 4-channel hardware PWM pins assigned in docs (GPIOs 12, 13, 18, 19); `motor_driver.yaml` channel indices stay `-1` until Stage 5 continuity checks. |
| Power | Anker 737 boots the Pi 5 (600 mA USB peripheral cap active). 3S motor pack not yet connected; Phase 1 uses a 50% PWM duty cap, slew ramp, and 0.5 s watchdog. A motor regulator is still unselected. |
| Software | `ros2_ws/src` packages implemented and tested in CI for ROS 2 Lyrical (`nomad_motor_driver` targets 20 kHz RP1 sysfs PWM). `scripts/setup-pi5.sh` has not been run on the Pi yet. |

## Sections

- [Runbook](runbook/index.md) — ordered commissioning stages, pass criteria, and browser-local progress
- [Architecture](architecture/index.md) — block diagram, verified BOM, power and mass budgets
- [Power and wiring](hardware/power-wiring.md) — Phase 1 vs Phase 2, common ground, pre-power-on checklist
- [Pinout and interfaces](hardware/pinout-interfaces.md) — LD19 USB-UART interface, MDD3A RP1 PWM pinout
- [Mounts and CAD](hardware/mounts-cad.md) — PLA mounts, fan-case clearance, glTF preview template
- [Bring-up](bringup/index.md) — Ubuntu 26.04, Lyrical, lidar bench check, motor smoke test
- [Software](software/index.md) — planned node graph and TF tree
- [Build log](build-log/index.md) — dated record

Published docs: <https://fetacheese420.github.io/nomad/>
