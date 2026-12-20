# ADR-003 — Native `nomad_ld19_driver`

## Status

Accepted for Phase 1.

## Context

The LD19 kit talks 230400 8N1 over a CP2102 USB-UART adapter. Upstream `ldlidar_stl_ros2` is a general driver. This vehicle needs a fixed 450-bin `LaserScan` on `/scan` in `laser_frame`, a `/dev/ld19` symlink, and a ROS 2 Lyrical build that CI can pin. A vendor driver that emits a variable point count would force every consumer, including the SIL bag, to resample.

## Decision

Ship `nomad_ld19_driver` as a native C++17 package in this workspace. Parse LD19 frames, convert housing angles to ROS REP-103, and publish a fixed 450-bin scan from `-pi` to `pi - 2*pi/450`. Do not depend on `ldlidar_stl_ros2`. Keep the udev rule for CP2102 `10c4:ea60` → `/dev/ld19`.

## Consequences

- `/scan` width is a contract: 450 ranges, 10 Hz vendor rate, `laser_frame`.
- Protocol unit tests live in the package. CI does not need a physical UART; SIL replays a synthetic bag.
- Driver maintenance stays in this repo. Upstream LD19 features that this vehicle does not use stay out.
