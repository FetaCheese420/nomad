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

"""Round-trip the compact /scan binary payload."""

from __future__ import annotations

import math

from nomad_dashboard.scan_codec import decode_scan, encode_scan, HEADER_SIZE
import pytest


def test_encode_decode_round_trip_preserves_450_bins() -> None:
    ranges = [0.5 + (index * 0.001) for index in range(450)]
    payload = encode_scan(
        ranges,
        angle_min=-math.pi,
        angle_increment=(2.0 * math.pi) / 450.0,
        range_min=0.02,
        range_max=12.0,
    )
    assert payload[:4] == b'NSCN'
    assert len(payload) == HEADER_SIZE + (450 * 4)
    decoded = decode_scan(payload)
    assert decoded['range_min'] == pytest.approx(0.02)
    assert decoded['range_max'] == pytest.approx(12.0)
    assert len(decoded['ranges']) == 450
    assert decoded['ranges'][225] == pytest.approx(ranges[225], rel=1e-6)


def test_non_finite_ranges_become_nan() -> None:
    payload = encode_scan(
        [math.nan, math.inf, 1.25],
        angle_min=-math.pi,
        angle_increment=0.1,
        range_min=0.02,
        range_max=12.0,
    )
    decoded = decode_scan(payload)
    assert math.isnan(decoded['ranges'][0])
    assert math.isnan(decoded['ranges'][1])
    assert decoded['ranges'][2] == pytest.approx(1.25)
