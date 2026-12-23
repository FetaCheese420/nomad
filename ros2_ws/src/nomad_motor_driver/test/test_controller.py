# Copyright 2026 FetaCheese420
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
# THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.

"""Mixing, 50% duty cap, ramp, watchdog, hardening, and MDD3A pin mapping."""

import math

from nomad_motor_driver.controller import (
    _clamp,
    _slew,
    DriveController,
    DriveOutput,
    HARD_MAX_DUTY_CYCLE,
    map_mdd3a,
    mix_skid,
    PinPair,
)
import pytest

_STOPPED = DriveOutput(PinPair(0.0, 0.0), PinPair(0.0, 0.0))


def _reach(linear_x: float, angular_z: float, **kwargs: object) -> DriveOutput:
    ctrl = DriveController(
        max_duty_delta_per_sec=1.0e6,
        cmd_vel_timeout_sec=10.0,
        **kwargs,
    )
    ctrl.set_command(linear_x, angular_z, 0.0)
    ctrl.step(0.0)
    return ctrl.step(1.0)


class TestMix:
    """Skid mix sign, scaling, and overflow/non-finite hardening."""

    def test_forward_and_reverse(self) -> None:
        assert mix_skid(0.4, 0.0) == pytest.approx((0.4, 0.4))
        assert mix_skid(-0.4, 0.0) == pytest.approx((-0.4, -0.4))

    def test_positive_yaw_is_counterclockwise(self) -> None:
        assert mix_skid(0.0, 1.0) == pytest.approx((-1.0, 1.0))
        assert mix_skid(0.0, -1.0) == pytest.approx((1.0, -1.0))

    def test_scales_both_sides_when_the_mix_exceeds_one(self) -> None:
        assert mix_skid(1.0, 1.0) == pytest.approx((0.0, 1.0))
        assert mix_skid(2.0, 0.0) == pytest.approx((1.0, 1.0))

    def test_small_command_is_preserved(self) -> None:
        assert mix_skid(0.2, -0.1) == pytest.approx((0.3, 0.1))

    def test_large_finite_inputs_do_not_overflow(self) -> None:
        left, right = mix_skid(1.0e308, -1.0e308)
        assert math.isfinite(left) and math.isfinite(right)
        assert (left, right) == pytest.approx((1.0, 0.0))

        left, right = mix_skid(1.0e308, 1.0e308)
        assert math.isfinite(left) and math.isfinite(right)
        assert (left, right) == pytest.approx((0.0, 1.0))

        left, right = mix_skid(-1.0e308, 1.0e308)
        assert math.isfinite(left) and math.isfinite(right)
        assert (left, right) == pytest.approx((-1.0, 0.0))

    @pytest.mark.parametrize(
        ('linear_x', 'angular_z'),
        [
            (math.nan, 0.0),
            (0.0, math.nan),
            (math.inf, 0.0),
            (-math.inf, 0.0),
            (0.0, math.inf),
            (0.0, -math.inf),
            (math.inf, -math.inf),
        ],
    )
    def test_non_finite_inputs_fail_closed_to_zero(
        self,
        linear_x: float,
        angular_z: float,
    ) -> None:
        assert mix_skid(linear_x, angular_z) == (0.0, 0.0)


class TestDutyCap:
    """50 percent hard duty cap on a 3S pack."""

    def test_hard_cap_constant_is_half(self) -> None:
        assert pytest.approx(0.50) == HARD_MAX_DUTY_CYCLE

    def test_default_cap_is_half(self) -> None:
        assert DriveController().max_duty_cycle == pytest.approx(0.50)

    def test_full_command_is_half_duty_on_pin_a(self) -> None:
        out = _reach(1.0, 0.0)
        assert out.left == PinPair(0.5, 0.0)
        assert out.right == PinPair(0.5, 0.0)

    def test_command_above_one_stays_inside_the_cap(self) -> None:
        out = _reach(5.0, 0.0)
        assert out.left.a == pytest.approx(0.5)
        assert out.right.a == pytest.approx(0.5)
        assert out.left.b == 0.0
        assert out.right.b == 0.0

    def test_extreme_command_fails_closed_to_stop(self) -> None:
        ctrl = DriveController(max_duty_delta_per_sec=1.0e6, cmd_vel_timeout_sec=10.0)
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        assert ctrl.step(1.0).left.a == pytest.approx(0.5)
        ctrl.set_command(1.0e308, -1.0e308, 1.1)
        assert ctrl.step(1.1) == _STOPPED

    def test_custom_cap_below_hard_limit(self) -> None:
        out = _reach(1.0, 0.0, max_duty_cycle=0.25)
        assert out.left.a == pytest.approx(0.25)
        assert out.right.a == pytest.approx(0.25)

    def test_rejects_duty_above_hard_cap_without_explicit_opt_in(self) -> None:
        with pytest.raises(ValueError, match='HARD_MAX_DUTY_CYCLE'):
            DriveController(max_duty_cycle=0.51)
        with pytest.raises(ValueError, match='HARD_MAX_DUTY_CYCLE'):
            DriveController(max_duty_cycle=1.0)

    def test_allows_full_duty_only_with_explicit_6v_rail_opt_in(self) -> None:
        out = _reach(
            1.0,
            0.0,
            max_duty_cycle=0.80,
            allow_full_duty_for_6v_rail=True,
        )
        assert out.left == PinPair(0.80, 0.0)
        assert out.right == PinPair(0.80, 0.0)
        with pytest.raises(ValueError):
            DriveController(max_duty_cycle=1.01, allow_full_duty_for_6v_rail=True)

    def test_rejects_limits_outside_range_or_non_finite_or_bool(self) -> None:
        for bad_duty in (0.0, -0.1, 1.01, math.nan, math.inf, -math.inf, True):
            with pytest.raises(ValueError):
                DriveController(max_duty_cycle=bad_duty)
        for bad_slew in (0.0, -0.1, math.nan, math.inf, -math.inf, True):
            with pytest.raises(ValueError):
                DriveController(max_duty_delta_per_sec=bad_slew)
        for bad_timeout in (0.0, -0.1, math.nan, math.inf, -math.inf, True):
            with pytest.raises(ValueError):
                DriveController(cmd_vel_timeout_sec=bad_timeout)
        for bad_dt in (0.0, -0.1, math.nan, math.inf, True):
            with pytest.raises(ValueError):
                DriveController(max_step_dt_sec=bad_dt)
        with pytest.raises(TypeError):
            DriveController(allow_full_duty_for_6v_rail=1)  # type: ignore[arg-type]


class TestRamp:
    """Duty slew limit, zero-crossing reversal, and clock-jump hardening."""

    def test_first_step_does_not_jump(self) -> None:
        ctrl = DriveController(max_duty_delta_per_sec=100.0)
        ctrl.set_command(1.0, 0.0, 0.0)
        assert ctrl.step(0.0).left.a == 0.0

    def test_duty_changes_at_the_configured_rate(self) -> None:
        ctrl = DriveController(
            max_duty_cycle=0.50,
            max_duty_delta_per_sec=0.10,
            cmd_vel_timeout_sec=5.0,
        )
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        assert ctrl.step(1.0).left.a == pytest.approx(0.10)
        assert ctrl.step(2.0).left.a == pytest.approx(0.20)

    def test_ramp_stops_at_the_target(self) -> None:
        ctrl = DriveController(
            max_duty_cycle=0.50,
            max_duty_delta_per_sec=0.10,
            cmd_vel_timeout_sec=20.0,
        )
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        assert ctrl.step(5.0).left.a == pytest.approx(0.50)
        assert ctrl.step(6.0).left.a == pytest.approx(0.50)

    def test_decrease_is_rate_limited(self) -> None:
        ctrl = DriveController(
            max_duty_cycle=0.50,
            max_duty_delta_per_sec=0.10,
            cmd_vel_timeout_sec=20.0,
        )
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        ctrl.step(5.0)
        ctrl.set_command(0.0, 0.0, 5.0)
        assert ctrl.step(6.0).left.a == pytest.approx(0.40)

    def test_sides_ramp_independently(self) -> None:
        ctrl = DriveController(
            max_duty_cycle=0.50,
            max_duty_delta_per_sec=0.10,
            cmd_vel_timeout_sec=5.0,
        )
        ctrl.set_command(0.5, 0.5, 0.0)
        ctrl.step(0.0)
        out = ctrl.step(1.0)
        assert out.left == PinPair(0.0, 0.0)
        assert out.right.a == pytest.approx(0.10)
        assert out.right.b == 0.0

    def test_zero_crossing_reversal_ramps_through_zero(self) -> None:
        ctrl = DriveController(
            max_duty_cycle=0.50,
            max_duty_delta_per_sec=0.50,
            cmd_vel_timeout_sec=1.0,
        )
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        ctrl.set_command(1.0, 0.0, 0.5)
        ctrl.step(0.5)
        ctrl.set_command(1.0, 0.0, 1.0)
        peak_fwd = ctrl.step(1.0)
        assert peak_fwd.left == PinPair(0.5, 0.0)

        # Flip directly to full reverse; ramp takes 1.0 s to 0.0 and 1.0 s to -0.5.
        t = 1.0
        saw_zero = False
        for _ in range(16):
            t += 0.125
            ctrl.set_command(-1.0, 0.0, t)
            out = ctrl.step(t)
            for pair in (out.left, out.right):
                assert pair.a == 0.0 or pair.b == 0.0
            if out.left == PinPair(0.0, 0.0) and out.right == PinPair(0.0, 0.0):
                saw_zero = True
        assert saw_zero
        assert out.left == PinPair(0.0, 0.5)
        assert out.right == PinPair(0.0, 0.5)

    def test_forward_clock_jump_is_clamped_by_max_step_dt(self) -> None:
        ctrl = DriveController(
            max_duty_cycle=0.50,
            max_duty_delta_per_sec=0.50,
            cmd_vel_timeout_sec=0.5,
            max_step_dt_sec=0.1,
        )
        ctrl.step(0.0)
        # Huge forward jump (e.g. pause or clock anomaly) + fresh command must not bypass slew.
        ctrl.set_command(1.0, 0.0, 100.0)
        out = ctrl.step(100.0)
        assert out.left.a == pytest.approx(0.05)
        assert out.right.a == pytest.approx(0.05)

    def test_non_finite_helpers_fail_closed(self) -> None:
        assert _slew(math.nan, 0.5, 0.1) == 0.0
        assert _slew(0.2, math.nan, 0.1) == 0.0
        assert _slew(0.2, 0.5, math.inf) == 0.0
        assert _clamp(math.nan, 0.5) == 0.0
        assert _clamp(math.inf, 0.5) == 0.0
        assert _clamp(0.2, math.nan) == 0.0
        assert _clamp(0.2, -0.5) == 0.0


class TestWatchdog:
    """Command timeout and clock-anomaly fail-closed handling."""

    def test_no_command_stays_stopped(self) -> None:
        assert DriveController().step(10.0) == _STOPPED

    def test_timeout_forces_both_channels_to_zero(self) -> None:
        ctrl = DriveController(
            max_duty_cycle=0.50,
            max_duty_delta_per_sec=0.01,
            cmd_vel_timeout_sec=0.5,
        )
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        moving = ctrl.step(0.4)
        assert moving.left.a == pytest.approx(0.004)
        assert ctrl.step(0.499).left.a > 0.0
        assert ctrl.step(0.5) == _STOPPED

    def test_command_after_timeout_ramps_from_zero(self) -> None:
        ctrl = DriveController(
            max_duty_cycle=0.50,
            max_duty_delta_per_sec=0.10,
            cmd_vel_timeout_sec=0.5,
        )
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        ctrl.step(0.4)
        assert ctrl.step(0.5) == _STOPPED
        ctrl.set_command(1.0, 0.0, 0.5)
        assert ctrl.step(0.6).left.a == pytest.approx(0.01)

    def test_backward_clock_jump_is_treated_as_stale_and_forces_stop(self) -> None:
        ctrl = DriveController(max_duty_delta_per_sec=1.0, cmd_vel_timeout_sec=0.5)
        ctrl.set_command(1.0, 0.0, 10.0)
        ctrl.step(10.0)
        assert ctrl.step(10.2).left.a == pytest.approx(0.2)
        assert ctrl.step(9.9) == _STOPPED

    @pytest.mark.parametrize(
        ('linear_x', 'angular_z', 'now'),
        [
            (math.nan, 0.0, 0.4),
            (0.0, math.nan, 0.4),
            (math.inf, 0.0, 0.4),
            (0.0, -math.inf, 0.4),
            (1.0, 0.0, math.nan),
            (1.0, 0.0, math.inf),
        ],
    )
    def test_non_finite_command_does_not_refresh_watchdog_or_poison_state(
        self,
        linear_x: float,
        angular_z: float,
        now: float,
    ) -> None:
        ctrl = DriveController(max_duty_delta_per_sec=100.0, cmd_vel_timeout_sec=0.5)
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        assert ctrl.step(0.4).left.a == pytest.approx(0.5)
        ctrl.set_command(linear_x, angular_z, now)
        assert ctrl.step(0.4) == _STOPPED
        # Fresh valid command after stop must recover cleanly without NaN state.
        ctrl.set_command(1.0, 0.0, 0.6)
        recovered = ctrl.step(0.7)
        assert recovered.left.a == pytest.approx(0.5)

    def test_absurd_finite_command_fails_closed_and_recovers(self) -> None:
        ctrl = DriveController(max_duty_delta_per_sec=1.0, cmd_vel_timeout_sec=0.5)
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        assert ctrl.step(0.2).left.a == pytest.approx(0.2)
        ctrl.set_command(1.0e308, 0.0, 0.3)
        assert ctrl.step(0.3) == _STOPPED
        ctrl.set_command(1.0, 0.0, 0.4)
        recovered = ctrl.step(0.5)
        # last step was 0.3, so 0.2 s of 1.0 duty/s slew is 0.2, not a jump to 0.5
        assert recovered.left.a == pytest.approx(0.2)
        assert recovered.left.a < 0.5

    @pytest.mark.parametrize('bad_now', [math.nan, math.inf, -math.inf])
    def test_non_finite_step_now_forces_stop_and_recovers(self, bad_now: float) -> None:
        ctrl = DriveController(max_duty_delta_per_sec=1.0, cmd_vel_timeout_sec=0.5)
        ctrl.set_command(1.0, 0.0, 1.0)
        ctrl.step(1.0)
        assert ctrl.step(1.2).left.a == pytest.approx(0.2)
        assert ctrl.step(bad_now) == _STOPPED
        ctrl.set_command(1.0, 0.0, 2.0)
        assert ctrl.step(2.0) == _STOPPED
        assert ctrl.step(2.1).left.a == pytest.approx(0.1)


class TestDriveSnapshot:
    """Read-only watchdog snapshot used by the 1 Hz diagnostics publisher."""

    def test_idle_snapshot_is_not_watchdog_active(self) -> None:
        snap = DriveController().snapshot(1.0)
        assert snap.watchdog_active is False
        assert snap.watchdog_trips == 0
        assert math.isinf(snap.cmd_vel_age_sec)
        assert snap.target_left == 0.0
        assert snap.out_left == 0.0
        assert snap.duty_capped is False

    def test_fresh_command_is_not_watchdog_active(self) -> None:
        ctrl = DriveController(max_duty_delta_per_sec=1.0e6, cmd_vel_timeout_sec=0.5)
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        snap = ctrl.snapshot(0.1)
        assert snap.watchdog_active is False
        assert snap.cmd_vel_age_sec == pytest.approx(0.1)
        assert snap.target_left == pytest.approx(0.5)
        assert snap.duty_capped is True

    def test_stale_nonzero_command_trips_watchdog_once(self) -> None:
        ctrl = DriveController(max_duty_delta_per_sec=1.0e6, cmd_vel_timeout_sec=0.5)
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        ctrl.step(0.5)
        snap = ctrl.snapshot(0.5)
        assert snap.watchdog_active is True
        assert snap.watchdog_trips == 1
        assert snap.out_left == 0.0
        ctrl.step(0.6)
        assert ctrl.snapshot(0.6).watchdog_trips == 1

    def test_zero_command_timeout_stays_idle(self) -> None:
        ctrl = DriveController(cmd_vel_timeout_sec=0.5)
        ctrl.set_command(0.0, 0.0, 0.0)
        ctrl.step(0.0)
        ctrl.step(0.6)
        snap = ctrl.snapshot(0.6)
        assert snap.watchdog_active is False
        assert snap.watchdog_trips == 0

    def test_snapshot_does_not_change_outputs(self) -> None:
        ctrl = DriveController(max_duty_delta_per_sec=0.10, cmd_vel_timeout_sec=5.0)
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        before = ctrl.step(1.0)
        snap = ctrl.snapshot(1.0)
        after = ctrl.snapshot(1.0)
        assert before.left.a == pytest.approx(0.10)
        assert snap.out_left == pytest.approx(after.out_left)
        assert snap.out_left == pytest.approx(0.10)


class TestMdd3aMapping:
    """Signed duty to the two MDD3A inputs."""

    def test_sign_selects_the_pin(self) -> None:
        assert map_mdd3a(0.4) == PinPair(0.4, 0.0)
        assert map_mdd3a(-0.4) == PinPair(0.0, 0.4)
        assert map_mdd3a(0.0) == PinPair(0.0, 0.0)

    def test_non_finite_duty_maps_to_brake(self) -> None:
        assert map_mdd3a(math.nan) == PinPair(0.0, 0.0)
        assert map_mdd3a(math.inf) == PinPair(0.0, 0.0)
        assert map_mdd3a(-math.inf) == PinPair(0.0, 0.0)

    def test_reverse_uses_pin_b_on_both_channels(self) -> None:
        out = _reach(-1.0, 0.0)
        assert out.left == PinPair(0.0, 0.5)
        assert out.right == PinPair(0.0, 0.5)

    def test_positive_yaw_splits_the_channels(self) -> None:
        out = _reach(0.0, 1.0)
        assert out.left == PinPair(0.0, 0.5)
        assert out.right == PinPair(0.5, 0.0)

    def test_pins_are_never_high_together(self) -> None:
        for linear in (-1.0, -0.3, 0.0, 0.3, 1.0):
            for angular in (-1.0, -0.3, 0.0, 0.3, 1.0):
                out = _reach(linear, angular)
                for pins in (out.left, out.right):
                    assert pins.a >= 0.0
                    assert pins.b >= 0.0
                    assert pins.a == 0.0 or pins.b == 0.0
                    assert max(pins.a, pins.b) <= 0.5 + 1e-9

    def test_invert_left_flips_only_that_channel(self) -> None:
        out = _reach(1.0, 0.0, invert_left=True)
        assert out.left == PinPair(0.0, 0.5)
        assert out.right == PinPair(0.5, 0.0)

    def test_invert_right_flips_only_that_channel(self) -> None:
        out = _reach(1.0, 0.0, invert_right=True)
        assert out.left == PinPair(0.5, 0.0)
        assert out.right == PinPair(0.0, 0.5)

    def test_invert_both_flips_both_channels(self) -> None:
        out = _reach(1.0, 0.0, invert_left=True, invert_right=True)
        assert out.left == PinPair(0.0, 0.5)
        assert out.right == PinPair(0.0, 0.5)
