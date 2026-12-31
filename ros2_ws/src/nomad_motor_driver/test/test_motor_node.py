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

"""MotorNode parameter validation, read-only guards, monotonic clock, ordering, and shutdown."""

from __future__ import annotations

from collections.abc import Iterator
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import textwrap
import time

from diagnostic_msgs.msg import DiagnosticStatus
from geometry_msgs.msg import Twist
from nomad_motor_driver import motor_node
from nomad_motor_driver.motor_node import _as_bool, main, MotorNode
from nomad_motor_driver.pwm_backend import RP1_PWM_COMPATIBLE
import pytest
import rclpy
from rclpy.clock import ClockType
from rclpy.exceptions import InvalidHandle
from rclpy.executors import ExternalShutdownException
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.subscription import RCLError
from std_srvs.srv import SetBool


def _create_preexported_rp1_sysfs(root: Path) -> Path:
    chip_dir = root / 'pwmchip0'
    chip_dir.mkdir(parents=True, exist_ok=True)
    (chip_dir / 'npwm').write_text('4\n', encoding='utf-8')
    (chip_dir / 'export').write_text('', encoding='utf-8')
    (chip_dir / 'unexport').write_text('', encoding='utf-8')

    dev_target = root / '_devices' / '1f00098000.pwm'
    dev_target.mkdir(parents=True, exist_ok=True)
    of_node = dev_target / 'of_node'
    of_node.mkdir(exist_ok=True)
    (of_node / 'compatible').write_bytes(RP1_PWM_COMPATIBLE.encode('utf-8') + b'\x00')
    (chip_dir / 'device').symlink_to(dev_target)

    for ch in range(4):
        ch_dir = chip_dir / f'pwm{ch}'
        ch_dir.mkdir(exist_ok=True)
        for attr in ('period', 'duty_cycle', 'enable'):
            (ch_dir / attr).write_text('0\n', encoding='utf-8')
    return chip_dir


@pytest.fixture()
def ros_context() -> Iterator[None]:
    """Ensure an active rclpy context for each test and shut it down cleanly afterward."""
    if not rclpy.ok():
        rclpy.init()
    yield
    rclpy.try_shutdown()


class TestAsBool:
    """Fail-closed boolean parsing."""

    @pytest.mark.parametrize(
        ('raw', 'expected'),
        [
            (True, True),
            (False, False),
            ('true', True),
            ('TRUE', True),
            (' 1 ', True),
            ('yes', True),
            ('on', True),
            ('false', False),
            ('FALSE', False),
            (' 0 ', False),
            ('no', False),
            ('off', False),
        ],
    )
    def test_accepts_valid_booleans(self, raw: object, expected: bool) -> None:
        assert _as_bool(raw) is expected

    @pytest.mark.parametrize(
        'raw',
        ['ture', 'flase', 'maybe', '', '2', None, 0, 1, 2, 1.0, []],
    )
    def test_rejects_typos_and_non_bools(self, raw: object) -> None:
        with pytest.raises(ValueError):
            _as_bool(raw)


class TestMotorNodeValidation:
    """Startup parameter bounds, read-only enforcement, and dry_run=False channel checks."""

    @pytest.mark.parametrize(
        'override',
        [
            Parameter('control_rate_hz', Parameter.Type.DOUBLE, 0.5),
            Parameter('control_rate_hz', Parameter.Type.DOUBLE, 200.1),
            Parameter('control_rate_hz', Parameter.Type.DOUBLE, math.nan),
            Parameter('control_rate_hz', Parameter.Type.DOUBLE, math.inf),
            Parameter('max_duty_cycle', Parameter.Type.DOUBLE, 0.0),
            Parameter('max_duty_cycle', Parameter.Type.DOUBLE, 0.51),
            Parameter('max_duty_cycle', Parameter.Type.DOUBLE, 1.5),
            Parameter('max_duty_cycle', Parameter.Type.DOUBLE, math.nan),
            Parameter('max_duty_delta_per_sec', Parameter.Type.DOUBLE, 0.0),
            Parameter('max_duty_delta_per_sec', Parameter.Type.DOUBLE, -0.5),
            Parameter('max_duty_delta_per_sec', Parameter.Type.DOUBLE, 0.51),
            Parameter('max_duty_delta_per_sec', Parameter.Type.DOUBLE, 1.0),
            Parameter('max_duty_delta_per_sec', Parameter.Type.DOUBLE, 10.0),
            Parameter('max_duty_delta_per_sec', Parameter.Type.DOUBLE, 10.5),
            Parameter('cmd_vel_timeout_sec', Parameter.Type.DOUBLE, 0.0),
            Parameter('cmd_vel_timeout_sec', Parameter.Type.DOUBLE, -1.0),
            Parameter('cmd_vel_timeout_sec', Parameter.Type.DOUBLE, 0.51),
            Parameter('cmd_vel_timeout_sec', Parameter.Type.DOUBLE, 1.0),
            Parameter('cmd_vel_timeout_sec', Parameter.Type.DOUBLE, 5.0),
            Parameter('cmd_vel_timeout_sec', Parameter.Type.DOUBLE, 6.0),
            Parameter('pwm_hz', Parameter.Type.INTEGER, 0),
            Parameter('pwm_hz', Parameter.Type.INTEGER, 20_001),
            Parameter('pwm_chip', Parameter.Type.INTEGER, -2),
        ],
    )
    def test_rejects_out_of_range_startup_parameters(
        self,
        ros_context: None,
        override: Parameter,
    ) -> None:
        del ros_context
        with pytest.raises(ValueError):
            MotorNode(parameter_overrides=[override])

    def test_all_startup_parameters_are_read_only(self, ros_context: None) -> None:
        del ros_context
        node = MotorNode()
        try:
            startup_params = (
                'dry_run',
                'control_rate_hz',
                'max_duty_cycle',
                'allow_full_duty_for_6v_rail',
                'max_duty_delta_per_sec',
                'cmd_vel_timeout_sec',
                'pwm_hz',
                'pwm_chip',
                'pwm_m1a',
                'pwm_m1b',
                'pwm_m2a',
                'pwm_m2b',
                'invert_left',
                'invert_right',
            )
            for name in startup_params:
                assert node.describe_parameter(name).read_only is True

            results = node.set_parameters(
                [Parameter('max_duty_cycle', Parameter.Type.DOUBLE, 0.25)]
            )
            assert len(results) == 1
            assert not results[0].successful
            assert node.get_parameter('max_duty_cycle').value == pytest.approx(0.50)
        finally:
            node.release()
            node.destroy_node()

    def test_cmd_vel_subscription_keeps_only_the_latest_twist(self, ros_context: None) -> None:
        del ros_context
        node = MotorNode()
        try:
            qos = node._cmd_vel_sub.qos_profile
            assert isinstance(qos, QoSProfile)
            assert qos.depth == 1
            assert qos.reliability == ReliabilityPolicy.RELIABLE
        finally:
            node.release()
            node.destroy_node()

    def test_dry_run_false_rejects_unset_channels(
        self,
        ros_context: None,
        tmp_path: Path,
    ) -> None:
        del ros_context
        _create_preexported_rp1_sysfs(tmp_path)
        with pytest.raises(ValueError, match='unset'):
            MotorNode(
                parameter_overrides=[Parameter('dry_run', Parameter.Type.BOOL, False)],
                sysfs_root=tmp_path,
            )

    def test_dry_run_false_fails_closed_without_rp1_sysfs(
        self,
        ros_context: None,
        tmp_path: Path,
    ) -> None:
        del ros_context
        missing = tmp_path / 'missing-pwm'
        with pytest.raises(RuntimeError, match='PWM sysfs root does not exist'):
            MotorNode(
                parameter_overrides=[
                    Parameter('dry_run', Parameter.Type.BOOL, False),
                    Parameter('pwm_m1a', Parameter.Type.INTEGER, 0),
                    Parameter('pwm_m1b', Parameter.Type.INTEGER, 1),
                    Parameter('pwm_m2a', Parameter.Type.INTEGER, 2),
                    Parameter('pwm_m2b', Parameter.Type.INTEGER, 3),
                ],
                sysfs_root=missing,
            )

    def test_dry_run_false_runs_against_rp1_sysfs_and_stops_cleanly(
        self,
        ros_context: None,
        tmp_path: Path,
    ) -> None:
        del ros_context
        chip_dir = _create_preexported_rp1_sysfs(tmp_path)
        node = MotorNode(
            parameter_overrides=[
                Parameter('dry_run', Parameter.Type.BOOL, False),
                Parameter('pwm_m1a', Parameter.Type.INTEGER, 0),
                Parameter('pwm_m1b', Parameter.Type.INTEGER, 1),
                Parameter('pwm_m2a', Parameter.Type.INTEGER, 2),
                Parameter('pwm_m2b', Parameter.Type.INTEGER, 3),
            ],
            sysfs_root=tmp_path,
        )
        try:
            assert (chip_dir / 'pwm0' / 'period').read_text(encoding='utf-8').strip() == '50000'
            twist = Twist()
            twist.linear.x = 1.0
            node._on_cmd(twist)
            node._on_timer()
        finally:
            node.release()
            node.destroy_node()
        for ch in range(4):
            ch_dir = chip_dir / f'pwm{ch}'
            assert (ch_dir / 'duty_cycle').read_text(encoding='utf-8').strip() == '0'
            assert (ch_dir / 'enable').read_text(encoding='utf-8').strip() == '0'


class TestMotorNodeRuntimeAndShutdown:
    """Monotonic clock, write-before-publish ordering, fault stop, and SIGTERM exit."""

    def test_uses_monotonic_steady_time_clock(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            assert node._steady_clock.clock_type == ClockType.STEADY_TIME
            assert node.get_clock().clock_type != ClockType.STEADY_TIME

            calls: list[str] = []
            orig_steady_now = node._steady_clock.now

            def _tracked_steady_now() -> object:
                calls.append('steady')
                return orig_steady_now()

            def _forbid_ros_clock_now() -> object:
                raise AssertionError('MotorNode._now() must not read CLOCK_REALTIME / ROS_TIME')

            monkeypatch.setattr(node._steady_clock, 'now', _tracked_steady_now)
            monkeypatch.setattr(node.get_clock(), 'now', _forbid_ros_clock_now)
            now = node._now()
            assert math.isfinite(now)
            assert calls == ['steady']
        finally:
            node.release()
            node.destroy_node()

    def test_writes_backend_before_publishing_duty(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            events: list[str] = []
            assert node._backend is not None
            assert node._duty_pub is not None
            orig_write = node._backend.write
            orig_publish = node._duty_pub.publish

            def _tracked_write(output: object) -> None:
                events.append('write')
                orig_write(output)  # type: ignore[arg-type]

            def _tracked_publish(msg: object) -> None:
                events.append('publish')
                orig_publish(msg)

            monkeypatch.setattr(node._backend, 'write', _tracked_write)
            monkeypatch.setattr(node._duty_pub, 'publish', _tracked_publish)

            node._on_timer()
            assert events == ['write', 'publish']
        finally:
            node.release()
            node.destroy_node()

    def test_write_failure_forces_failsafe_stop_and_publishes_zeros(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            assert node._backend is not None
            assert node._duty_pub is not None
            published: list[list[float]] = []

            def _record_publish(msg: object) -> None:
                published.append(list(msg.data))  # type: ignore[attr-defined]

            write_calls = {'count': 0}

            def _failing_write(output: object) -> None:
                del output
                write_calls['count'] += 1
                raise OSError('simulated sysfs failure')

            monkeypatch.setattr(node._duty_pub, 'publish', _record_publish)
            monkeypatch.setattr(node._backend, 'write', _failing_write)

            twist = Twist()
            twist.linear.x = 1.0
            node._on_cmd(twist)
            node._on_timer()

            assert write_calls['count'] == 1
            assert node._backend.stopped is True  # type: ignore[attr-defined]
            assert published == [[0.0, 0.0, 0.0, 0.0]]

            # Subsequent ticks stay latched in faulted zero state without re-writing hardware.
            node._on_timer()
            assert write_calls['count'] == 1
            assert published == [[0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0]]
        finally:
            node.release()
            node.destroy_node()

    def test_release_stops_backend_and_publishes_zero_duty(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            assert node._backend is not None
            assert node._duty_pub is not None
            events: list[tuple[str, object]] = []
            orig_stop = node._backend.stop

            def _tracked_stop() -> None:
                events.append(('stop', None))
                orig_stop()

            def _tracked_publish(msg: object) -> None:
                events.append(('publish', list(msg.data)))  # type: ignore[attr-defined]

            monkeypatch.setattr(node._backend, 'stop', _tracked_stop)
            monkeypatch.setattr(node._duty_pub, 'publish', _tracked_publish)

            node.release()
            assert events == [('stop', None), ('publish', [0.0, 0.0, 0.0, 0.0])]
        finally:
            node.destroy_node()

    @pytest.mark.parametrize('exc_type', [InvalidHandle, RCLError])
    def test_release_ignores_post_shutdown_publish_errors(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
        exc_type: type[Exception],
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            assert node._backend is not None
            assert node._duty_pub is not None

            def _raise_publish(msg: object) -> None:
                del msg
                raise exc_type('context already shut down')

            monkeypatch.setattr(node._duty_pub, 'publish', _raise_publish)
            node.release()
            assert node._backend.stopped is True  # type: ignore[attr-defined]
        finally:
            node.destroy_node()

    @pytest.mark.parametrize(
        'shutdown_exc',
        [KeyboardInterrupt, ExternalShutdownException, RCLError],
    )
    def test_main_exits_cleanly_on_sigterm_and_interrupt(
        self,
        monkeypatch: pytest.MonkeyPatch,
        shutdown_exc: type[BaseException],
    ) -> None:
        rclpy.try_shutdown()
        released: list[bool] = []
        orig_release = MotorNode.release

        def _tracked_release(self: MotorNode) -> None:
            released.append(True)
            orig_release(self)

        def _spin_and_die(node: MotorNode) -> None:
            del node
            raise shutdown_exc('simulated signal shutdown')

        monkeypatch.setattr(MotorNode, 'release', _tracked_release)
        monkeypatch.setattr(motor_node.rclpy, 'spin', _spin_and_die)

        main([])
        assert released == [True]
        assert not rclpy.ok()

    def test_main_exits_cleanly_when_take_message_races_shutdown(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        rclpy.try_shutdown()
        released: list[bool] = []
        orig_release = MotorNode.release

        def _tracked_release(self: MotorNode) -> None:
            released.append(True)
            orig_release(self)

        def _spin_and_die(node: MotorNode) -> None:
            del node
            rclpy.shutdown()
            raise RuntimeError("Unable to convert call argument '0' to Python object")

        monkeypatch.setattr(MotorNode, 'release', _tracked_release)
        monkeypatch.setattr(motor_node.rclpy, 'spin', _spin_and_die)

        main([])
        assert released == [True]
        assert not rclpy.ok()

    def test_main_reraises_runtime_error_while_context_is_alive(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        rclpy.try_shutdown()

        def _spin_and_die(node: MotorNode) -> None:
            del node
            raise RuntimeError('pwm write failed')

        monkeypatch.setattr(motor_node.rclpy, 'spin', _spin_and_die)
        with pytest.raises(RuntimeError, match='pwm write failed'):
            main([])

    def test_main_reraises_take_message_error_while_context_is_alive(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        rclpy.try_shutdown()

        def _spin_and_die(node: MotorNode) -> None:
            del node
            raise RuntimeError("Unable to convert call argument '0' to Python object")

        monkeypatch.setattr(motor_node.rclpy, 'spin', _spin_and_die)
        with pytest.raises(RuntimeError, match='Unable to convert call argument'):
            main([])

    def test_main_reraises_unrelated_runtime_error_during_shutdown(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        rclpy.try_shutdown()

        def _spin_and_die(node: MotorNode) -> None:
            del node
            rclpy.shutdown()
            raise RuntimeError('motor backend is not configured')

        monkeypatch.setattr(motor_node.rclpy, 'spin', _spin_and_die)
        with pytest.raises(RuntimeError, match='motor backend is not configured'):
            main([])

    @pytest.mark.parametrize('sig', [signal.SIGHUP, signal.SIGTERM])
    def test_main_stops_pwm_on_real_sighup_and_sigterm(
        self,
        tmp_path: Path,
        sig: signal.Signals,
    ) -> None:
        chip_dir = _create_preexported_rp1_sysfs(tmp_path)
        pkg_root = Path(__file__).resolve().parents[1]
        test_dir = Path(__file__).resolve().parent
        script = textwrap.dedent(
            """
            from pathlib import Path
            import sys
            import time

            sys.path.insert(0, sys.argv[1])
            sys.path.insert(0, sys.argv[2])
            import conftest  # noqa: F401
            from geometry_msgs.msg import Twist
            from nomad_motor_driver import motor_node
            from rclpy.parameter import Parameter
            from std_srvs.srv import SetBool

            sysfs_root = Path(sys.argv[3])
            orig_cls = motor_node.MotorNode

            class _LiveTestMotorNode(orig_cls):
                def __init__(self) -> None:
                    super().__init__(
                        parameter_overrides=[
                            Parameter('dry_run', Parameter.Type.BOOL, False),
                            Parameter('pwm_m1a', Parameter.Type.INTEGER, 0),
                            Parameter('pwm_m1b', Parameter.Type.INTEGER, 1),
                            Parameter('pwm_m2a', Parameter.Type.INTEGER, 2),
                            Parameter('pwm_m2b', Parameter.Type.INTEGER, 3),
                        ],
                        sysfs_root=sysfs_root,
                    )

            orig_spin = motor_node.rclpy.spin

            def _drive_and_wait(node: motor_node.MotorNode) -> None:
                req = SetBool.Request()
                req.data = False
                node._on_estop(req, SetBool.Response())
                twist = Twist()
                twist.linear.x = 1.0
                node._on_cmd(twist)
                node._on_timer()
                time.sleep(0.05)
                node._on_cmd(twist)
                node._on_timer()
                # Freeze timers while waiting for the OS signal so only node.release() can zero PWM
                # and no concurrent 50 Hz write truncates fake sysfs files mid-read.
                for timer in list(getattr(node, 'timers', ())):
                    cancel = getattr(timer, 'cancel', None)
                    if callable(cancel):
                        cancel()
                print('READY', flush=True)
                if getattr(orig_spin, '__name__', '') == '_spin':
                    while motor_node.rclpy.ok():
                        time.sleep(0.01)
                else:
                    orig_spin(node)

            motor_node.MotorNode = _LiveTestMotorNode  # type: ignore[misc]
            motor_node.rclpy.spin = _drive_and_wait
            motor_node.main([])
            """
        )
        env = os.environ.copy()
        env['ROS_AUTOMATIC_DISCOVERY_RANGE'] = 'LOCALHOST'
        proc = subprocess.Popen(  # noqa: S603
            [sys.executable, '-c', script, str(pkg_root), str(test_dir), str(tmp_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        try:
            assert proc.stdout is not None
            ready = proc.stdout.readline().strip()
            if ready != 'READY':
                err = proc.stderr.read() if proc.stderr is not None else ''
                pytest.fail(f'child failed to start: stderr={err}')

            def _read_attr_stable(path: Path) -> str:
                # Regular temp files are truncated briefly during 50 Hz writes in orig_spin.
                for _ in range(50):
                    raw = path.read_text(encoding='utf-8').strip()
                    if raw:
                        return raw
                    time.sleep(0.005)
                return path.read_text(encoding='utf-8').strip()

            assert _read_attr_stable(chip_dir / 'pwm0' / 'enable') == '1'
            assert int(_read_attr_stable(chip_dir / 'pwm0' / 'duty_cycle')) > 0

            os.kill(proc.pid, sig)
            returncode = proc.wait(timeout=5)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)

        stderr = proc.stderr.read() if proc.stderr is not None else ''
        assert returncode == 0, (
            f'expected clean exit on {sig.name}, got {returncode}; stderr={stderr}'
        )
        for ch in range(4):
            ch_dir = chip_dir / f'pwm{ch}'
            assert (ch_dir / 'duty_cycle').read_text(encoding='utf-8').strip() == '0'
            assert (ch_dir / 'enable').read_text(encoding='utf-8').strip() == '0'


def _diag_map(status: object) -> dict[str, str]:
    return {item.key: item.value for item in status.values}  # type: ignore[attr-defined]


class TestMotorNodeDiagnostics:
    """1 Hz /diagnostics publisher stays off the 50 Hz PWM step path."""

    def test_diagnostics_qos_and_idle_ok(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            qos = node._diagnostics_pub.qos_profile
            assert qos.depth == 10
            assert qos.reliability == ReliabilityPolicy.RELIABLE
            assert qos.durability == DurabilityPolicy.VOLATILE
            assert qos.history == HistoryPolicy.KEEP_LAST
            published: list[object] = []
            monkeypatch.setattr(node._diagnostics_pub, 'publish', published.append)
            node._on_diagnostics()
            assert published
            status = published[-1].status[0]  # type: ignore[attr-defined]
            assert status.name == 'nomad_motor_driver: drive'
            assert status.hardware_id == 'nomad/mdd3a'
            assert status.level == DiagnosticStatus.OK
            assert 'dry_run' in status.message
            values = _diag_map(status)
            assert values['dry_run'] == 'true'
            assert values['faulted'] == 'false'
            assert values['estop_latched'] == 'false'
            assert values['watchdog_active'] == 'false'
            assert values['max_duty_cycle'] == '0.5'
            assert values['max_duty_delta_per_sec'] == '0.5'
        finally:
            node.release()
            node.destroy_node()

    def test_stale_nonzero_cmd_is_warn(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            published: list[object] = []
            monkeypatch.setattr(node._diagnostics_pub, 'publish', published.append)
            twist = Twist()
            twist.linear.x = 1.0
            node._on_cmd(twist)
            node._on_timer()
            node._controller._last_cmd_time = node._now() - 1.0
            node._on_timer()
            node._on_diagnostics()
            status = published[-1].status[0]  # type: ignore[attr-defined]
            assert status.level == DiagnosticStatus.WARN
            assert _diag_map(status)['watchdog_active'] == 'true'
        finally:
            node.release()
            node.destroy_node()

    def test_write_fault_is_error(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            assert node._backend is not None
            published: list[object] = []
            monkeypatch.setattr(node._diagnostics_pub, 'publish', published.append)

            def _failing_write(output: object) -> None:
                del output
                raise OSError('simulated sysfs failure')

            monkeypatch.setattr(node._backend, 'write', _failing_write)
            node._on_timer()
            node._on_diagnostics()
            status = published[-1].status[0]  # type: ignore[attr-defined]
            assert status.level == DiagnosticStatus.ERROR
            assert _diag_map(status)['faulted'] == 'true'
        finally:
            node.release()
            node.destroy_node()

    def test_diagnostics_timer_does_not_write_pwm(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            assert node._backend is not None
            writes = {'count': 0}
            orig_write = node._backend.write

            def _tracked_write(output: object) -> None:
                writes['count'] += 1
                orig_write(output)  # type: ignore[arg-type]

            monkeypatch.setattr(node._backend, 'write', _tracked_write)
            node._on_diagnostics()
            assert writes['count'] == 0
        finally:
            node.release()
            node.destroy_node()


def _call_estop(node: MotorNode, engage: bool) -> SetBool.Response:
    request = SetBool.Request()
    request.data = engage
    response = SetBool.Response()
    return node._on_estop(request, response)


def _install_step_clock(
    node: MotorNode,
    monkeypatch: pytest.MonkeyPatch,
    *,
    start: float = 100.0,
) -> dict[str, float]:
    """Drive ``MotorNode._now`` from a fake monotonic clock."""
    clock = {'t': start}
    monkeypatch.setattr(node, '_now', lambda: clock['t'])
    return clock


def _spin_control(
    node: MotorNode,
    clock: dict[str, float],
    ticks: int,
    *,
    dt: float = 0.02,
    twist: Twist | None = None,
) -> None:
    """Advance the control timer. Optionally refresh ``cmd_vel`` so the watchdog stays fed."""
    for _ in range(ticks):
        if twist is not None:
            node._on_cmd(twist)
        clock['t'] += dt
        node._on_timer()


def test_scheduler_stall_under_watchdog_clamps_slew_step(
    ros_context: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A 0.45 s timer stall just under the 0.5 s watchdog must not jump duty by 0.225."""
    del ros_context
    node = MotorNode()
    try:
        published: list[list[float]] = []
        monkeypatch.setattr(
            node._duty_pub,
            'publish',
            lambda msg: published.append(list(msg.data)),
        )
        clock = _install_step_clock(node, monkeypatch)
        twist = Twist()
        twist.linear.x = 1.0
        # Seed initial timer tick at zero, then simulate a 0.45 s stall with a fresh cmd_vel.
        node._on_timer()
        clock['t'] += 0.45
        node._on_cmd(twist)
        node._on_timer()
        # With max_step_dt_sec <= 0.05 s and slew 0.50/s, one tick can advance at most 0.025 duty.
        assert published[-1][0] == pytest.approx(0.025, abs=1e-6)
        assert published[-1][2] == pytest.approx(0.025, abs=1e-6)
    finally:
        node.release()
        node.destroy_node()


class TestMotorNodeEstop:
    """Latching E-STOP ignores cmd_vel until an explicit release."""

    def test_engage_zeros_duty_and_ignores_cmd_vel(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            published: list[list[float]] = []
            monkeypatch.setattr(
                node._duty_pub,
                'publish',
                lambda msg: published.append(list(msg.data)),
            )
            clock = _install_step_clock(node, monkeypatch)
            twist = Twist()
            twist.linear.x = 1.0
            _spin_control(node, clock, 20, twist=twist)
            assert published
            assert max(published[-1]) > 0.05

            response = _call_estop(node, True)
            assert response.success is True
            assert node._estop_latched is True
            assert published[-1] == [0.0, 0.0, 0.0, 0.0]

            node._on_cmd(twist)
            clock['t'] += 0.02
            node._on_timer()
            assert published[-1] == [0.0, 0.0, 0.0, 0.0]
            snapshot = node._controller.snapshot(node._now())
            assert snapshot.out_left == pytest.approx(0.0)
            assert snapshot.out_right == pytest.approx(0.0)
        finally:
            node.release()
            node.destroy_node()

    def test_release_does_not_resume_until_fresh_cmd_vel(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            published: list[list[float]] = []
            monkeypatch.setattr(
                node._duty_pub,
                'publish',
                lambda msg: published.append(list(msg.data)),
            )
            clock = _install_step_clock(node, monkeypatch)
            twist = Twist()
            twist.linear.x = 1.0
            _spin_control(node, clock, 20, twist=twist)
            _call_estop(node, True)
            release = _call_estop(node, False)
            assert release.success is True
            assert node._estop_latched is False

            clock['t'] += 0.02
            node._on_timer()
            assert published[-1] == [0.0, 0.0, 0.0, 0.0]

            _spin_control(node, clock, 20, twist=twist)
            assert max(published[-1]) > 0.05
        finally:
            node.release()
            node.destroy_node()

    def test_estop_is_visible_in_drive_diagnostics(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            published: list[object] = []
            monkeypatch.setattr(node._diagnostics_pub, 'publish', published.append)
            _call_estop(node, True)
            node._on_diagnostics()
            status = published[-1].status[0]  # type: ignore[attr-defined]
            assert status.level == DiagnosticStatus.WARN
            assert status.message == 'E-STOP latched'
            assert _diag_map(status)['estop_latched'] == 'true'

            _call_estop(node, False)
            node._on_diagnostics()
            status = published[-1].status[0]  # type: ignore[attr-defined]
            assert _diag_map(status)['estop_latched'] == 'false'
        finally:
            node.release()
            node.destroy_node()

    def test_estop_engage_and_release_are_idempotent(self, ros_context: None) -> None:
        del ros_context
        node = MotorNode()
        try:
            first = _call_estop(node, True)
            second = _call_estop(node, True)
            assert first.success and second.success
            assert node._estop_latched is True
            third = _call_estop(node, False)
            fourth = _call_estop(node, False)
            assert third.success and fourth.success
            assert node._estop_latched is False
        finally:
            node.release()
            node.destroy_node()

    def test_faulted_backend_refuses_estop_release(
        self,
        ros_context: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        node = MotorNode()
        try:
            assert node._backend is not None

            def _failing_write(output: object) -> None:
                del output
                raise OSError('simulated sysfs failure')

            monkeypatch.setattr(node._backend, 'write', _failing_write)
            node._on_timer()
            assert node._faulted is True
            engage = _call_estop(node, True)
            assert engage.success is True
            release = _call_estop(node, False)
            assert release.success is False
            assert 'faulted' in release.message
            assert node._estop_latched is True
        finally:
            node.release()
            node.destroy_node()

    def test_dry_run_estop_does_not_open_hardware(self, ros_context: None) -> None:
        del ros_context
        node = MotorNode()
        try:
            assert node._dry_run is True
            assert node._estop_latched is False
            _call_estop(node, True)
            node._on_timer()
            assert node._estop_latched is True
            snapshot = node._controller.snapshot(node._now())
            assert snapshot.out_left == pytest.approx(0.0)
        finally:
            node.release()
            node.destroy_node()

    def test_live_mode_starts_with_estop_latched_until_released(
        self,
        ros_context: None,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        del ros_context
        chip_dir = _create_preexported_rp1_sysfs(tmp_path)
        node = MotorNode(
            parameter_overrides=[
                Parameter('dry_run', Parameter.Type.BOOL, False),
                Parameter('pwm_m1a', Parameter.Type.INTEGER, 0),
                Parameter('pwm_m1b', Parameter.Type.INTEGER, 1),
                Parameter('pwm_m2a', Parameter.Type.INTEGER, 2),
                Parameter('pwm_m2b', Parameter.Type.INTEGER, 3),
            ],
            sysfs_root=tmp_path,
        )
        try:
            assert node._dry_run is False
            assert node._estop_latched is True
            clock = _install_step_clock(node, monkeypatch)
            twist = Twist()
            twist.linear.x = 1.0
            _spin_control(node, clock, 10, twist=twist)
            assert (chip_dir / 'pwm0' / 'enable').read_text(encoding='utf-8').strip() == '0'
            assert (chip_dir / 'pwm0' / 'duty_cycle').read_text(encoding='utf-8').strip() == '0'

            release = _call_estop(node, False)
            assert release.success is True
            assert node._estop_latched is False
            clock['t'] += 0.02
            node._on_timer()
            assert (chip_dir / 'pwm0' / 'enable').read_text(encoding='utf-8').strip() == '0'

            _spin_control(node, clock, 10, twist=twist)
            assert (chip_dir / 'pwm0' / 'enable').read_text(encoding='utf-8').strip() == '1'
            assert int((chip_dir / 'pwm0' / 'duty_cycle').read_text(encoding='utf-8').strip()) > 0
        finally:
            node.release()
            node.destroy_node()
