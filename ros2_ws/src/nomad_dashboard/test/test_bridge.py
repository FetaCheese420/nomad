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

"""Allowlist, token, and E-STOP authorization checks for the dashboard bridge."""

from __future__ import annotations

from nomad_dashboard.bridge import ALLOWED_TOPICS, authorize_estop, diag_level, tokens_match
from nomad_dashboard.safety import TeleopGuard


def test_allowlist_is_fixed_and_excludes_cmd_vel() -> None:
    expected = frozenset(
        {
            '/scan',
            '/diagnostics',
            '/nomad_motor_driver/duty',
            '/tf',
            '/tf_static',
        }
    )
    assert expected == ALLOWED_TOPICS
    assert '/cmd_vel' not in ALLOWED_TOPICS


def test_diag_level_accepts_uint8_bytes_and_ints() -> None:
    assert diag_level(0) == 0
    assert diag_level(2) == 2
    assert diag_level(b'\x00') == 0
    assert diag_level(b'\x01') == 1
    assert diag_level(b'') == 0
    assert diag_level('2') == 2
    assert diag_level('nope') == 3


def test_observer_release_is_denied() -> None:
    ok, reason = authorize_estop('phone', 'mac', engage=False)
    assert ok is False
    assert reason == 'only the active driver may release E-STOP'
    engage_ok, _engage_reason = authorize_estop('phone', 'mac', engage=True)
    assert engage_ok is True


def test_driver_release_is_allowed() -> None:
    ok, reason = authorize_estop('mac', 'mac', engage=False)
    assert ok is True
    assert reason == 'release allowed'


def test_latch_survives_driver_disconnect_until_a_new_driver_releases() -> None:
    guard = TeleopGuard()
    guard.add_client('mac')
    guard.add_client('phone')
    claimed, _reason = guard.claim('mac')
    assert claimed is True
    assert authorize_estop('mac', guard.driver_id, engage=True)[0] is True

    guard.remove_client('mac')
    assert guard.driver_id is None
    denied, reason = authorize_estop('phone', guard.driver_id, engage=False)
    assert denied is False
    assert reason == 'release requires an active driver'

    # A reconnecting former driver is an observer until they take the seat again.
    guard.add_client('mac')
    denied, reason = authorize_estop('mac', guard.driver_id, engage=False)
    assert denied is False
    assert reason == 'release requires an active driver'

    claimed, _reason = guard.claim('phone')
    assert claimed is True
    allowed, release_reason = authorize_estop('phone', guard.driver_id, engage=False)
    assert allowed is True
    assert release_reason == 'release allowed'


def test_token_compare_rejects_empty_and_mismatch() -> None:
    assert tokens_match('bench-token', 'bench-token') is True
    assert tokens_match('bench-token', 'other') is False
    assert tokens_match('bench-token', 'short') is False
    assert tokens_match('', 'bench-token') is False
    assert tokens_match('bench-token', '') is False
