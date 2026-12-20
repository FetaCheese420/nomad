# ADR-001 — 3S LiPo and a hard 50% PWM cap

## Status

Accepted for Phase 1.

## Context

The ROB0128 motors are 6 V rated and 2–7.5 V operating. The MDD3A accepts 4–16 V on VB. The packs on hand are 3S LiPo (11.1 V nominal, 12.6 V full). A dedicated 6 V buck on the motor rail would keep the terminals inside the motor rating. That regulator is unselected. Phase 1 still needs a bench rule that can be enforced in software and CI before any buck exists.

## Decision

Connect the 3S pack to the MDD3A through a 5–7.5 A fuse. Cap PWM at 50% in the controller, the sysfs backend, YAML, and `check_params.py`. Add a 0.50 duty/s slew and a 0.5 s `cmd_vel` watchdog. Do not raise the cap unless `allow_full_duty_for_6v_rail` is true, and keep that flag false in Phase 1 YAML.

Average voltage at 50% is about 5.6 V nominal and about 6.3 V full. The pulses are still pack voltage. The MDD3A test buttons bypass the cap and stay unused.

## Consequences

- Software can hold the average near the motor rating without waiting on a buck part number.
- Peak pulse voltage remains 3S. Stall current at pack voltage is unmeasured.
- A later 6 V rail can set the opt-in flag after the terminals are metered inside 2–7.5 V.
- Residual PWM latch after `SIGKILL` is unchanged. See [SAF-001](../architecture/safety-case.md) and the pinout fail-safe note.
