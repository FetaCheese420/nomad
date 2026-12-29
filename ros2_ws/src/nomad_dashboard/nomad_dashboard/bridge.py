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


"""Fixed topic allowlist, token compare, and dashboard E-STOP authorization."""

from __future__ import annotations

import hmac

SCAN_TOPIC = '/scan'
DIAGNOSTICS_TOPIC = '/diagnostics'
DUTY_TOPIC = '/nomad_motor_driver/duty'
CMD_VEL_TOPIC = '/cmd_vel'
ESTOP_SERVICE = '/nomad_motor_driver/estop'
TF_TOPIC = '/tf'
TF_STATIC_TOPIC = '/tf_static'
ALLOWED_TOPICS = frozenset({SCAN_TOPIC, DIAGNOSTICS_TOPIC, DUTY_TOPIC, TF_TOPIC, TF_STATIC_TOPIC})


def diag_level(value: object) -> int:
    """Normalize a DiagnosticStatus level. ROS 2 Python may expose uint8 as bytes."""
    if isinstance(value, (bytes, bytearray)):
        if not value:
            return 0
        return int(value[0])
    if isinstance(value, bool):
        return 3
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return 3
    return 3


def authorize_estop(client_id: str, driver_id: str | None, engage: bool) -> tuple[bool, str]:
    """
    Allow any authenticated client to engage E-STOP. Only the active driver may release.

    A driver disconnect clears ``driver_id`` and does not release the motor latch.
    """
    if engage:
        return True, 'engage allowed'
    if driver_id is None:
        return False, 'release requires an active driver'
    if client_id != driver_id:
        return False, 'only the active driver may release E-STOP'
    return True, 'release allowed'


def tokens_match(expected: str, provided: str) -> bool:
    """Constant-time compare. Empty expected token never matches."""
    if not expected or not provided:
        return False
    expected_bytes = expected.encode('utf-8')
    provided_bytes = provided.encode('utf-8')
    if len(expected_bytes) != len(provided_bytes):
        return False
    return hmac.compare_digest(expected_bytes, provided_bytes)
