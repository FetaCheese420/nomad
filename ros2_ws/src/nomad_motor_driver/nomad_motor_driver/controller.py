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


"""Skid-steer mixing and MDD3A duty shaping, with no ROS or hardware imports."""

from __future__ import annotations

from dataclasses import dataclass
import math

# Hard Phase 1 PWM duty ceiling for 6 V motors on a raw 3S LiPo pack (11.1 V
# nominal / 12.6 V full). Only unlockable via allow_full_duty_for_6v_rail=True.
HARD_MAX_DUTY_CYCLE = 0.50
# Twist components larger than this are treated as adversarial, not as a
# saturated command. 1e308 is finite in IEEE-754 float64 and must fail closed.
MAX_CMD_ABS = 1.0e6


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


@dataclass(frozen=True)
class DriveSnapshot:
    """Read-only drive state for the 1 Hz diagnostics publisher."""

    watchdog_active: bool
    watchdog_trips: int
    cmd_vel_age_sec: float
    target_left: float
    target_right: float
    out_left: float
    out_right: float
    duty_capped: bool


def _is_finite_number(value: object) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def mix_skid(linear_x: float, angular_z: float) -> tuple[float, float]:
    """
    Return left and right commands in ``[-1, 1]``.

    Positive ``angular_z`` is counterclockwise: the left track slows and the
    right track speeds up. Inputs larger than 1 in magnitude are normalized
    before mixing so large finite values cannot overflow. If either side still
    exceeds ``[-1, 1]``, both sides are scaled by the same factor. Non-finite
    inputs fail closed to ``(0.0, 0.0)``. Track width is unmeasured, so this is
    not calibrated inverse kinematics.
    """
    if not (_is_finite_number(linear_x) and _is_finite_number(angular_z)):
        return 0.0, 0.0
    lx = float(linear_x)
    az = float(angular_z)
    scale = max(abs(lx), abs(az))
    if scale > 1.0:
        lx /= scale
        az /= scale
    left = lx - az
    right = lx + az
    if not (math.isfinite(left) and math.isfinite(right)):
        return 0.0, 0.0
    peak = max(abs(left), abs(right))
    if peak > 1.0:
        left /= peak
        right /= peak
    if not (math.isfinite(left) and math.isfinite(right)):
        return 0.0, 0.0
    return left, right


def map_mdd3a(signed_duty: float) -> PinPair:
    """
    Map a signed duty to the two MDD3A inputs of one channel.

    Positive command drives ``(duty, 0)`` on ``(MxA, MxB)``. Negative drives
    ``(0, duty)``. Zero or non-finite values drive ``(0, 0)``, which is the
    datasheet brake state.
    """
    if not _is_finite_number(signed_duty):
        return PinPair(0.0, 0.0)
    duty = float(signed_duty)
    if duty > 0.0:
        return PinPair(duty, 0.0)
    if duty < 0.0:
        return PinPair(0.0, -duty)
    return PinPair(0.0, 0.0)


def _slew(current: float, target: float, max_delta: float) -> float:
    if not (math.isfinite(current) and math.isfinite(target) and math.isfinite(max_delta)):
        return 0.0
    if max_delta <= 0.0:
        return current
    delta = target - current
    if not math.isfinite(delta):
        return 0.0
    if delta > max_delta:
        return current + max_delta
    if delta < -max_delta:
        return current - max_delta
    return target


def _clamp(value: float, limit: float) -> float:
    if not (math.isfinite(value) and math.isfinite(limit)) or limit < 0.0:
        return 0.0
    if value > limit:
        return limit
    if value < -limit:
        return -limit
    return value


class DriveController:
    """
    Shape ``cmd_vel`` into MDD3A pin duties.

    ``max_duty_cycle`` defaults to ``HARD_MAX_DUTY_CYCLE`` (0.50) so a 3S pack
    (11.1 V nominal, 12.6 V full) averages near the 6 V motor rating. Raising
    it above 0.50 requires explicit ``allow_full_duty_for_6v_rail=True``. The
    PWM pulses are still pack voltage. A stale command or clock anomaly forces
    both channels to 0. Fresh commands slew at ``max_duty_delta_per_sec``.
    """

    def __init__(
        self,
        max_duty_cycle: float = HARD_MAX_DUTY_CYCLE,
        max_duty_delta_per_sec: float = 0.50,
        cmd_vel_timeout_sec: float = 0.5,
        invert_left: bool = False,
        invert_right: bool = False,
        allow_full_duty_for_6v_rail: bool = False,
        max_step_dt_sec: float | None = None,
    ) -> None:
        if not isinstance(allow_full_duty_for_6v_rail, bool):
            raise TypeError('allow_full_duty_for_6v_rail must be a bool')
        if not isinstance(invert_left, bool):
            raise TypeError('invert_left must be a bool')
        if not isinstance(invert_right, bool):
            raise TypeError('invert_right must be a bool')
        duty_ceiling = 1.0 if allow_full_duty_for_6v_rail else HARD_MAX_DUTY_CYCLE
        if not _is_finite_number(max_duty_cycle) or not 0.0 < float(max_duty_cycle) <= 1.0:
            raise ValueError('max_duty_cycle must be in (0, 1]')
        if float(max_duty_cycle) > duty_ceiling:
            raise ValueError(
                f'max_duty_cycle {max_duty_cycle} exceeds HARD_MAX_DUTY_CYCLE '
                f'({HARD_MAX_DUTY_CYCLE}); set allow_full_duty_for_6v_rail=True '
                'only with a regulated 6 V motor rail'
            )
        if not _is_finite_number(max_duty_delta_per_sec) or float(max_duty_delta_per_sec) <= 0.0:
            raise ValueError('max_duty_delta_per_sec must be > 0 and finite')
        if not _is_finite_number(cmd_vel_timeout_sec) or float(cmd_vel_timeout_sec) <= 0.0:
            raise ValueError('cmd_vel_timeout_sec must be > 0 and finite')
        if max_step_dt_sec is None:
            resolved_max_dt = float(cmd_vel_timeout_sec)
        else:
            if not _is_finite_number(max_step_dt_sec) or float(max_step_dt_sec) <= 0.0:
                raise ValueError('max_step_dt_sec must be > 0 and finite')
            resolved_max_dt = float(max_step_dt_sec)

        self.max_duty_cycle = float(max_duty_cycle)
        self.max_duty_delta_per_sec = float(max_duty_delta_per_sec)
        self.cmd_vel_timeout_sec = float(cmd_vel_timeout_sec)
        self.invert_left = invert_left
        self.invert_right = invert_right
        self.allow_full_duty_for_6v_rail = allow_full_duty_for_6v_rail
        self.max_step_dt_sec = resolved_max_dt
        self._target_left = 0.0
        self._target_right = 0.0
        self._out_left = 0.0
        self._out_right = 0.0
        self._last_cmd_time: float | None = None
        self._last_step_time: float | None = None
        self._last_cmd_nonzero = False
        self._watchdog_active = False
        self._watchdog_trips = 0

    def set_command(self, linear_x: float, angular_z: float, now: float) -> None:
        """Store a command. Non-finite or absurd values fail closed to a stop."""
        if not (
            _is_finite_number(linear_x) and _is_finite_number(angular_z) and _is_finite_number(now)
        ):
            self._force_stop()
            self._last_cmd_nonzero = False
            self._watchdog_active = False
            return
        if abs(float(linear_x)) > MAX_CMD_ABS or abs(float(angular_z)) > MAX_CMD_ABS:
            self._force_stop()
            self._last_cmd_nonzero = False
            self._watchdog_active = False
            return
        left, right = mix_skid(float(linear_x), float(angular_z))
        if self.invert_left:
            left = -left
        if self.invert_right:
            right = -right
        target_left = left * self.max_duty_cycle
        target_right = right * self.max_duty_cycle
        if not (math.isfinite(target_left) and math.isfinite(target_right)):
            return
        self._target_left = target_left
        self._target_right = target_right
        self._last_cmd_time = float(now)
        self._last_cmd_nonzero = target_left != 0.0 or target_right != 0.0
        self._watchdog_active = False

    def stop(self) -> None:
        """Force targets and outputs immediately to zero."""
        self._force_stop()
        self._last_cmd_nonzero = False
        self._watchdog_active = False

    def step(self, now: float) -> DriveOutput:
        """Advance the ramp and the watchdog. ``now`` is seconds on a monotonic clock."""
        if not _is_finite_number(now):
            self._force_stop()
            self._last_step_time = None
            return self._pins()

        now_sec = float(now)
        if self._last_step_time is None:
            dt = 0.0
        else:
            dt = now_sec - self._last_step_time
            if not math.isfinite(dt) or dt < 0.0:
                dt = 0.0
            elif dt > self.max_step_dt_sec:
                dt = self.max_step_dt_sec
        self._last_step_time = now_sec

        if self._stale(now_sec):
            if self._last_cmd_nonzero and not self._watchdog_active:
                self._watchdog_trips += 1
                self._watchdog_active = True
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
        if now < self._last_cmd_time:
            return True
        elapsed = now - self._last_cmd_time
        if not math.isfinite(elapsed):
            return True
        return elapsed >= self.cmd_vel_timeout_sec

    def _force_stop(self) -> None:
        self._target_left = 0.0
        self._target_right = 0.0
        self._out_left = 0.0
        self._out_right = 0.0

    def snapshot(self, now: float) -> DriveSnapshot:
        """Copy drive state without stepping the ramp or touching hardware."""
        if self._last_cmd_time is None or not _is_finite_number(now):
            age = math.inf
        else:
            elapsed = float(now) - self._last_cmd_time
            age = elapsed if math.isfinite(elapsed) and elapsed >= 0.0 else math.inf
        cap = self.max_duty_cycle
        duty_capped = (
            abs(self._target_left) >= cap
            or abs(self._target_right) >= cap
            or abs(self._out_left) >= cap
            or abs(self._out_right) >= cap
        )
        return DriveSnapshot(
            watchdog_active=self._watchdog_active,
            watchdog_trips=self._watchdog_trips,
            cmd_vel_age_sec=age,
            target_left=self._target_left,
            target_right=self._target_right,
            out_left=self._out_left,
            out_right=self._out_right,
            duty_capped=duty_capped,
        )

    def _pins(self) -> DriveOutput:
        return DriveOutput(map_mdd3a(self._out_left), map_mdd3a(self._out_right))
