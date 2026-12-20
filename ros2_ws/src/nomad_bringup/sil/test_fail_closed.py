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

"""Fail-closed checks that do not need a running dry-run bringup graph."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import unittest

_ROOT = Path(__file__).resolve().parents[4]
_LAUNCH = _ROOT / 'ros2_ws' / 'src' / 'nomad_bringup' / 'launch' / 'bringup.launch.py'


class TestDryRunFalseFailsClosed(unittest.TestCase):
    """Live PWM must refuse to start when RP1 sysfs hardware is absent."""

    def test_motor_node_exits_without_rp1_pwm_sysfs(self) -> None:
        env = os.environ.copy()
        env['ROS_AUTOMATIC_DISCOVERY_RANGE'] = 'LOCALHOST'
        result = subprocess.run(
            [
                'ros2',
                'run',
                'nomad_motor_driver',
                'nomad_motor_driver',
                '--ros-args',
                '-p',
                'dry_run:=false',
                '-p',
                'pwm_m1a:=0',
                '-p',
                'pwm_m1b:=1',
                '-p',
                'pwm_m2a:=2',
                '-p',
                'pwm_m2b:=3',
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        combined = f'{result.stdout}\n{result.stderr}'
        self.assertNotEqual(
            result.returncode,
            0,
            f'dry_run:=false started even though RP1 PWM sysfs is unavailable:\n{combined}',
        )
        self.assertTrue(
            'PWM' in combined or 'pwm' in combined or 'sysfs' in combined,
            f'dry_run:=false failed without a PWM/sysfs reason:\n{combined}',
        )


class TestPhase1StartupBounds(unittest.TestCase):
    """MotorNode must reject Phase-1 slew and watchdog overrides at startup."""

    def _run_motor(self, *params: str) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env['ROS_AUTOMATIC_DISCOVERY_RANGE'] = 'LOCALHOST'
        return subprocess.run(
            [
                'ros2',
                'run',
                'nomad_motor_driver',
                'nomad_motor_driver',
                '--ros-args',
                '-p',
                'dry_run:=true',
                *params,
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )

    def test_slew_above_phase1_cap_fails_closed(self) -> None:
        result = self._run_motor('-p', 'max_duty_delta_per_sec:=10.0')
        combined = f'{result.stdout}\n{result.stderr}'
        self.assertNotEqual(result.returncode, 0, combined)
        self.assertIn('max_duty_delta_per_sec', combined)

    def test_watchdog_above_phase1_cap_fails_closed(self) -> None:
        result = self._run_motor('-p', 'cmd_vel_timeout_sec:=5.0')
        combined = f'{result.stdout}\n{result.stderr}'
        self.assertNotEqual(result.returncode, 0, combined)
        self.assertIn('cmd_vel_timeout_sec', combined)


class TestSlamLifecycleWiring(unittest.TestCase):
    """Inspect slam_toolbox lifecycle launch wiring without starting the node."""

    def test_bringup_launch_configures_and_activates_slam(self) -> None:
        text = _LAUNCH.read_text(encoding='utf-8')
        required = (
            'LifecycleNode',
            "package='slam_toolbox'",
            "name='slam_toolbox'",
            'IfCondition(use_slam)',
            'OnStateTransition',
            "start_state='configuring'",
            "goal_state='inactive'",
            'TRANSITION_CONFIGURE',
            'TRANSITION_ACTIVATE',
            'use_lifecycle_manager',
        )
        missing = [token for token in required if token not in text]
        self.assertFalse(missing, f'bringup launch is missing slam lifecycle wiring: {missing}')

    def test_slam_package_is_optional_in_this_job(self) -> None:
        """The sil job skips slam_toolbox; the ros job installs it. Both must pass."""
        try:
            import slam_toolbox  # noqa: F401
        except ImportError:
            self.skipTest('slam_toolbox is not installed in this environment')
        text = _LAUNCH.read_text(encoding='utf-8')
        self.assertIn('async_slam_toolbox_node', text)
