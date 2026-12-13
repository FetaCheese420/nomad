# NOMAD

Navigation & Odometry Mobile Autonomous Demonstrator. Tracked mobile base for exercising ROS 2 localization and navigation on real hardware: a Raspberry Pi 5 (4 GB), one LD19 360° DToF lidar, a DFRobot Devastator chassis, and a Seeed Studio MAKER MDD3A dual-channel motor driver.

Owner: [FetaCheese420](https://github.com/FetaCheese420)

Target stack: Ubuntu 24.04, ROS 2 Jazzy, `slam_toolbox`, Nav2.

**TBD** means this build has not measured or assigned the value. Vendor and datasheet figures are labeled as such. They are not measurements of the received parts. The only mass treated as given is the LD19 at 47 g.

## Build status

As of 2026-12-13. Nothing has been powered.

| Area | State |
| --- | --- |
| Mechanical | Chassis not received. Mounts not designed. |
| Compute | Pi 5 not received. OS not installed. |
| Sensing | LD19 on hand since 2026-12-12. Not powered. Adapter connector not identified. |
| Actuation | MDD3A shipped 2026-12-11. Not received. GPIO map not assigned. |
| Power | Phase 1 / Phase 2 plan written. Motor-rail voltage is an open item. |
| Software | Stack selected. No ROS workspace in this repo yet. |

## Sections

- [Architecture](architecture/index.md) — block diagram, verified BOM, power and mass budgets
- [Power and wiring](hardware/power-wiring.md) — Phase 1 vs Phase 2, common ground, pre-power-on checklist
- [Pinout and interfaces](hardware/pinout-interfaces.md) — LD19 interface, MDD3A inputs, Pi pins TBD
- [Mounts and CAD](hardware/mounts-cad.md) — PLA mounts, fan-case clearance, glTF preview template
- [Bring-up](bringup/index.md) — Ubuntu 24.04, Jazzy, lidar bench check, motor smoke test
- [Software](software/index.md) — planned node graph and TF tree
- [Build log](build-log/index.md) — dated record

Published docs: <https://fetacheese420.github.io/nomad/>
