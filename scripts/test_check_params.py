#!/usr/bin/env python3
"""Unit tests for scripts/check_params.py."""

from __future__ import annotations

from pathlib import Path
import shutil
import sys
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_params  # noqa: E402

CONFIG = ROOT / 'ros2_ws' / 'src' / 'nomad_bringup' / 'config'


def _copy_config(tmp: Path) -> Path:
    dest = tmp / 'config'
    shutil.copytree(CONFIG, dest)
    return dest


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding='utf-8')


class TestCheckParams(unittest.TestCase):
    """Valid configs, unknown keys, frame mismatches, and unsafe overrides."""

    def test_repo_configs_are_valid(self) -> None:
        paths = sorted(CONFIG.glob('*.yaml'))
        issues = check_params.check_paths(paths, cross_file=True)
        self.assertEqual(issues, [])

    def test_cli_accepts_repo_configs(self) -> None:
        self.assertEqual(
            check_params.main([str(path) for path in sorted(CONFIG.glob('*.yaml'))]), 0
        )

    def test_rejects_non_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / 'motor_driver.yaml'
            _write(path, '- just a list\n')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('mapping' in issue.reason for issue in issues))

    def test_rejects_missing_ros_parameters(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / 'motor_driver.yaml'
            _write(path, 'nomad_motor_driver:\n  dry_run: true\n')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('ros__parameters' in issue.reason for issue in issues))

    def test_rejects_unknown_motor_key(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'motor_driver.yaml'
            text = path.read_text(encoding='utf-8')
            path.write_text(text + '    max_duty_cylce: 0.50\n', encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('max_duty_cylce' in issue.reason for issue in issues))

    def test_rejects_wrong_motor_type(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'motor_driver.yaml'
            text = path.read_text(encoding='utf-8').replace(
                'dry_run: true',
                'dry_run: "true"',
            )
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('dry_run must be bool' in issue.reason for issue in issues))

    def test_rejects_unknown_ld19_key(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'ld19.yaml'
            text = path.read_text(encoding='utf-8')
            path.write_text(text + '    frame_idd: laser_frame\n', encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('frame_idd' in issue.reason for issue in issues))

    def test_rejects_unknown_slam_key(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'slam_toolbox.yaml'
            text = path.read_text(encoding='utf-8')
            path.write_text(text + '    base_fram: base_footprint\n', encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('base_fram' in issue.reason for issue in issues))

    def test_rejects_frame_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'slam_toolbox.yaml'
            text = path.read_text(encoding='utf-8').replace(
                'base_frame: base_footprint',
                'base_frame: base_link',
            )
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths(sorted(config.glob('*.yaml')), cross_file=True)
            self.assertTrue(any('base_frame' in issue.reason for issue in issues))

    def test_rejects_scan_topic_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'ld19.yaml'
            text = path.read_text(encoding='utf-8').replace(
                'topic_name: scan',
                'topic_name: laser',
            )
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths(sorted(config.glob('*.yaml')), cross_file=True)
            self.assertTrue(any('/scan' in issue.reason for issue in issues))

    def test_rejects_dry_run_false(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'motor_driver.yaml'
            text = path.read_text(encoding='utf-8').replace('dry_run: true', 'dry_run: false')
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('dry_run must be true' in issue.reason for issue in issues))

    def test_rejects_duty_above_hard_cap(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'motor_driver.yaml'
            text = path.read_text(encoding='utf-8').replace(
                'max_duty_cycle: 0.50',
                'max_duty_cycle: 0.80',
            )
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('max_duty_cycle' in issue.reason for issue in issues))

    def test_rejects_slew_above_hard_cap(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'motor_driver.yaml'
            text = path.read_text(encoding='utf-8').replace(
                'max_duty_delta_per_sec: 0.50',
                'max_duty_delta_per_sec: 1.50',
            )
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('max_duty_delta_per_sec' in issue.reason for issue in issues))

    def test_rejects_watchdog_above_hard_cap(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'motor_driver.yaml'
            text = path.read_text(encoding='utf-8').replace(
                'cmd_vel_timeout_sec: 0.5',
                'cmd_vel_timeout_sec: 1.5',
            )
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('cmd_vel_timeout_sec' in issue.reason for issue in issues))

    def test_rejects_pwm_hz_above_rp1_bound(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'motor_driver.yaml'
            text = path.read_text(encoding='utf-8').replace('pwm_hz: 20000', 'pwm_hz: 25000')
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('pwm_hz' in issue.reason for issue in issues))

    def test_rejects_invalid_pwm_channel(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'motor_driver.yaml'
            text = path.read_text(encoding='utf-8').replace('pwm_m1a: -1', 'pwm_m1a: 9')
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('pwm_m1a' in issue.reason for issue in issues))

    def test_rejects_partial_pwm_assignment(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'motor_driver.yaml'
            text = path.read_text(encoding='utf-8').replace('pwm_m1a: -1', 'pwm_m1a: 0')
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('all unset' in issue.reason for issue in issues))

    def test_rejects_scan_bins_drift(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'ld19.yaml'
            text = path.read_text(encoding='utf-8').replace('scan_bins: 450', 'scan_bins: 360')
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertTrue(any('scan_bins must be 450' in issue.reason for issue in issues))

    def test_rejects_missing_ld19_declared_keys(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'ld19.yaml'
            text = path.read_text(encoding='utf-8').replace('    serial_timeout_ms: 1000\n', '')
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            missing = 'missing required parameter serial_timeout_ms'
            self.assertTrue(any(missing in issue.reason for issue in issues))

    def test_accepts_complete_unique_pwm_assignment(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _copy_config(Path(raw))
            path = config / 'motor_driver.yaml'
            text = path.read_text(encoding='utf-8')
            text = text.replace('pwm_m1a: -1', 'pwm_m1a: 0')
            text = text.replace('pwm_m1b: -1', 'pwm_m1b: 1')
            text = text.replace('pwm_m2a: -1', 'pwm_m2a: 2')
            text = text.replace('pwm_m2b: -1', 'pwm_m2b: 3')
            path.write_text(text, encoding='utf-8')
            issues = check_params.check_paths([path], cross_file=False)
            self.assertEqual(issues, [])


if __name__ == '__main__':
    unittest.main()
