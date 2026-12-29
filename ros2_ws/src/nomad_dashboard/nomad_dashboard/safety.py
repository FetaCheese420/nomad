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


"""Driver lock, hold-to-drive heartbeat, clamping, and command rate limits."""

from __future__ import annotations

from dataclasses import dataclass
import math

# Client heartbeat while the pad is held. 100 ms is short enough that a frozen
# tab is noticed quickly, and long enough for phone Wi-Fi jitter.
HEARTBEAT_PERIOD_SEC = 0.10
# Pi stops publishing and zeros /cmd_vel after this silence. Two missed
# heartbeats plus jitter, still inside the motor driver's 0.5 s watchdog.
HEARTBEAT_TIMEOUT_SEC = 0.30
# Publish /cmd_vel at 20 Hz while held so the 0.5 s motor watchdog stays fed.
CMD_PUBLISH_PERIOD_SEC = 0.05
# Mixer treats |linear.x| and |angular.z| above 1 as a saturated command.
MAX_NORMALIZED_CMD = 1.0
# Conservative default so the first bench drive is slower than the 50% cap.
DEFAULT_SPEED_CAP = 0.35
# 0 to the normalized cap in 0.25 s. The motor driver still slews duty.
RATE_LIMIT_PER_SEC = 4.0
# A stalled publisher must not skip the ramp by using a huge dt.
MAX_TICK_DT_SEC = 2.0 * CMD_PUBLISH_PERIOD_SEC


def _finite(value: object) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def clamp_unit(value: object, cap: float) -> float:
    """Clamp a command into ``[-cap, cap]``. Non-finite values become 0."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or isinstance(cap, bool)
        or not isinstance(cap, (int, float))
        or not math.isfinite(cap)
        or cap < 0.0
    ):
        return 0.0
    limit = min(float(cap), MAX_NORMALIZED_CMD)
    number = float(value)
    if number > limit:
        return limit
    if number < -limit:
        return -limit
    return number


def clamp_speed_cap(value: object) -> float:
    """Clamp the operator speed cap into ``[0, 1]``. Never exceeds driver limits."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return 0.0
    number = float(value)
    if number < 0.0:
        return 0.0
    if number > MAX_NORMALIZED_CMD:
        return MAX_NORMALIZED_CMD
    return number


def rate_limit(current: float, target: float, max_delta: float) -> float:
    """Move ``current`` toward ``target`` by at most ``max_delta``."""
    if not (_finite(current) and _finite(target) and _finite(max_delta)) or max_delta < 0.0:
        return 0.0
    delta = float(target) - float(current)
    if delta > max_delta:
        return float(current) + max_delta
    if delta < -max_delta:
        return float(current) - max_delta
    return float(target)


@dataclass(frozen=True)
class TeleopTick:
    """One control-cycle command for the dashboard publisher."""

    publish: bool
    linear_x: float
    angular_z: float
    reason: str


class TeleopGuard:
    """
    One active driver, hold-to-drive heartbeat, clamp, and rate limit.

    Observers may connect and watch. Only the driver may hold the pad.
    A missed heartbeat, disconnect, hidden tab, or released hold publishes
    one zero ``/cmd_vel`` and then goes silent so the motor watchdog remains
    the backstop.
    """

    def __init__(self) -> None:
        self._clients: set[str] = set()
        self._driver: str | None = None
        self._holding = False
        self._last_heartbeat: float | None = None
        self._target_linear = 0.0
        self._target_angular = 0.0
        self._out_linear = 0.0
        self._out_angular = 0.0
        self._last_tick: float | None = None
        self._pending_zero = False
        self._speed_cap = DEFAULT_SPEED_CAP

    @property
    def driver_id(self) -> str | None:
        """Return the current driver client id, if any."""
        return self._driver

    def role_for(self, client_id: str) -> str:
        """Return ``driver`` or ``observer`` for a connected client."""
        return 'driver' if self._driver == client_id else 'observer'

    def add_client(self, client_id: str) -> None:
        """Register a websocket client as an observer until it claims drive."""
        self._clients.add(client_id)

    def remove_client(self, client_id: str) -> None:
        """Drop a client. A driving disconnect zeros the command immediately."""
        self._clients.discard(client_id)
        if self._driver == client_id:
            self._stop_hold()
            self._driver = None

    def claim(self, client_id: str) -> tuple[bool, str]:
        """Give drive to ``client_id`` when the seat is free or already theirs."""
        if client_id not in self._clients:
            return False, 'not connected'
        if self._driver is None or self._driver == client_id:
            self._driver = client_id
            return True, 'driver'
        return False, 'another driver is active'

    def release_drive(self, client_id: str) -> None:
        """Leave the driver seat and zero any held command."""
        if self._driver != client_id:
            return
        self._stop_hold()
        self._driver = None

    def heartbeat(self, client_id: str, now: float) -> None:
        """Refresh the hold watchdog. Ignored unless this client is driving."""
        if self._driver != client_id or not _finite(now):
            return
        self._last_heartbeat = float(now)

    def set_hold(
        self,
        client_id: str,
        linear_x: object,
        angular_z: object,
        speed_cap: object,
        now: float,
    ) -> None:
        """Accept a held pad command from the active driver."""
        if self._driver != client_id or not _finite(now):
            return
        if not (_finite(linear_x) and _finite(angular_z)):
            self._stop_hold()
            return
        self._speed_cap = clamp_speed_cap(speed_cap)
        self._target_linear = clamp_unit(linear_x, self._speed_cap)
        self._target_angular = clamp_unit(angular_z, self._speed_cap)
        if not self._holding:
            self._last_tick = None
        self._holding = True
        self._last_heartbeat = float(now)

    def stop_hold(self, client_id: str) -> None:
        """End hold-to-drive for this client and queue an immediate zero."""
        if self._driver != client_id:
            return
        self._stop_hold()

    def tick(self, now: float) -> TeleopTick:
        """Advance rate limiting and return the command to publish, if any."""
        if not _finite(now):
            self._stop_hold()
            return TeleopTick(True, 0.0, 0.0, 'non-finite clock')

        now_sec = float(now)
        if self._holding and self._heartbeat_stale(now_sec):
            self._stop_hold()
            self._pending_zero = False
            self._last_tick = now_sec
            return TeleopTick(True, 0.0, 0.0, 'heartbeat timeout')

        if not self._holding:
            if self._pending_zero:
                self._pending_zero = False
                self._last_tick = now_sec
                return TeleopTick(True, 0.0, 0.0, 'hold ended')
            return TeleopTick(False, 0.0, 0.0, 'idle')

        if self._last_tick is None:
            dt = 0.0
        else:
            dt = now_sec - self._last_tick
            if not math.isfinite(dt) or dt < 0.0:
                dt = 0.0
            elif dt > MAX_TICK_DT_SEC:
                dt = MAX_TICK_DT_SEC
        self._last_tick = now_sec
        max_delta = RATE_LIMIT_PER_SEC * dt
        self._out_linear = rate_limit(self._out_linear, self._target_linear, max_delta)
        self._out_angular = rate_limit(self._out_angular, self._target_angular, max_delta)
        return TeleopTick(True, self._out_linear, self._out_angular, 'holding')

    def _heartbeat_stale(self, now: float) -> bool:
        if self._last_heartbeat is None:
            return True
        elapsed = now - self._last_heartbeat
        if not math.isfinite(elapsed) or elapsed < 0.0:
            return True
        return elapsed > HEARTBEAT_TIMEOUT_SEC

    def _stop_hold(self) -> None:
        was_active = (
            self._holding
            or self._pending_zero
            or self._out_linear != 0.0
            or self._out_angular != 0.0
            or self._target_linear != 0.0
            or self._target_angular != 0.0
        )
        self._holding = False
        self._last_heartbeat = None
        self._target_linear = 0.0
        self._target_angular = 0.0
        self._out_linear = 0.0
        self._out_angular = 0.0
        self._last_tick = None
        if was_active:
            self._pending_zero = True
