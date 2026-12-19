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

"""
SIL smoke test for dry-run bringup, a synthetic LD19 bag, and motor limits.

No physical ``/dev/ld19`` UART exists in CI, so the launch sets
``use_lidar:=false`` and ``ros2 bag play`` feeds ``/scan`` (``nomad_ld19_driver``
is built and unit-tested separately in the ``ros`` job). The assertions below
are the bringup boundary: the scan is received on ``/scan``,
``base_footprint`` → ``base_link`` → ``laser_frame`` resolves, and ``cmd_vel``
produces ``/nomad_motor_driver/duty`` that is nonzero, capped, slew-limited,
and cleared by the watchdog.
"""

from __future__ import annotations

import math
import os
import time
import unittest

from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import Twist
from launch import LaunchDescription
from launch.actions import ExecuteProcess, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_testing.actions import ReadyToTest
import pytest
import rclpy
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Float32MultiArray
from tf2_ros import Buffer, TransformListener

_SCAN_QOS = QoSProfile(
    reliability=ReliabilityPolicy.BEST_EFFORT,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=20,
)
_DUTY_TOPIC = '/nomad_motor_driver/duty'
_DUTY_CAP = 0.50
_SLEW_PER_SEC = 0.50
_WATCHDOG_SEC = 0.5
_WATCHDOG_TOLERANCE_SEC = 0.5
_SCAN_RATE_MIN_HZ = 5.0
_SCAN_RATE_MAX_HZ = 15.0
_POINTS = 450

_ScanSample = tuple[float, LaserScan]
_DutySample = tuple[float, list[float]]


def _spin_until(node: Node, predicate, timeout_sec: float) -> bool:
    """Spin until ``predicate`` is true or ``timeout_sec`` elapses."""
    deadline = time.monotonic() + timeout_sec
    while True:
        if predicate():
            return True
        remaining = deadline - time.monotonic()
        if remaining <= 0.0:
            return False
        rclpy.spin_once(node, timeout_sec=min(0.1, remaining))


def _stamp_sec(msg: LaserScan) -> float:
    """Return the scan header stamp in seconds."""
    return float(msg.header.stamp.sec) + float(msg.header.stamp.nanosec) * 1e-9


def _clean_scan_window(samples: list[_ScanSample]) -> tuple[int, int] | None:
    """Return a run of scans whose stamps step at 10 Hz, ignoring the loop seam."""
    if len(samples) < 8:
        return None
    start = 0
    best: tuple[int, int] | None = None

    def consider(end: int) -> None:
        nonlocal best
        if end - start >= 8 and (best is None or end - start > best[1] - best[0]):
            best = (start, end)

    for index in range(1, len(samples)):
        delta = _stamp_sec(samples[index][1]) - _stamp_sec(samples[index - 1][1])
        if 0.09 <= delta <= 0.11:
            continue
        consider(index)
        start = index
    consider(len(samples))
    return best


def _scan_problem(msg: LaserScan) -> str | None:
    """Return a reason the scan is not an LD19-like message."""
    if msg.header.frame_id != 'laser_frame':
        return f'frame_id {msg.header.frame_id!r}, expected laser_frame'
    if abs(msg.range_min - 0.02) > 1e-6 or abs(msg.range_max - 12.0) > 1e-6:
        return f'range window {msg.range_min}..{msg.range_max}, expected 0.02..12'
    if len(msg.ranges) != _POINTS:
        return f'{len(msg.ranges)} points, expected {_POINTS}'
    for value in msg.ranges:
        if value < msg.range_min or value > msg.range_max:
            return f'range {value} outside {msg.range_min}..{msg.range_max}'
    return None


def _peak(sample: _DutySample) -> float:
    """Return the largest pin duty in one sample."""
    return max(sample[1]) if sample[1] else 0.0


@pytest.mark.launch_test
def generate_test_description():
    """Start dry-run bringup and loop the synthetic LD19 bag."""
    share = get_package_share_directory('nomad_bringup')
    bag = os.path.join(share, 'bags', 'ld19_synth')
    if not os.path.isdir(bag):
        raise RuntimeError(f'missing synthetic LD19 bag: {bag}')
    bringup = os.path.join(share, 'launch', 'bringup.launch.py')
    return LaunchDescription(
        [
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(bringup),
                launch_arguments={
                    'dry_run': 'true',
                    'use_lidar': 'false',
                    'use_slam': 'false',
                }.items(),
            ),
            ExecuteProcess(
                cmd=[
                    'ros2',
                    'bag',
                    'play',
                    bag,
                    '--loop',
                    '--disable-keyboard-controls',
                    '--progress-bar-update-rate',
                    '0',
                    '--rate',
                    '1.0',
                ],
                name='ld19_bag',
                output='screen',
            ),
            ReadyToTest(),
        ]
    )


class TestBringupSil(unittest.TestCase):
    """Observe /scan, TF, and ~/duty while bringup is up."""

    node: Node
    scans: list[_ScanSample]
    duties: list[_DutySample]

    @classmethod
    def setUpClass(cls) -> None:
        """Create the probe node before any test method runs."""
        rclpy.init()
        cls.node = rclpy.create_node('sil_probe')
        cls.scans = []
        cls.duties = []

        def on_scan(msg: LaserScan) -> None:
            cls.scans.append((time.monotonic(), msg))

        def on_duty(msg: Float32MultiArray) -> None:
            cls.duties.append((time.monotonic(), [float(value) for value in msg.data]))

        cls.node.create_subscription(LaserScan, '/scan', on_scan, _SCAN_QOS)
        cls.node.create_subscription(Float32MultiArray, _DUTY_TOPIC, on_duty, 50)

    @classmethod
    def tearDownClass(cls) -> None:
        """Destroy the probe node."""
        cls.node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

    def test_scan_is_received_near_10_hz(self) -> None:
        """Require /scan at the bringup boundary near 10 Hz."""
        found = _spin_until(
            self.node,
            lambda: _clean_scan_window(self.scans) is not None,
            25.0,
        )
        self.assertTrue(
            found,
            f'/scan did not yield 8 consecutive ~10 Hz stamps in 25s '
            f'({len(self.scans)} messages). The bag must be received on /scan.',
        )
        window_at = _clean_scan_window(self.scans)
        assert window_at is not None
        start, end = window_at
        window = self.scans[start:end]
        for _, msg in window:
            problem = _scan_problem(msg)
            self.assertIsNone(problem, f'/scan rejected: {problem}')
        span = window[-1][0] - window[0][0]
        self.assertGreater(span, 0.0, 'scan receive window has zero duration')
        rate = (len(window) - 1) / span
        self.assertGreaterEqual(
            rate,
            _SCAN_RATE_MIN_HZ,
            f'/scan receive rate {rate:.2f} Hz is below {_SCAN_RATE_MIN_HZ:.0f} Hz',
        )
        self.assertLessEqual(
            rate,
            _SCAN_RATE_MAX_HZ,
            f'/scan receive rate {rate:.2f} Hz is above {_SCAN_RATE_MAX_HZ:.0f} Hz',
        )

    def test_tf_chain_resolves(self) -> None:
        """Require base_footprint, base_link, and laser_frame to connect."""
        buffer = Buffer()
        # Keep the listener alive for the whole test. A local that flake8
        # treats as unused can be collected before the static TF arrives.
        self.tf_listener = TransformListener(buffer, self.node, spin_thread=False)
        hops = (
            ('base_footprint', 'base_link'),
            ('base_link', 'laser_frame'),
            ('base_footprint', 'laser_frame'),
        )

        def ready() -> bool:
            stamp = rclpy.time.Time()
            return all(buffer.can_transform(parent, child, stamp) for parent, child in hops)

        self.assertTrue(
            _spin_until(self.node, ready, 20.0),
            'TF base_footprint -> base_link -> laser_frame did not resolve in 20s',
        )
        for parent, child in hops:
            transform = buffer.lookup_transform(parent, child, rclpy.time.Time())
            translation = transform.transform.translation
            for axis, value in (
                ('x', translation.x),
                ('y', translation.y),
                ('z', translation.z),
            ):
                self.assertTrue(
                    math.isfinite(value),
                    f'{parent} -> {child} {axis} is not finite',
                )

    def test_duty_cap_slew_and_watchdog(self, proc_output) -> None:
        """Require a capped, slewed duty that zeros after cmd_vel stops."""
        logged = proc_output.waitFor('dry_run=True', timeout=20, stream='stderr')
        if not logged:
            logged = proc_output.waitFor('dry_run=True', timeout=2, stream='stdout')
        self.assertTrue(
            logged,
            'nomad_motor_driver did not log dry_run=True. '
            'Bringup must stay in dry-run and must not open GPIO.',
        )
        alive = _spin_until(self.node, lambda: len(self.duties) > 0, 20.0)
        self.assertTrue(alive, f'no messages on {_DUTY_TOPIC} within 20s')

        send = {'on': False}
        cmd = self.node.create_publisher(Twist, '/cmd_vel', 10)

        def publish_cmd() -> None:
            if not send['on']:
                return
            msg = Twist()
            msg.linear.x = 1.0
            cmd.publish(msg)

        timer = self.node.create_timer(0.05, publish_cmd)
        send['on'] = True
        publish_cmd()
        t0 = time.monotonic()
        problems: list[str] = []

        def after() -> list[_DutySample]:
            return [sample for sample in self.duties if sample[0] >= t0]

        def early_ready() -> bool:
            return any(0.15 <= sample[0] - t0 <= 0.45 for sample in after())

        if not _spin_until(self.node, early_ready, 8.0):
            problems.append(
                'slew limit not observed: no ~/duty sample between 0.15s and 0.45s '
                'after cmd_vel started'
            )
        else:
            early = min(
                (sample for sample in after() if 0.15 <= sample[0] - t0 <= 0.45),
                key=lambda sample: abs((sample[0] - t0) - 0.25),
            )
            early_dt = early[0] - t0
            early_peak = _peak(early)
            # 0.50 duty/s at 0.25 s is about 0.125. A broken slew jumps to the cap.
            if early_peak > 0.35:
                problems.append(
                    f'slew limit missed: duty {early_peak:.3f} at {early_dt:.2f}s '
                    f'(max {_SLEW_PER_SEC:.2f}/s would be about '
                    f'{_SLEW_PER_SEC * early_dt:.3f}, cap is {_DUTY_CAP:.2f})'
                )

        def ramp_done() -> bool:
            samples = after()
            if not samples:
                return False
            peak = max(_peak(sample) for sample in samples)
            # Stop as soon as a sample clears the cap. Otherwise keep commanding
            # past one second so a raised cap, which is still slewing, is visible.
            if peak > _DUTY_CAP + 1e-3:
                return True
            elapsed = time.monotonic() - t0
            if elapsed >= 1.3 and peak >= 0.45:
                return True
            return elapsed >= 4.0

        _spin_until(self.node, ramp_done, 5.0)
        samples = after()
        if not samples:
            problems.append(f'no {_DUTY_TOPIC} samples after cmd_vel')
        else:
            peak = max(_peak(sample) for sample in samples)
            if peak > _DUTY_CAP + 1e-3:
                problems.append(f'duty cap missed: peak duty {peak:.3f} exceeds {_DUTY_CAP:.2f}')
            elif peak < 0.40:
                problems.append(
                    f'duty never ramped: peak {peak:.3f} after a full cmd_vel '
                    f'(expected about {_DUTY_CAP:.2f} under the {_DUTY_CAP:.2f} cap)'
                )
            else:
                top = max(samples, key=_peak)[1]
                if len(top) != 4:
                    problems.append(f'~/duty has {len(top)} values, expected 4')
                elif top[1] > 0.05 or top[3] > 0.05 or top[0] < 0.2 or top[2] < 0.2:
                    problems.append(
                        'forward cmd_vel did not map onto pin A only: '
                        f'L({top[0]:.3f},{top[1]:.3f}) R({top[2]:.3f},{top[3]:.3f})'
                    )

        send['on'] = False
        timer.cancel()
        t_stop = time.monotonic()
        limit = _WATCHDOG_SEC + _WATCHDOG_TOLERANCE_SEC

        def zeroed() -> bool:
            recent = [sample for sample in self.duties if sample[0] >= t_stop]
            return bool(recent) and _peak(recent[-1]) <= 1e-3

        stopped = _spin_until(self.node, zeroed, limit)
        if not stopped:
            recent = [sample for sample in self.duties if sample[0] >= t_stop]
            last = _peak(recent[-1]) if recent else float('nan')
            age = (recent[-1][0] - t_stop) if recent else limit
            problems.append(
                f'watchdog missed: duty {last:.3f} still nonzero {age:.2f}s after '
                f'cmd_vel stopped (limit {_WATCHDOG_SEC:.1f}s + '
                f'{_WATCHDOG_TOLERANCE_SEC:.1f}s tolerance)'
            )
        self.assertFalse(problems, '\n'.join(problems))
