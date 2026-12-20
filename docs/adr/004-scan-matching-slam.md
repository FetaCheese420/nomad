# ADR-004 — Scan-matching SLAM without wheel encoders

## Status

Accepted for Phase 1.

## Context

The ROB0128 kit in this BOM has no wheel encoders, and none were ordered. `slam_toolbox` publishes `map` → `odom` and expects another node to publish `odom` → `base_footprint`. An identity transform would make the map look alive while hiding that the vehicle has no odometry. A later encoder or IMU fit is possible; Phase 1 does not wait on it.

## Decision

Phase 1 odometry is laser scan matching on `/scan`. Do not invent wheel ticks. Do not publish an identity `odom` → `base_footprint`. Leave `use_slam:=false` until a real scan-matching publisher is on the wire. Keep `slam_toolbox` lifecycle-managed for the day that transform exists. No IMU and no EKF in Phase 1.

## Consequences

- Stage 6 cannot pass until `odom` → `base_footprint` is a real laser-odometry transform.
- The matching node is not chosen and is not vendored yet. That remains an open architecture item.
- Nav2 stays unlaunched. Costmaps that need odom wait on the same transform.
- See [Software](../software/index.md#laser-odometry) and the Stage 6 gate.
