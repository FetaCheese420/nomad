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


"""Mixing, 50% duty cap, ramp, watchdog, and MDD3A pin mapping."""

import math

from nomad_motor_driver.controller import (
    DriveController,
    DriveOutput,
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
    """Skid mix sign and scale."""

    def test_forward_and_reverse(self) -> None:
        assert mix_skid(0.4, 0.0) == pytest.approx((0.0, 0.0))
        assert mix_skid(-0.4, 0.0) == pytest.approx((-0.4, -0.4))

    def test_positive_yaw_is_counterclockwise(self) -> None:
        assert mix_skid(0.0, 1.0) == pytest.approx((-1.0, 1.0))
        assert mix_skid(0.0, -1.0) == pytest.approx((1.0, -1.0))

    def test_scales_both_sides_when_the_mix_exceeds_one(self) -> None:
        assert mix_skid(1.0, 1.0) == pytest.approx((0.0, 1.0))
        assert mix_skid(2.0, 0.0) == pytest.approx((1.0, 1.0))

    def test_small_command_is_preserved(self) -> None:
        assert mix_skid(0.2, -0.1) == pytest.approx((0.3, 0.1))


class TestDutyCap:
    """50 percent duty cap on a 3S pack."""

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

    def test_custom_cap(self) -> None:
        out = _reach(1.0, 0.0, max_duty_cycle=0.25)
        assert out.left.a == pytest.approx(0.25)
        assert out.right.a == pytest.approx(0.25)

    def test_rejects_limits_outside_range(self) -> None:
        with pytest.raises(ValueError):
            DriveController(max_duty_cycle=0.0)
        with pytest.raises(ValueError):
            DriveController(max_duty_cycle=1.01)
        with pytest.raises(ValueError):
            DriveController(max_duty_delta_per_sec=-0.1)
        with pytest.raises(ValueError):
            DriveController(cmd_vel_timeout_sec=-0.1)


class TestRamp:
    """Duty slew limit."""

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


class TestWatchdog:
    """Command timeout forces both channels to zero."""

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

    def test_non_finite_command_does_not_refresh_the_watchdog(self) -> None:
        ctrl = DriveController(max_duty_delta_per_sec=100.0, cmd_vel_timeout_sec=0.5)
        ctrl.set_command(1.0, 0.0, 0.0)
        ctrl.step(0.0)
        assert ctrl.step(0.4).left.a == pytest.approx(0.5)
        ctrl.set_command(math.nan, 0.0, 0.4)
        assert ctrl.step(0.5) == _STOPPED


class TestMdd3aMapping:
    """Signed duty to the two MDD3A inputs."""

    def test_sign_selects_the_pin(self) -> None:
        assert map_mdd3a(0.4) == PinPair(0.4, 0.0)
        assert map_mdd3a(-0.4) == PinPair(0.0, 0.4)
        assert map_mdd3a(0.0) == PinPair(0.0, 0.0)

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
