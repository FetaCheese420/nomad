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

"""Driver lock, heartbeat and disconnect zeroing, clamping, and rate limits."""

from __future__ import annotations

import math

from nomad_dashboard.safety import (
    clamp_speed_cap,
    clamp_unit,
    DEFAULT_SPEED_CAP,
    HEARTBEAT_TIMEOUT_SEC,
    MAX_NORMALIZED_CMD,
    RATE_LIMIT_PER_SEC,
    TeleopGuard,
)
import pytest


def _drive(guard: TeleopGuard, client: str = 'mac') -> None:
    guard.add_client(client)
    ok, _reason = guard.claim(client)
    assert ok


class TestDriverLock:
    """Only one client may drive. Others stay observers."""

    def test_second_claim_is_rejected(self) -> None:
        guard = TeleopGuard()
        _drive(guard, 'mac')
        guard.add_client('phone')
        ok, reason = guard.claim('phone')
        assert ok is False
        assert 'another driver' in reason
        assert guard.role_for('mac') == 'driver'
        assert guard.role_for('phone') == 'observer'

    def test_observer_hold_is_ignored(self) -> None:
        guard = TeleopGuard()
        _drive(guard, 'mac')
        guard.add_client('phone')
        guard.set_hold('phone', 1.0, 0.0, 1.0, now=1.0)
        tick = guard.tick(1.0)
        assert tick.publish is False

    def test_release_lets_the_other_client_claim(self) -> None:
        guard = TeleopGuard()
        _drive(guard, 'mac')
        guard.add_client('phone')
        guard.release_drive('mac')
        ok, _reason = guard.claim('phone')
        assert ok is True
        assert guard.role_for('phone') == 'driver'


class TestHeartbeatAndDisconnect:
    """Missed heartbeat, disconnect, and released hold publish zero then go silent."""

    def test_missed_heartbeat_publishes_zero(self) -> None:
        guard = TeleopGuard()
        _drive(guard)
        guard.set_hold('mac', 0.4, 0.0, 1.0, now=1.0)
        moving = guard.tick(1.05)
        assert moving.publish is True
        stale = guard.tick(1.0 + HEARTBEAT_TIMEOUT_SEC + 0.01)
        assert stale.publish is True
        assert stale.linear_x == pytest.approx(0.0)
        assert stale.angular_z == pytest.approx(0.0)
        idle = guard.tick(1.0 + HEARTBEAT_TIMEOUT_SEC + 0.10)
        assert idle.publish is False

    def test_disconnect_of_driver_publishes_zero(self) -> None:
        guard = TeleopGuard()
        _drive(guard)
        guard.set_hold('mac', 0.5, 0.1, 1.0, now=2.0)
        guard.tick(2.05)
        guard.remove_client('mac')
        tick = guard.tick(2.06)
        assert tick.publish is True
        assert tick.linear_x == pytest.approx(0.0)
        assert tick.angular_z == pytest.approx(0.0)
        assert guard.driver_id is None

    def test_stop_hold_publishes_zero_immediately(self) -> None:
        guard = TeleopGuard()
        _drive(guard)
        guard.set_hold('mac', 0.3, 0.0, 1.0, now=3.0)
        guard.tick(3.05)
        guard.stop_hold('mac')
        tick = guard.tick(3.06)
        assert tick.publish is True
        assert tick.linear_x == pytest.approx(0.0)


class TestClampAndRateLimit:
    """Commands stay inside the speed cap and the driver normalized limit."""

    def test_clamp_respects_speed_cap_and_hard_limit(self) -> None:
        assert clamp_unit(0.9, 0.35) == pytest.approx(0.35)
        assert clamp_unit(-2.0, 1.0) == pytest.approx(-1.0)
        assert clamp_unit(math.nan, 1.0) == pytest.approx(0.0)
        assert clamp_speed_cap(4.0) == pytest.approx(MAX_NORMALIZED_CMD)
        assert clamp_speed_cap(-1.0) == pytest.approx(0.0)

    def test_hold_cannot_exceed_speed_cap(self) -> None:
        guard = TeleopGuard()
        _drive(guard)
        guard.set_hold('mac', 1.0, -1.0, DEFAULT_SPEED_CAP, now=4.0)
        now = 4.0
        tick = guard.tick(now)
        assert tick.publish is True
        for _ in range(20):
            now += 0.05
            guard.heartbeat('mac', now)
            tick = guard.tick(now)
        assert abs(tick.linear_x) <= DEFAULT_SPEED_CAP + 1e-9
        assert abs(tick.angular_z) <= DEFAULT_SPEED_CAP + 1e-9
        assert abs(tick.linear_x) == pytest.approx(DEFAULT_SPEED_CAP)
        assert abs(tick.angular_z) == pytest.approx(DEFAULT_SPEED_CAP)

    def test_rehold_after_idle_does_not_skip_rate_limit(self) -> None:
        guard = TeleopGuard()
        _drive(guard)
        guard.set_hold('mac', 1.0, 0.0, 1.0, now=7.0)
        guard.tick(7.0)
        guard.heartbeat('mac', 7.05)
        guard.tick(7.05)
        guard.stop_hold('mac')
        guard.tick(7.06)
        guard.set_hold('mac', 1.0, 0.0, 1.0, now=8.50)
        first = guard.tick(8.50)
        assert first.linear_x == pytest.approx(0.0)
        guard.heartbeat('mac', 8.55)
        stepped = guard.tick(8.55)
        assert stepped.linear_x == pytest.approx(RATE_LIMIT_PER_SEC * 0.05)
        assert stepped.linear_x < 1.0

    def test_rate_limit_prevents_a_step_to_full_command(self) -> None:
        guard = TeleopGuard()
        _drive(guard)
        guard.set_hold('mac', 1.0, 0.0, 1.0, now=5.0)
        first = guard.tick(5.0)
        assert first.linear_x == pytest.approx(0.0)
        stepped = guard.tick(5.05)
        assert stepped.linear_x == pytest.approx(RATE_LIMIT_PER_SEC * 0.05)
        assert stepped.linear_x < 1.0

    def test_non_finite_hold_fails_closed(self) -> None:
        guard = TeleopGuard()
        _drive(guard)
        guard.set_hold('mac', 0.4, 0.0, 1.0, now=6.0)
        guard.tick(6.05)
        guard.set_hold('mac', math.nan, 0.0, 1.0, now=6.10)
        tick = guard.tick(6.11)
        assert tick.publish is True
        assert tick.linear_x == pytest.approx(0.0)
