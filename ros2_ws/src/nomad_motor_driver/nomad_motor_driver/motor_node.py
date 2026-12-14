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
"""

from __future__ import annotations

from geometry_msgs.msg import Twist
from nomad_motor_driver.controller import DriveController, DriveOutput
from nomad_motor_driver.gpio_backend import DryRunBackend, GpioPins, LgpioBackend
import rclpy
from rclpy.node import Node
from std_msgs.msg import Float32MultiArray


def _as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {'1', 'true', 'yes', 'on'}
    return bool(value)


class MotorNode(Node):
    """ROS node that maps ``cmd_vel`` onto the MDD3A backend."""

    def __init__(self) -> None:
        super().__init__('nomad_motor_driver')
        self.declare_parameter('dry_run', True)
        self.declare_parameter('control_rate_hz', 50.0)
        self.declare_parameter('max_duty_cycle', 0.50)
        self.declare_parameter('max_duty_delta_per_sec', 0.50)
        self.declare_parameter('cmd_vel_timeout_sec', 0.5)
        self.declare_parameter('pwm_hz', 20000)
        self.declare_parameter('gpio_chip', 4)
        self.declare_parameter('gpio_m1a', -1)
        self.declare_parameter('gpio_m1b', -1)
        self.declare_parameter('gpio_m2a', -1)
        self.declare_parameter('gpio_m2b', -1)
        self.declare_parameter('invert_left', False)
        self.declare_parameter('invert_right', False)

        rate_hz = float(self.get_parameter('control_rate_hz').value)
        if rate_hz <= 0.0:
            raise ValueError('control_rate_hz must be > 0')

        self._controller = DriveController(
            max_duty_cycle=float(self.get_parameter('max_duty_cycle').value),
            max_duty_delta_per_sec=float(self.get_parameter('max_duty_delta_per_sec').value),
            cmd_vel_timeout_sec=float(self.get_parameter('cmd_vel_timeout_sec').value),
            invert_left=_as_bool(self.get_parameter('invert_left').value),
            invert_right=_as_bool(self.get_parameter('invert_right').value),
        )
        dry_run = _as_bool(self.get_parameter('dry_run').value)
        if dry_run:
            self._backend = DryRunBackend(log=self.get_logger().info)
        else:
            self._backend = LgpioBackend(
                GpioPins(
                    m1a=int(self.get_parameter('gpio_m1a').value),
                    m1b=int(self.get_parameter('gpio_m1b').value),
                    m2a=int(self.get_parameter('gpio_m2a').value),
                    m2b=int(self.get_parameter('gpio_m2b').value),
                ),
                pwm_hz=int(self.get_parameter('pwm_hz').value),
                chip=int(self.get_parameter('gpio_chip').value),
            )
        self._backend.start()
        try:
            self._duty_pub = self.create_publisher(Float32MultiArray, '~/duty', 10)
            self.create_subscription(Twist, 'cmd_vel', self._on_cmd, 10)
            self.create_timer(1.0 / rate_hz, self._on_timer)
        except Exception:
            self._backend.stop()
            raise
        self.get_logger().info(
            f'max_duty_cycle={self._controller.max_duty_cycle:.2f} '
            f'max_duty_delta_per_sec={self._controller.max_duty_delta_per_sec:.2f} '
            f'cmd_vel_timeout_sec={self._controller.cmd_vel_timeout_sec:.2f} '
            f'control_rate_hz={rate_hz:.1f} dry_run={dry_run}'
        )

    def _now(self) -> float:
        return self.get_clock().now().nanoseconds * 1e-9

    def _on_cmd(self, msg: Twist) -> None:
        self._controller.set_command(msg.linear.x, msg.angular.z, self._now())

    def _publish_duty(self, output: DriveOutput) -> None:
        duty = Float32MultiArray()
        duty.data = [
            float(output.left.a),
            float(output.left.b),
            float(output.right.a),
            float(output.right.b),
        ]
        self._duty_pub.publish(duty)

    def _on_timer(self) -> None:
        output = self._controller.step(self._now())
        self._publish_duty(output)
        self._backend.write(output)

    def release(self) -> None:
        self._backend.stop()


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = MotorNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.release()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
