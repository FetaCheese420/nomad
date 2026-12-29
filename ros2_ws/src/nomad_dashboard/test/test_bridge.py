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

"""Allowlist and token checks for the dashboard bridge."""

from __future__ import annotations

from nomad_dashboard.bridge import ALLOWED_TOPICS, diag_level, tokens_match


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


def test_token_compare_rejects_empty_and_mismatch() -> None:
    assert tokens_match('bench-token', 'bench-token') is True
    assert tokens_match('bench-token', 'other') is False
    assert tokens_match('bench-token', 'short') is False
    assert tokens_match('', 'bench-token') is False
    assert tokens_match('bench-token', '') is False
