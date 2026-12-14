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


"""Skid-steer mixing and MDD3A duty shaping, with no ROS or GPIO imports."""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class PinPair:
    """Duties for one MDD3A channel. Each value is in ``[0, max_duty_cycle]``."""

    a: float
    b: float


@dataclass(frozen=True)
class DriveOutput:
    """Pin duties for the left (M1) and right (M2) channels."""

    left: PinPair
    right: PinPair


def mix_skid(linear_x: float, angular_z: float) -> tuple[float, float]:
    """
    Return left and right commands in ``[-1, 1]``.

    Positive ``angular_z`` is counterclockwise: the left track slows and the
    right track speeds up. If either side would leave ``[-1, 1]``, both sides
    are scaled by the same factor. Track width is unmeasured, so this is not
    calibrated inverse kinematics.
    """
    left = linear_x - angular_z
    right = linear_x + angular_z
    peak = max(abs(left), abs(right))
    if peak > 1.0:
        left /= peak
        right /= peak
    return left, right


def map_mdd3a(signed_duty: float) -> PinPair:
    """
    Map a signed duty to the two MDD3A inputs of one channel.

    Positive command drives ``(duty, 0)`` on ``(MxA, MxB)``. Negative drives
    ``(0, duty)``. Zero drives ``(0, 0)``, which is the datasheet brake state.
    """
    if signed_duty > 0.0:
        return PinPair(signed_duty, 0.0)
    if signed_duty < 0.0:
        return PinPair(0.0, -signed_duty)
    return PinPair(0.0, 0.0)


def _slew(current: float, target: float, max_delta: float) -> float:
    if max_delta <= 0.0:
        return current
    delta = target - current
    if delta > max_delta:
        return current + max_delta
    if delta < -max_delta:
        return current - max_delta
    return target


def _clamp(value: float, limit: float) -> float:
    if value > limit:
        return limit
    if value < -limit:
        return -limit
    return value


class DriveController:
    """
    Shape ``cmd_vel`` into MDD3A pin duties.

    ``max_duty_cycle`` defaults to 0.50 so a 3S pack (11.1 V nominal, 12.6 V
    full) averages near the 6 V motor rating. The PWM pulses are still pack
    voltage. A stale command forces both channels to 0. Fresh commands slew
    at ``max_duty_delta_per_sec``.
    """

    def __init__(
        self,
        max_duty_cycle: float = 0.50,
        max_duty_delta_per_sec: float = 0.50,
        cmd_vel_timeout_sec: float = 0.5,
        invert_left: bool = False,
        invert_right: bool = False,
    ) -> None:
        if not math.isfinite(max_duty_cycle) or not 0.0 < max_duty_cycle <= 1.0:
            raise ValueError('max_duty_cycle must be in (0, 1]')
        if not math.isfinite(max_duty_delta_per_sec) or max_duty_delta_per_sec < 0.0:
            raise ValueError('max_duty_delta_per_sec must be >= 0')
        if not math.isfinite(cmd_vel_timeout_sec) or cmd_vel_timeout_sec < 0.0:
            raise ValueError('cmd_vel_timeout_sec must be >= 0')
        self.max_duty_cycle = float(max_duty_cycle)
        self.max_duty_delta_per_sec = float(max_duty_delta_per_sec)
        self.cmd_vel_timeout_sec = float(cmd_vel_timeout_sec)
        self.invert_left = bool(invert_left)
        self.invert_right = bool(invert_right)
        self._target_left = 0.0
        self._target_right = 0.0
        self._out_left = 0.0
        self._out_right = 0.0
        self._last_cmd_time: float | None = None
        self._last_step_time: float | None = None

    def set_command(self, linear_x: float, angular_z: float, now: float) -> None:
        """Store a command. Non-finite values are ignored and do not refresh the watchdog."""
        if not (math.isfinite(linear_x) and math.isfinite(angular_z) and math.isfinite(now)):
            return
        left, right = mix_skid(linear_x, angular_z)
        if self.invert_left:
            left = -left
        if self.invert_right:
            right = -right
        self._target_left = left * self.max_duty_cycle
        self._target_right = right * self.max_duty_cycle
        self._last_cmd_time = now

    def step(self, now: float) -> DriveOutput:
        """Advance the ramp and the watchdog. ``now`` is seconds on a monotonic clock."""
        if not math.isfinite(now):
            self._force_stop()
            return self._pins()

        if self._last_step_time is None:
            dt = 0.0
        else:
            dt = now - self._last_step_time
            if dt < 0.0:
                dt = 0.0
        self._last_step_time = now

        if self._stale(now):
            self._force_stop()
        else:
            max_delta = self.max_duty_delta_per_sec * dt
            self._out_left = _clamp(
                _slew(self._out_left, self._target_left, max_delta),
                self.max_duty_cycle,
            )
            self._out_right = _clamp(
                _slew(self._out_right, self._target_right, max_delta),
                self.max_duty_cycle,
            )
        return self._pins()

    def _stale(self, now: float) -> bool:
        if self._last_cmd_time is None:
            return True
        return (now - self._last_cmd_time) >= self.cmd_vel_timeout_sec

    def _force_stop(self) -> None:
        self._target_left = 0.0
        self._target_right = 0.0
        self._out_left = 0.0
        self._out_right = 0.0

    def _pins(self) -> DriveOutput:
        return DriveOutput(map_mdd3a(self._out_left), map_mdd3a(self._out_right))
