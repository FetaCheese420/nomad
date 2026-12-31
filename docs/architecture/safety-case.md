# Safety case

Phase 1 invariants for the tracked base. Numbers below are the software and bench rules already in the repo. They are not a certified safety case and they are not a substitute for the pack fuse.

Related: [Power and wiring](../hardware/power-wiring.md), [Software](../software/index.md), [Runbook](../runbook/index.md), [ADR-001](../adr/001-motor-rail.md).

!!! warning "Residual risk"

    RP1 hardware PWM keeps driving the last duty after `SIGKILL`, an OOM kill, or a kernel hang. Software stop on `SIGINT` / `SIGTERM` does not cover that path. Keep the chassis bench-tethered with the pack fuse in reach until a hardware watchdog or a regulated 6 V motor rail exists.

## Requirements

| ID | Requirement |
| --- | --- |
| SAF-001 | PWM duty is hard-capped at 50% in `DriveController`, `SysfsPwmBackend`, `motor_driver.yaml`, and `check_params.py`. Raising the cap needs `allow_full_duty_for_6v_rail: true`, which Phase 1 YAML forbids. |
| SAF-002 | Duty slews at most 0.50 duty/s. `MotorNode` rejects `max_duty_delta_per_sec > 0.50` at startup. Stop to the cap takes one second. |
| SAF-003 | If `/cmd_vel` is older than 0.5 s, both channels go to `(0, 0)` immediately. `MotorNode` rejects `cmd_vel_timeout_sec > 0.5` at startup. The subscription keeps depth 1 so a stall cannot replay a queue of stale twists. |
| SAF-004 | `dry_run` defaults to true in the node, launch, and YAML. Live PWM is an explicit opt-in after Stage 5 continuity checks. |
| SAF-005 | `NaN`, `Inf`, and absurd finite twists such as `1e308` fail closed to stop. A non-finite command does not refresh the watchdog. |
| SAF-006 | `SIGINT` / `SIGTERM` / executor shutdown call `release()`: hardware stop first, then zero `~/duty` if ROS is still up. |
| SAF-007 | Live PWM accepts only the 4-channel RP1 header controller (`raspberrypi,rp1-pwm`, `pwm@98000`). The cooling-fan chip and a missing sysfs root fail closed. |
| SAF-008 | Phase 1 Pi power is the Anker 737. USB peripherals stay at the 600 mA cap. Do not set `usb_max_current_enable=1` on that bank. The LD19 draws about 180 mA through the CP2102 adapter. |
| SAF-009 | Motor power is 3S LiPo → 5–7.5 A inline fuse → MDD3A VB. Pi GND ties to MDD3A GND before any PWM wire. MDD3A 5VO stays open. |
| SAF-010 | Motor PWM is 20 kHz RP1 sysfs hardware PWM on GPIOs 12/13/18/19, with 10 kΩ pull-downs to GND. Software PWM and `lgpio` are not used. |
| SAF-011 | `/nomad_motor_driver/estop` (`std_srvs/srv/SetBool`) latches outputs at zero and ignores `/cmd_vel` until an explicit release. Release does not resume the previous twist. |
| SAF-012 | The dashboard allows one driver, hold-to-drive with a 0.30 s heartbeat, and zeros `/cmd_vel` on timeout, disconnect, hidden tab, or released hold. Any paired client may engage E-STOP. Only the active driver may release it. A driver disconnect leaves the latch engaged until a new driver takes the seat. The 0.5 s motor watchdog remains the backstop. LAN or Tailscale only. |
| SAF-013 | Dashboard access is deny-by-default. Unpaired clients get only the static page. Pairing uses a 120 s single-use code. Each browser gets its own credential, stored hashed on the Pi. The credential is sent in the first WebSocket message, never in a URL or cookie. Origin is allowlisted. Failed auth is rate-limited and locked out per peer. See [Dashboard security](../security.md). ASVS L1 items that apply are marked met, n/a, or deferred on that page. |

## FMEA

| Failure | Effect | Mitigation | Residual |
| --- | --- | --- | --- |
| Pi crash, `SIGKILL`, OOM, kernel hang | RP1 PWM latches the last duty | 10 kΩ pull-downs; fuse in reach; bench tether | Tracks can keep turning until power is removed |
| NTP / wall-clock jump | Watchdog or slew sees a bad `dt` | Control loop uses `STEADY_TIME`. Forward jumps clamp `max_step_dt`. Backward jumps force stop | A hung process still leaves the PWM latch above |
| Stuck teleop key or wedged publisher | Last twist repeats | 0.5 s watchdog zeros outputs. Depth-1 QoS drops older twists | A publisher that keeps sending the stuck command is live motion |
| Motor stall | High current at pack voltage | 50% duty cap; 5–7.5 A fuse; published 6 V stall is not scaled to 3S | Stall current at pack voltage is unmeasured |
| Reverse pack polarity | Driver or pack damage | Stage 2 meters VB+ / VB− at the terminal, not from lead colour | No reverse-polarity MOSFET is fitted |
| USB brownout / Anker 737 sag | Pi reset or USB drop | Stage 0 `throttled=0x0`; 600 mA USB cap; LD19 inside that budget | Pi reset is another abrupt PWM-latch path |
| LiPo under-voltage | Pack damage, sag, unexpected stop | Cell alarm; stop near 3.5 V/cell; fuse is the disconnect | Alarm threshold is TBD until the pack label is read |
| `dry_run:=false` without RP1 sysfs | Node would otherwise pretend hardware exists | Constructor and SIL refuse start | Operator can still pass `dry_run:=false` on the Pi |
| MDD3A test buttons | Full duty, bypasses the 50% cap | Stage 2 / Stage 5 forbid the buttons on a 3S pack | Hardware buttons remain on the board |
| Driver disconnects while E-STOP is latched | An observer could otherwise release, or the latch could clear with the session | The motor latch stays engaged. Dashboard RELEASE requires a new driver to take the seat. A sourced shell on the Pi can still call the ROS service | The rover stays stopped until that explicit release |

## Verification and traceability

| ID | Unit tests | SIL | `check_params.py` | Runbook |
| --- | --- | --- | --- | --- |
| SAF-001 | `test_hard_cap_constant_is_half`, `test_rejects_duty_above_hard_cap_without_explicit_opt_in`, `test_hard_50_percent_duty_cap_enforced_independently` | `test_duty_cap_slew_and_watchdog` | `max_duty_cycle` in `(0, 0.50]`; `allow_full_duty_for_6v_rail` must be false | Stage 2 Path A, Stage 5 |
| SAF-002 | `test_duty_changes_at_the_configured_rate`, `test_first_step_does_not_jump`, `test_rejects_out_of_range_startup_parameters` | pairwise slew in `test_duty_cap_slew_and_watchdog` | `max_duty_delta_per_sec` in `(0, 0.50]` | Stage 5 dry-run ramp |
| SAF-003 | `test_timeout_forces_both_channels_to_zero`, `test_cmd_vel_subscription_keeps_only_the_latest_twist`, `test_rejects_out_of_range_startup_parameters` | duty zeros within 0.65 s after `cmd_vel` stops | `cmd_vel_timeout_sec` in `(0, 0.5]` | Stage 5 gate: kill `/cmd_vel`, outputs zero within 0.5 s |
| SAF-004 | `test_dry_run_false_fails_closed_without_rp1_sysfs` | `test_motor_node_exits_without_rp1_pwm_sysfs` | `dry_run` must be true | Stages 3–5 keep `dry_run:=true` until live PWM |
| SAF-005 | `test_non_finite_inputs_fail_closed_to_zero`, `test_extreme_command_fails_closed_to_stop`, `test_absurd_finite_command_fails_closed_and_recovers` | `test_adversarial_twist_fails_closed_and_recovers` | non-finite YAML numbers rejected | Stage 5 does not publish unbounded twists |
| SAF-006 | `test_main_exits_cleanly_on_sigterm_and_interrupt`, `test_release_stops_backend_and_publishes_zero_duty` | `test_exit_codes` | read-only startup params in the node | Stage 5 power-down: stop `/cmd_vel`, then pull the fuse |
| SAF-007 | `test_auto_detects_rp1_header_chip_ignoring_other_and_fan_chips`, `test_explicit_chip_validation_rejects_mismatched_and_fan_chips` | `test_motor_node_exits_without_rp1_pwm_sysfs` | `pwm_chip`, channel permutation 0..3 | Stage 5 overlay, udev, continuity |
| SAF-008 | — | — | — | Stage 0: Anker 737 banner, `throttled=0x0`, no `usb_max_current_enable=1` |
| SAF-009 | — | — | — | Stage 2 fuse, polarity, common ground, 5VO open |
| SAF-010 | `test_start_sets_20khz_period_after_zeroing_enable_and_duty` | — | `pwm_hz` in `[1, 20000]` | Stage 5 pin mux and 20 kHz period |
| SAF-011 | `test_engage_zeros_duty_and_ignores_cmd_vel`, `test_release_does_not_resume_until_fresh_cmd_vel`, `test_estop_is_visible_in_drive_diagnostics`, `test_estop_release_also_halts_drive`, `test_hold_is_rejected_while_estop_is_latched` | `test_estop_while_holding_stays_stopped_after_release` | — | Dashboard runbook E-STOP |
| SAF-012 | `test_second_claim_is_rejected`, `test_missed_heartbeat_publishes_zero`, `test_disconnect_of_driver_publishes_zero`, `test_clamp_respects_speed_cap_and_hard_limit`, `test_observer_release_is_denied`, `test_driver_release_is_allowed`, `test_latch_survives_driver_disconnect_until_a_new_driver_releases`, `test_observer_release_is_denied_over_websocket`, `test_halt_drive_clears_a_held_command` | `test_estop_while_holding_stays_stopped_after_release` | — | Dashboard runbook deadman and E-STOP |
| SAF-013 | `test_unpaired_client_gets_no_telemetry`, `test_revoked_device_cannot_authenticate`, `test_pairing_code_is_single_use`, `test_expired_pairing_code_is_rejected`, `test_bad_origin_is_rejected`, `test_oversized_frame_closes_or_errors`, `test_malformed_and_unknown_fields_are_rejected`, `test_lockout_after_repeated_failures`, `test_http_security_headers_and_static_page`, `test_passive_observer_is_disconnected_after_revoke`, `test_auth_timeout_counts_toward_lockout`, `test_preauth_socket_cap_returns_429` | `test_passive_observer_is_disconnected_after_revoke` | — | Dashboard runbook pairing, lockout, and Origin checks. ASVS L1 map: [Dashboard security](../security.md#asvs-50-level-1) |

Software evidence lives in `ros2_ws/src/nomad_motor_driver/test/`, `ros2_ws/src/nomad_bringup/sil/`, and `scripts/check_params.py`. Hardware evidence is the runbook gate, not a CI job.
