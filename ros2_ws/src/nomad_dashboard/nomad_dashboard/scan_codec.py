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


"""Compact little-endian binary encoding for ``/scan``."""

from __future__ import annotations

from collections.abc import Sequence
import math
import struct

MAGIC = b'NSCN'
VERSION = 1
HEADER_STRUCT = struct.Struct('<4sBBHffff')
HEADER_SIZE = HEADER_STRUCT.size


def encode_scan(
    ranges: Sequence[float],
    *,
    angle_min: float,
    angle_increment: float,
    range_min: float,
    range_max: float,
) -> bytes:
    """Pack one LaserScan as ``NSCN`` header plus float32 ranges."""
    count = len(ranges)
    if count > 65535:
        raise ValueError(f'scan bin count {count} exceeds uint16')
    packed = tuple(float(value) if math.isfinite(float(value)) else math.nan for value in ranges)
    header = HEADER_STRUCT.pack(
        MAGIC,
        VERSION,
        0,
        count,
        float(angle_min),
        float(angle_increment),
        float(range_min),
        float(range_max),
    )
    body = struct.pack(f'<{count}f', *packed) if count else b''
    return header + body


def decode_scan(payload: bytes) -> dict[str, object]:
    """Unpack a payload produced by :func:`encode_scan`."""
    if len(payload) < HEADER_SIZE:
        raise ValueError('scan payload is shorter than the header')
    magic, version, _reserved, count, angle_min, angle_increment, range_min, range_max = (
        HEADER_STRUCT.unpack_from(payload)
    )
    if magic != MAGIC:
        raise ValueError(f'unexpected scan magic {magic!r}')
    if version != VERSION:
        raise ValueError(f'unsupported scan version {version}')
    expected = HEADER_SIZE + (count * 4)
    if len(payload) != expected:
        raise ValueError(f'scan payload length {len(payload)} != {expected}')
    values = struct.unpack_from(f'<{count}f', payload, HEADER_SIZE) if count else ()
    return {
        'angle_min': angle_min,
        'angle_increment': angle_increment,
        'range_min': range_min,
        'range_max': range_max,
        'ranges': list(values),
    }
