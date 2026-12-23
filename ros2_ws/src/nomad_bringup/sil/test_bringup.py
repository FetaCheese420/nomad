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
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import Twist
from launch import LaunchDescription
from launch.actions import ExecuteProcess, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
import launch_testing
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
_SLEW_ABS_TOLERANCE = 0.03
_WATCHDOG_SEC = 0.5
_WATCHDOG_LIMIT_SEC = 0.65
_INACTIVE_EPS = 1e-3
_SCAN_RATE_MIN_HZ = 5.0
_SCAN_RATE_MAX_HZ = 15.0
_POINTS = 450
_RECOVERY_JUMP = 0.20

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
    expected_increment = msg.scan_time / float(len(msg.ranges) - 1)
    if abs(msg.time_increment - expected_increment) > 1e-6:
        return (
            f'time_increment {msg.time_increment}, expected scan_time / '
            f'(len(ranges) - 1) = {expected_increment}'
        )
    for value in msg.ranges:
        # REP-117 empty bins are +inf. Finite ranges must stay inside the window.
        if math.isinf(value) and value > 0.0:
            continue
        if not math.isfinite(value) or value < msg.range_min or value > msg.range_max:
            return f'range {value} outside {msg.range_min}..{msg.range_max}'
    return None


def _peak(sample: _DutySample) -> float:
    """Return the largest pin duty in one sample."""
    return max(sample[1]) if sample[1] else 0.0


def _inactive_channel_problem(values: list[float]) -> str | None:
    """Return a reason an H-bridge pair is driving forward and reverse together."""
    if len(values) != 4:
        return f'~/duty has {len(values)} values, expected 4'
    left_a, left_b, right_a, right_b = values
    if left_a > _INACTIVE_EPS and left_b > _INACTIVE_EPS:
        return f'left channel active on both pins: A={left_a:.3f} B={left_b:.3f}'
    if right_a > _INACTIVE_EPS and right_b > _INACTIVE_EPS:
        return f'right channel active on both pins: A={right_a:.3f} B={right_b:.3f}'
    return None


def _slew_problem(samples: list[_DutySample]) -> str | None:
    """Return a reason consecutive duty samples exceed the slew limit."""
    for previous, current in zip(samples, samples[1:], strict=False):
        dt = current[0] - previous[0]
        if dt <= 0.0:
            continue
        if len(previous[1]) != 4 or len(current[1]) != 4:
            return 'duty sample does not have 4 pin values'
        for index, (before, after) in enumerate(zip(previous[1], current[1], strict=True)):
            rate = abs(after - before) / dt
            # Watchdog zeros immediately; that step is exempt from the slew cap.
            if after <= _INACTIVE_EPS and before > _INACTIVE_EPS and rate > _SLEW_PER_SEC:
                continue
            allowed = _SLEW_PER_SEC + (_SLEW_ABS_TOLERANCE / dt)
            if rate > allowed + 1e-6:
                return (
                    f'pin {index} slewed at {rate:.3f}/s over {dt:.3f}s '
                    f'({before:.3f} -> {after:.3f}), limit {_SLEW_PER_SEC:.2f}/s'
                )
    return None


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
    diagnostics: list[DiagnosticArray]

    @classmethod
    def setUpClass(cls) -> None:
        """Create the probe node before any test method runs."""
        rclpy.init()
        cls.node = rclpy.create_node('sil_probe')
        cls.scans = []
        cls.duties = []
        cls.diagnostics = []

        def on_scan(msg: LaserScan) -> None:
            cls.scans.append((time.monotonic(), msg))

        def on_duty(msg: Float32MultiArray) -> None:
            cls.duties.append((time.monotonic(), [float(value) for value in msg.data]))

        def on_diagnostics(msg: DiagnosticArray) -> None:
            cls.diagnostics.append(msg)

        cls.node.create_subscription(LaserScan, '/scan', on_scan, _SCAN_QOS)
        cls.node.create_subscription(Float32MultiArray, _DUTY_TOPIC, on_duty, 50)
        cls.node.create_subscription(DiagnosticArray, '/diagnostics', on_diagnostics, 10)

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

    def test_diagnostics_publish_from_motor_and_health(self) -> None:
        """Require /diagnostics from the motor driver and nomad_health."""
        found = _spin_until(self.node, lambda: len(self.diagnostics) >= 2, 20.0)
        self.assertTrue(found, f'/diagnostics produced {len(self.diagnostics)} messages in 20s')
        names = {status.name for msg in self.diagnostics for status in msg.status}
        self.assertIn('nomad_motor_driver: drive', names)
        self.assertIn('nomad_health: pi5_host', names)
        self.assertIn('nomad_health: tf', names)
        blob = ' '.join(
            f'{status.name} {status.message} '
            + ' '.join(f'{item.key}={item.value}' for item in status.values)
            for msg in self.diagnostics
            for status in msg.status
        ).lower()
        self.assertNotIn('ssid', blob)
        self.assertNotIn('bssid', blob)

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

        for sample in after():
            inactive = _inactive_channel_problem(sample[1])
            if inactive is not None:
                problems.append(inactive)
                break
        slew = _slew_problem(after())
        if slew is not None:
            problems.append(slew)

        send['on'] = False
        timer.cancel()
        t_stop = time.monotonic()

        def zeroed() -> bool:
            recent = [sample for sample in self.duties if sample[0] >= t_stop]
            return bool(recent) and _peak(recent[-1]) <= 1e-3

        stopped = _spin_until(self.node, zeroed, _WATCHDOG_LIMIT_SEC)
        if not stopped:
            recent = [sample for sample in self.duties if sample[0] >= t_stop]
            last = _peak(recent[-1]) if recent else float('nan')
            age = (recent[-1][0] - t_stop) if recent else _WATCHDOG_LIMIT_SEC
            problems.append(
                f'watchdog missed: duty {last:.3f} still nonzero {age:.2f}s after '
                f'cmd_vel stopped (limit {_WATCHDOG_LIMIT_SEC:.2f}s)'
            )
        else:
            recent = [sample for sample in self.duties if sample[0] >= t_stop]
            zero_at = next(
                (sample[0] for sample in recent if _peak(sample) <= 1e-3),
                None,
            )
            if zero_at is None or (zero_at - t_stop) > _WATCHDOG_LIMIT_SEC:
                problems.append(
                    f'watchdog decay exceeded {_WATCHDOG_LIMIT_SEC:.2f}s '
                    f'(timeout is {_WATCHDOG_SEC:.1f}s)'
                )
        self.assertFalse(problems, '\n'.join(problems))

    def test_adversarial_twist_fails_closed_and_recovers(self) -> None:
        """NaN, Inf, and 1e308 must zero duty; the next valid command slews from 0."""
        alive = _spin_until(self.node, lambda: len(self.duties) > 0, 20.0)
        self.assertTrue(alive, f'no messages on {_DUTY_TOPIC} within 20s')
        cmd = self.node.create_publisher(Twist, '/cmd_vel', 10)

        def publish_linear(value: float) -> None:
            msg = Twist()
            msg.linear.x = value
            cmd.publish(msg)

        send = {'value': 1.0, 'on': True}

        def tick() -> None:
            if send['on']:
                publish_linear(float(send['value']))

        timer = self.node.create_timer(0.05, tick)
        t_drive = time.monotonic()

        def ramped() -> bool:
            recent = [sample for sample in self.duties if sample[0] >= t_drive]
            return bool(recent) and _peak(recent[-1]) >= 0.15

        self.assertTrue(
            _spin_until(self.node, ramped, 4.0),
            'duty did not ramp before adversarial cmds',
        )

        problems: list[str] = []
        for label, value in (('NaN', math.nan), ('Inf', math.inf), ('1e308', 1.0e308)):
            send['value'] = value
            t_bad = time.monotonic()

            def zeroed(start: float = t_bad) -> bool:
                recent = [sample for sample in self.duties if sample[0] >= start]
                return bool(recent) and _peak(recent[-1]) <= 1e-3

            if not _spin_until(self.node, zeroed, 1.0):
                recent = [sample for sample in self.duties if sample[0] >= t_bad]
                last = _peak(recent[-1]) if recent else float('nan')
                problems.append(f'{label} did not fail closed: duty {last:.3f}')
                continue

            send['value'] = 1.0
            t_recover = time.monotonic()

            def recovered(start: float = t_recover) -> bool:
                recent = [sample for sample in self.duties if sample[0] >= start]
                return bool(recent) and _peak(recent[-1]) >= 0.08

            if not _spin_until(self.node, recovered, 3.0):
                problems.append(f'{label} recovery did not ramp a valid command')
                continue
            early = [
                sample for sample in self.duties if t_recover <= sample[0] <= t_recover + 0.20
            ]
            if early and _peak(early[0]) > _RECOVERY_JUMP:
                problems.append(
                    f'{label} recovery jumped to {_peak(early[0]):.3f} instead of slewing from 0'
                )
            for sample in (s for s in self.duties if s[0] >= t_bad):
                inactive = _inactive_channel_problem(sample[1])
                if inactive is not None:
                    problems.append(f'{label}: {inactive}')
                    break

        send['on'] = False
        timer.cancel()
        self.assertFalse(problems, '\n'.join(problems))


@launch_testing.post_shutdown_test()
class TestBringupShutdown(unittest.TestCase):
    """Require a clean process exit after launch_testing stops the graph."""

    def test_exit_codes(self, proc_info) -> None:
        """Accept success or a clean SIGINT shutdown from launch_testing."""
        allowed = {0, -2, 130}
        failures: list[str] = []
        for info in proc_info:
            code = info.returncode
            if code not in allowed:
                failures.append(f'{info.process_name} exited with {code}')
        self.assertFalse(failures, '\n'.join(failures))
