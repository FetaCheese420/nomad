#!/usr/bin/env python3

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
Subscribe to ``cmd_vel`` and step the MDD3A shaper on a fixed-rate timer.

Every control cycle publishes ``std_msgs/Float32MultiArray`` on ``~/duty``
(``/nomad_motor_driver/duty``). The four values are left A, left B, right A,
and right B, each in ``[0, max_duty_cycle]``. That is the commanded duty, not
a measured current.

``~/estop`` (``std_srvs/srv/SetBool``) latches the outputs at zero when
``data`` is true and ignores ``cmd_vel`` until ``data`` is false.
"""

from __future__ import annotations

import math
from pathlib import Path
import signal

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import Twist
from nomad_motor_driver.controller import (
    DriveController,
    DriveOutput,
    HARD_MAX_DUTY_CYCLE,
    PinPair,
)
from nomad_motor_driver.pwm_backend import (
    DEFAULT_PWM_HZ,
    DEFAULT_SYSFS_PWM_ROOT,
    DryRunBackend,
    MAX_PWM_HZ,
    MotorBackend,
    PwmChannels,
    SysfsPwmBackend,
)
from rcl_interfaces.msg import ParameterDescriptor
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.exceptions import InvalidHandle
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.subscription import RCLError
from std_msgs.msg import Float32MultiArray
from std_srvs.srv import SetBool

_MIN_CONTROL_RATE_HZ = 1.0
_MAX_CONTROL_RATE_HZ = 200.0
_MAX_DUTY_DELTA_PER_SEC = 0.50
_MAX_CMD_VEL_TIMEOUT_SEC = 0.5
_ZERO_OUTPUT = DriveOutput(PinPair(0.0, 0.0), PinPair(0.0, 0.0))
# Depth 1 keeps only the newest Twist. A stalled executor must not replay a
# queue of older velocities after the stall clears. RELIABLE matches the
# default teleop and Nav2 Twist publisher. ~/duty stays depth 10.
_CMD_VEL_QOS = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE)
_DIAGNOSTICS_QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=10,
)
_DRIVE_DIAGNOSTIC_NAME = 'nomad_motor_driver: drive'
_DRIVE_HARDWARE_ID = 'nomad/mdd3a'

_TRUE_STRINGS = frozenset({'1', 'true', 'yes', 'on'})
_FALSE_STRINGS = frozenset({'0', 'false', 'no', 'off'})


def _as_bool(value: object) -> bool:
    """Convert a bool or explicit boolean string; fail closed with ``ValueError`` otherwise."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in _TRUE_STRINGS:
            return True
        if normalized in _FALSE_STRINGS:
            return False
        raise ValueError(f'invalid boolean string: {value!r}')
    raise ValueError(f'expected bool or boolean string, got {type(value).__name__}: {value!r}')


def _as_float(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'{name} must be a finite number, got {value!r}')
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f'{name} must be finite, got {value!r}')
    return result


def _as_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f'{name} must be an int, got {value!r}')
    return value


def _kv(key: str, value: object) -> KeyValue:
    """Build one diagnostic key/value pair with stable string formatting."""
    item = KeyValue()
    item.key = key
    if isinstance(value, bool):
        item.value = 'true' if value else 'false'
    elif isinstance(value, float):
        item.value = 'inf' if math.isinf(value) else f'{value:.6g}'
    else:
        item.value = str(value)
    return item


class MotorNode(Node):
    """ROS node that maps ``cmd_vel`` onto the MDD3A backend."""

    def __init__(
        self,
        *,
        parameter_overrides: list[Parameter] | None = None,
        sysfs_root: Path = DEFAULT_SYSFS_PWM_ROOT,
    ) -> None:
        super().__init__('nomad_motor_driver', parameter_overrides=parameter_overrides)
        self._duty_pub = None
        self._diagnostics_pub = None
        self._backend: MotorBackend | None = None
        self._faulted = False
        self._estop_latched = False
        self._dry_run = True
        self._steady_clock = Clock(clock_type=ClockType.STEADY_TIME)
        try:
            self._configure_and_start(sysfs_root=sysfs_root)
        except Exception:
            if self._backend is not None:
                self._backend.stop()
            self.destroy_node()
            raise

    def _configure_and_start(self, *, sysfs_root: Path) -> None:
        self._declare_readonly('dry_run', True, 'Log/publish duty without opening PWM hardware.')
        self._declare_readonly('control_rate_hz', 50.0, 'Control timer frequency in Hz [1, 200].')
        self._declare_readonly(
            'max_duty_cycle',
            HARD_MAX_DUTY_CYCLE,
            'Maximum PWM duty cycle fraction; capped at 0.50 on raw 3S.',
        )
        self._declare_readonly(
            'allow_full_duty_for_6v_rail',
            False,
            'Opt-in to raise max_duty_cycle above 0.50 only with a regulated 6 V rail.',
        )
        self._declare_readonly(
            'max_duty_delta_per_sec',
            0.50,
            'Slew-rate limit in duty fraction per second (0, 0.50].',
        )
        self._declare_readonly(
            'cmd_vel_timeout_sec',
            0.5,
            'Watchdog timeout for stale cmd_vel in seconds (0, 0.5].',
        )
        self._declare_readonly(
            'pwm_hz',
            DEFAULT_PWM_HZ,
            'Hardware PWM carrier frequency in Hz [1, 20000].',
        )
        self._declare_readonly(
            'pwm_chip',
            -1,
            'RP1 PWM chip index (-1 auto-detects RP1 PWM0; >= 0 validates chip).',
        )
        self._declare_readonly('pwm_m1a', -1, 'RP1 PWM0 channel (0..3) for MDD3A M1A.')
        self._declare_readonly('pwm_m1b', -1, 'RP1 PWM0 channel (0..3) for MDD3A M1B.')
        self._declare_readonly('pwm_m2a', -1, 'RP1 PWM0 channel (0..3) for MDD3A M2A.')
        self._declare_readonly('pwm_m2b', -1, 'RP1 PWM0 channel (0..3) for MDD3A M2B.')
        self._declare_readonly('invert_left', False, 'Invert left motor command sign.')
        self._declare_readonly('invert_right', False, 'Invert right motor command sign.')

        rate_hz = _as_float(self.get_parameter('control_rate_hz').value, 'control_rate_hz')
        if not _MIN_CONTROL_RATE_HZ <= rate_hz <= _MAX_CONTROL_RATE_HZ:
            raise ValueError(
                f'control_rate_hz must be in [{_MIN_CONTROL_RATE_HZ}, {_MAX_CONTROL_RATE_HZ}], '
                f'got {rate_hz}'
            )

        max_duty = _as_float(self.get_parameter('max_duty_cycle').value, 'max_duty_cycle')
        allow_full_duty = _as_bool(self.get_parameter('allow_full_duty_for_6v_rail').value)
        slew_rate = _as_float(
            self.get_parameter('max_duty_delta_per_sec').value,
            'max_duty_delta_per_sec',
        )
        if not 0.0 < slew_rate <= _MAX_DUTY_DELTA_PER_SEC:
            raise ValueError(
                f'max_duty_delta_per_sec must be in (0, {_MAX_DUTY_DELTA_PER_SEC}], '
                f'got {slew_rate}'
            )

        timeout_sec = _as_float(
            self.get_parameter('cmd_vel_timeout_sec').value,
            'cmd_vel_timeout_sec',
        )
        if not 0.0 < timeout_sec <= _MAX_CMD_VEL_TIMEOUT_SEC:
            raise ValueError(
                f'cmd_vel_timeout_sec must be in (0, {_MAX_CMD_VEL_TIMEOUT_SEC}], '
                f'got {timeout_sec}'
            )

        pwm_hz = _as_int(self.get_parameter('pwm_hz').value, 'pwm_hz')
        if not 1 <= pwm_hz <= MAX_PWM_HZ:
            raise ValueError(f'pwm_hz must be in [1, {MAX_PWM_HZ}], got {pwm_hz}')

        pwm_chip = _as_int(self.get_parameter('pwm_chip').value, 'pwm_chip')
        if pwm_chip < -1:
            raise ValueError(f'pwm_chip must be -1 or >= 0, got {pwm_chip}')

        invert_left = _as_bool(self.get_parameter('invert_left').value)
        invert_right = _as_bool(self.get_parameter('invert_right').value)
        dry_run = _as_bool(self.get_parameter('dry_run').value)
        self._dry_run = dry_run
        # Live hardware starts latched so stale or ambient /cmd_vel cannot spin tracks at launch.
        self._estop_latched = not dry_run

        self._controller = DriveController(
            max_duty_cycle=max_duty,
            max_duty_delta_per_sec=slew_rate,
            cmd_vel_timeout_sec=timeout_sec,
            invert_left=invert_left,
            invert_right=invert_right,
            allow_full_duty_for_6v_rail=allow_full_duty,
            max_step_dt_sec=min(timeout_sec, max(2.0 / rate_hz, 0.05)),
        )

        if dry_run:
            self._backend = DryRunBackend()
        else:
            channels = PwmChannels(
                m1a=_as_int(self.get_parameter('pwm_m1a').value, 'pwm_m1a'),
                m1b=_as_int(self.get_parameter('pwm_m1b').value, 'pwm_m1b'),
                m2a=_as_int(self.get_parameter('pwm_m2a').value, 'pwm_m2a'),
                m2b=_as_int(self.get_parameter('pwm_m2b').value, 'pwm_m2b'),
            )
            self._backend = SysfsPwmBackend(
                channels=channels,
                pwm_hz=pwm_hz,
                pwm_chip=pwm_chip,
                max_duty_cycle=max_duty,
                allow_full_duty_for_6v_rail=allow_full_duty,
                sysfs_root=sysfs_root,
            )

        self._backend.start()
        self._duty_pub = self.create_publisher(Float32MultiArray, '~/duty', 10)
        self._diagnostics_pub = self.create_publisher(
            DiagnosticArray, '/diagnostics', _DIAGNOSTICS_QOS
        )
        self._cmd_vel_sub = self.create_subscription(Twist, 'cmd_vel', self._on_cmd, _CMD_VEL_QOS)
        # SetBool: data=true engages the latch, data=false releases it.
        # Trigger cannot carry the release bit, and a custom srv is unnecessary.
        self._estop_srv = self.create_service(SetBool, '~/estop', self._on_estop)
        self.create_timer(1.0 / rate_hz, self._on_timer, clock=self._steady_clock)
        self.create_timer(1.0, self._on_diagnostics, clock=self._steady_clock)

        self.get_logger().info(
            f'max_duty_cycle={self._controller.max_duty_cycle:.2f} '
            f'max_duty_delta_per_sec={self._controller.max_duty_delta_per_sec:.2f} '
            f'cmd_vel_timeout_sec={self._controller.cmd_vel_timeout_sec:.2f} '
            f'control_rate_hz={rate_hz:.1f} pwm_hz={pwm_hz} '
            f'dry_run={dry_run} estop_latched={self._estop_latched}'
        )
        if self._estop_latched:
            self.get_logger().warning(
                'Live PWM started with E-STOP latched; release ~/estop before driving'
            )

    def _declare_readonly(self, name: str, default: object, description: str) -> None:
        self.declare_parameter(
            name,
            default,
            descriptor=ParameterDescriptor(description=description, read_only=True),
        )

    def _now(self) -> float:
        return self._steady_clock.now().nanoseconds * 1e-9

    def _on_cmd(self, msg: Twist) -> None:
        if self._estop_latched:
            return
        self._controller.set_command(msg.linear.x, msg.angular.z, self._now())

    def _force_zero_outputs(self) -> None:
        """Write zeros to the backend and publish zero ~/duty immediately."""
        self._controller.stop()
        if self._backend is not None and not self._faulted:
            try:
                self._backend.write(_ZERO_OUTPUT)
            except Exception as exc:
                self._faulted = True
                self.get_logger().error(f'PWM write failed ({exc}); forcing fail-safe stop')
                self._backend.stop()
        self._publish_duty_best_effort(_ZERO_OUTPUT)

    def _on_estop(self, request: SetBool.Request, response: SetBool.Response) -> SetBool.Response:
        """Latch outputs at zero, or release the latch. Idempotent in both directions."""
        if request.data:
            self._estop_latched = True
            self._force_zero_outputs()
            self.get_logger().warning('E-STOP latched; cmd_vel ignored until release')
            response.success = True
            response.message = 'estop latched'
            return response
        if self._faulted:
            response.success = False
            response.message = 'cannot release estop: PWM backend faulted (restart required)'
            return response
        self._estop_latched = False
        self.get_logger().info('E-STOP released; waiting for a fresh cmd_vel')
        response.success = True
        response.message = 'estop released'
        return response

    def _publish_duty(self, output: DriveOutput) -> None:
        if self._duty_pub is None:
            raise RuntimeError('duty publisher is not configured')
        duty = Float32MultiArray()
        duty.data = [
            float(output.left.a),
            float(output.left.b),
            float(output.right.a),
            float(output.right.b),
        ]
        self._duty_pub.publish(duty)

    def _publish_duty_best_effort(self, output: DriveOutput) -> None:
        if self._duty_pub is None:
            return
        try:
            if not rclpy.ok():
                return
            self._publish_duty(output)
        except (InvalidHandle, RCLError):
            pass

    def _on_timer(self) -> None:
        if self._faulted:
            self._publish_duty_best_effort(_ZERO_OUTPUT)
            return
        if self._estop_latched:
            self._controller.stop()
            output = _ZERO_OUTPUT
        else:
            output = self._controller.step(self._now())
        if self._backend is None:
            raise RuntimeError('motor backend is not configured')
        try:
            self._backend.write(output)
        except Exception as exc:
            self._faulted = True
            self.get_logger().error(f'PWM write failed ({exc}); forcing fail-safe stop')
            self._controller.stop()
            self._backend.stop()
            self._publish_duty_best_effort(_ZERO_OUTPUT)
            return
        self._publish_duty(output)

    def _on_diagnostics(self) -> None:
        """Publish a drive snapshot once per second. Does not step PWM or write hardware."""
        if self._diagnostics_pub is None:
            return
        snapshot = self._controller.snapshot(self._now())
        status = DiagnosticStatus()
        status.name = _DRIVE_DIAGNOSTIC_NAME
        status.hardware_id = _DRIVE_HARDWARE_ID
        if self._faulted:
            status.level = DiagnosticStatus.ERROR
            status.message = 'PWM write fault; fail-safe stop latched'
        elif self._estop_latched:
            status.level = DiagnosticStatus.WARN
            status.message = 'E-STOP latched'
        elif snapshot.watchdog_active:
            status.level = DiagnosticStatus.WARN
            status.message = 'cmd_vel watchdog active'
        else:
            status.level = DiagnosticStatus.OK
            status.message = (
                'dry_run idle or driving' if self._dry_run else 'drive idle or driving'
            )
        status.values = [
            _kv('watchdog_active', snapshot.watchdog_active),
            _kv('watchdog_trips', snapshot.watchdog_trips),
            _kv('cmd_vel_age_sec', snapshot.cmd_vel_age_sec),
            _kv('target_left', snapshot.target_left),
            _kv('target_right', snapshot.target_right),
            _kv('out_left', snapshot.out_left),
            _kv('out_right', snapshot.out_right),
            _kv('duty_capped', snapshot.duty_capped),
            _kv('dry_run', self._dry_run),
            _kv('faulted', self._faulted),
            _kv('estop_latched', self._estop_latched),
            _kv('max_duty_cycle', self._controller.max_duty_cycle),
            _kv('max_duty_delta_per_sec', self._controller.max_duty_delta_per_sec),
        ]
        array = DiagnosticArray()
        array.header.stamp = self.get_clock().now().to_msg()
        array.status = [status]
        self._diagnostics_pub.publish(array)

    def release(self) -> None:
        """Stop hardware outputs first, then publish zero duty if ROS is still active."""
        self._estop_latched = False
        self._controller.stop()
        if self._backend is not None:
            self._backend.stop()
        self._publish_duty_best_effort(_ZERO_OUTPUT)


class _TerminationSignal(BaseException):
    """Raised from a SIGTERM or SIGHUP handler to unwind cleanly into ``release()``."""


def main(args: list[str] | None = None) -> None:
    """Run the motor driver node until interrupted or shut down."""
    handled_signals = [signal.SIGTERM]
    if hasattr(signal, 'SIGHUP'):
        handled_signals.append(signal.SIGHUP)

    def _handle_termination(signum: int, _frame: object) -> None:
        signal.signal(signum, signal.SIG_IGN)
        raise _TerminationSignal(signum)

    # Install before rclpy.init() so rclpy's C SIGTERM handler (which wakes rcl_wait() via its
    # guard condition) chains onto us instead of being overwritten, while SIGHUP stays handled.
    previous_handlers = [(sig, signal.signal(sig, _handle_termination)) for sig in handled_signals]
    node: MotorNode | None = None
    try:
        rclpy.init(args=args)
        node = MotorNode()
        try:
            rclpy.spin(node)
        except RuntimeError as exc:
            # rclpy can raise this from take_message while SIGINT tears the context down.
            if rclpy.ok() or 'Unable to convert call argument' not in str(exc):
                raise
    except (KeyboardInterrupt, ExternalShutdownException, RCLError, _TerminationSignal):
        pass
    finally:
        if node is not None:
            node.release()
            node.destroy_node()
        rclpy.try_shutdown()
        for sig, prev in previous_handlers:
            signal.signal(sig, prev)


if __name__ == '__main__':
    main()
