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


"""Strict schema for incoming dashboard WebSocket messages."""

from __future__ import annotations

import json
import math
from typing import Any

from nomad_dashboard.auth import MAX_FRAME_BYTES

UNAUTH_TYPES = frozenset({'pair', 'auth'})
AUTH_TYPES = frozenset({'claim', 'release_drive', 'hold', 'heartbeat', 'stop', 'estop'})

_HOLD_FIELDS = frozenset({'type', 'linear_x', 'angular_z', 'speed_cap'})
_PAIR_FIELDS = frozenset({'type', 'code', 'device_name'})
_AUTH_FIELDS = frozenset({'type', 'credential'})
_ESTOP_FIELDS = frozenset({'type', 'engage'})
_EMPTY_FIELDS = frozenset({'type'})


class ProtocolError(ValueError):
    """Incoming frame failed the schema."""


def _finite_number(value: object, name: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ProtocolError(f'{name} must be a number')
    number = float(value)
    if not math.isfinite(number):
        raise ProtocolError(f'{name} must be finite')
    if number < low or number > high:
        raise ProtocolError(f'{name} is out of range')
    return number


def parse_client_message(raw: str | bytes, *, authenticated: bool) -> dict[str, Any]:
    """
    Parse one client frame.

    Unknown types, unknown fields, wrong types, and out-of-range numbers fail.
    Unauthenticated sockets may send only ``pair`` or ``auth``.
    """
    if isinstance(raw, bytes):
        if len(raw) > MAX_FRAME_BYTES:
            raise ProtocolError('frame too large')
        try:
            text = raw.decode('utf-8')
        except UnicodeDecodeError as exc:
            raise ProtocolError('frame must be utf-8') from exc
    else:
        text = raw
        if len(text.encode('utf-8')) > MAX_FRAME_BYTES:
            raise ProtocolError('frame too large')
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProtocolError('invalid json') from exc
    if not isinstance(payload, dict):
        raise ProtocolError('expected object')
    kind = payload.get('type')
    if not isinstance(kind, str):
        raise ProtocolError('type must be a string')
    allowed = AUTH_TYPES if authenticated else UNAUTH_TYPES
    if kind not in allowed:
        raise ProtocolError('unknown message type')
    if kind == 'pair':
        _reject_unknown(payload, _PAIR_FIELDS)
        code = payload.get('code')
        if not isinstance(code, str) or not code.strip():
            raise ProtocolError('code must be a string')
        name = payload.get('device_name', 'unnamed')
        if not isinstance(name, str):
            raise ProtocolError('device_name must be a string')
        return {'type': 'pair', 'code': code, 'device_name': name}
    if kind == 'auth':
        _reject_unknown(payload, _AUTH_FIELDS)
        credential = payload.get('credential')
        if not isinstance(credential, str) or not credential:
            raise ProtocolError('credential must be a string')
        return {'type': 'auth', 'credential': credential}
    if kind == 'hold':
        _reject_unknown(payload, _HOLD_FIELDS)
        return {
            'type': 'hold',
            'linear_x': _finite_number(payload.get('linear_x'), 'linear_x', -1.0, 1.0),
            'angular_z': _finite_number(payload.get('angular_z'), 'angular_z', -1.0, 1.0),
            'speed_cap': _finite_number(payload.get('speed_cap'), 'speed_cap', 0.0, 1.0),
        }
    if kind == 'estop':
        _reject_unknown(payload, _ESTOP_FIELDS)
        engage = payload.get('engage', True)
        if not isinstance(engage, bool):
            raise ProtocolError('engage must be a boolean')
        return {'type': 'estop', 'engage': engage}
    _reject_unknown(payload, _EMPTY_FIELDS)
    return {'type': kind}


def _reject_unknown(payload: dict[str, Any], allowed: frozenset[str]) -> None:
    extra = set(payload) - allowed
    if extra:
        raise ProtocolError('unknown fields')
    missing = allowed - set(payload)
    # ``device_name`` and ``engage`` have defaults. Every other field is required.
    optional = {'device_name', 'engage'}
    missing -= optional
    if missing:
        raise ProtocolError('missing fields')
