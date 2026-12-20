# ADR-002 — RP1 4-channel 20 kHz sysfs PWM

## Status

Accepted for Phase 1.

## Context

The MDD3A needs four independent PWM inputs (M1A, M1B, M2A, M2B) and accepts DC to 20 kHz. The Pi 5 RP1 exposes a 4-channel PWM0 block on GPIOs 12, 13, 18, and 19. `lgpio` / `gpiod` software PWM can bit-bang those pins from userspace. Software PWM jitters under load and dies with the process in a less predictable way. The stock `pwm-2chan` overlay does not mux all four header pins.

## Decision

Drive the MDD3A from RP1 PWM0 through Linux sysfs at 20 kHz (`50,000 ns` period). Package `hardware/overlays/pwm-4chan-pi5.dts`, install it from `scripts/setup-pi5.sh` when the boot overlays directory exists, and grant group `gpio` access with `udev/99-nomad-pwm.rules`. Auto-detect the 4-channel `raspberrypi,rp1-pwm` chip and refuse the cooling-fan controller. Leave channel indices at `-1` until Stage 5 continuity checks. Fit 10 kΩ pull-downs to GND.

## Consequences

- Timing lives in the RP1 PWM block, not in a Python or `lgpio` loop.
- Clean shutdown can disable the channels. `SIGKILL` still latches the last duty in silicon.
- Bring-up depends on the overlay, udev, and the `gpio` group. `dry_run` stays true until those are verified.
- See [ADR-001](001-motor-rail.md) and [SAF-007](../architecture/safety-case.md) / [SAF-010](../architecture/safety-case.md).
