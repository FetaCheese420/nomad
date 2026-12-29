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

"""Incoming WebSocket schema: types, fields, ranges, and size."""

from __future__ import annotations

import json

from nomad_dashboard.auth import MAX_FRAME_BYTES
from nomad_dashboard.protocol import parse_client_message, ProtocolError
import pytest


def test_unauthenticated_socket_rejects_drive_messages() -> None:
    with pytest.raises(ProtocolError, match='unknown message type'):
        parse_client_message(json.dumps({'type': 'claim'}), authenticated=False)


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ProtocolError, match='unknown fields'):
        parse_client_message(
            json.dumps({'type': 'auth', 'credential': 'abc', 'extra': 1}),
            authenticated=False,
        )


def test_hold_rejects_out_of_range_and_non_finite() -> None:
    with pytest.raises(ProtocolError, match='out of range'):
        parse_client_message(
            json.dumps({'type': 'hold', 'linear_x': 1.5, 'angular_z': 0.0, 'speed_cap': 0.3}),
            authenticated=True,
        )
    with pytest.raises(ProtocolError, match='finite'):
        parse_client_message(
            json.dumps(
                {'type': 'hold', 'linear_x': float('nan'), 'angular_z': 0.0, 'speed_cap': 0.3}
            ),
            authenticated=True,
        )


def test_oversized_frame_is_rejected() -> None:
    blob = '{"type":"auth","credential":"' + ('a' * (MAX_FRAME_BYTES + 10)) + '"}'
    with pytest.raises(ProtocolError, match='frame too large'):
        parse_client_message(blob, authenticated=False)


def test_valid_hold_round_trip() -> None:
    parsed = parse_client_message(
        json.dumps({'type': 'hold', 'linear_x': 0.2, 'angular_z': -0.1, 'speed_cap': 0.35}),
        authenticated=True,
    )
    assert parsed['linear_x'] == pytest.approx(0.2)
