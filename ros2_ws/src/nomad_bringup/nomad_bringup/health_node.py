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

"""Publish Pi 5 host and TF health on ``/diagnostics`` at 1 Hz."""

from __future__ import annotations

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from nomad_bringup.health_eval import (
    ERROR,
    evaluate_host,
    evaluate_tf,
    HOST_DIAGNOSTIC_NAME,
    HostReader,
    OK,
    PI5_HARDWARE_ID,
    TF_DIAGNOSTIC_NAME,
    TfSample,
    WARN,
)
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from tf2_ros import Buffer, TransformException, TransformListener

_DIAGNOSTICS_QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=10,
)
# rclpy DiagnosticStatus.level is a byte field, not a Python int.
_STATUS_LEVEL = {
    OK: DiagnosticStatus.OK,
    WARN: DiagnosticStatus.WARN,
    ERROR: DiagnosticStatus.ERROR,
}


def _status(
    name: str,
    evaluated_level: int,
    message: str,
    values: tuple[tuple[str, str], ...],
) -> DiagnosticStatus:
    status = DiagnosticStatus()
    status.name = name
    status.hardware_id = PI5_HARDWARE_ID
    status.level = _STATUS_LEVEL[evaluated_level]
    status.message = message
    pairs: list[KeyValue] = []
    for key, value in values:
        item = KeyValue()
        item.key = key
        item.value = value
        pairs.append(item)
    status.values = pairs
    return status


class HealthNode(Node):
    """1 Hz diagnostics emitter for Pi 5 host metrics and TF freshness."""

    def __init__(
        self,
        *,
        host_reader: HostReader | None = None,
        parameter_overrides: list[object] | None = None,
    ) -> None:
        super().__init__('nomad_health', parameter_overrides=parameter_overrides)
        self.declare_parameter('use_slam', False)
        self._host_reader = host_reader if host_reader is not None else HostReader()
        self._steady_clock = Clock(clock_type=ClockType.STEADY_TIME)
        self._tf_buffer = Buffer()
        self._tf_listener = TransformListener(self._tf_buffer, self, spin_thread=False)
        self._diagnostics_pub = self.create_publisher(
            DiagnosticArray, '/diagnostics', _DIAGNOSTICS_QOS
        )
        self.create_timer(1.0, self._on_timer, clock=self._steady_clock)

    def _use_slam(self) -> bool:
        value = self.get_parameter('use_slam').value
        return bool(value)

    def _lookup_tf(self) -> TfSample:
        laser_ok = False
        try:
            self._tf_buffer.lookup_transform('base_link', 'laser_frame', Time())
            laser_ok = True
        except TransformException:
            laser_ok = False

        odom_age: float | None = None
        try:
            transform = self._tf_buffer.lookup_transform('odom', 'base_footprint', Time())
            stamp = Time.from_msg(transform.header.stamp)
            age = (self.get_clock().now() - stamp).nanoseconds * 1e-9
            odom_age = age if age >= 0.0 else 0.0
        except TransformException:
            odom_age = None
        return TfSample(laser_tf_ok=laser_ok, odom_tf_age_sec=odom_age)

    def _on_timer(self) -> None:
        host = evaluate_host(self._host_reader.sample())
        tf_status = evaluate_tf(self._lookup_tf(), use_slam=self._use_slam())
        array = DiagnosticArray()
        array.header.stamp = self.get_clock().now().to_msg()
        array.status = [
            _status(HOST_DIAGNOSTIC_NAME, host.level, host.message, host.values),
            _status(TF_DIAGNOSTIC_NAME, tf_status.level, tf_status.message, tf_status.values),
        ]
        self._diagnostics_pub.publish(array)


def main(args: list[str] | None = None) -> None:
    """Spin the health node until interrupted."""
    rclpy.init(args=args)
    node = HealthNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
