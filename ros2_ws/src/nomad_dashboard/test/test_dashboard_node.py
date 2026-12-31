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

"""DashboardNode teleop, E-STOP hold rejection, TF merge, and security diagnostics."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path
import time

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import TransformStamped, Twist
from nomad_dashboard.dashboard_node import DASHBOARD_DIAGNOSTIC_NAME, DashboardNode
import pytest
import rclpy
from rclpy.parameter import Parameter
from std_srvs.srv import SetBool
from tf2_msgs.msg import TFMessage


@pytest.fixture
def ros_context() -> Iterator[None]:
    """Start and stop rclpy around one DashboardNode test."""
    if not rclpy.ok():
        rclpy.init()
    yield
    rclpy.try_shutdown()


def _node(tmp_path: Path) -> DashboardNode:
    return DashboardNode(
        parameter_overrides=[
            Parameter('state_dir', Parameter.Type.STRING, str(tmp_path)),
            Parameter('port', Parameter.Type.INTEGER, 8787),
        ]
    )


def _tf(parent: str, child: str, x: float) -> TFMessage:
    item = TransformStamped()
    item.header.frame_id = parent
    item.child_frame_id = child
    item.transform.translation.x = x
    item.transform.rotation.w = 1.0
    msg = TFMessage()
    msg.transforms = [item]
    return msg


def _dynamic_frames(node: DashboardNode) -> dict[tuple[str, str], float]:
    for kind, payload in node.snapshot_messages():
        if kind == 'json' and payload.get('type') == 'tf':
            return {
                (item['parent'], item['child']): float(item['x']) for item in payload['dynamic']
            }
    raise AssertionError('snapshot is missing the TF payload')


def _spin_until(
    nodes: list[object],
    predicate,
    timeout_sec: float,
    *,
    heartbeat_node: DashboardNode | None = None,
    client_id: str = 'driver',
) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        if heartbeat_node is not None:
            heartbeat_node.handle_client_message(client_id, {'type': 'heartbeat'})
        if predicate():
            return True
        for node in nodes:
            rclpy.spin_once(node, timeout_sec=0.05)
    return predicate()


def test_hold_is_rejected_while_estop_is_latched(ros_context: None, tmp_path: Path) -> None:
    del ros_context
    node = _node(tmp_path)
    probe = rclpy.create_node('dashboard_hold_probe')
    twists: list[Twist] = []
    probe.create_subscription(Twist, '/cmd_vel', twists.append, 10)
    try:
        node.register_client('driver', object())
        claimed = node.handle_client_message('driver', {'type': 'claim'})
        assert claimed['ok'] is True
        held = node.handle_client_message(
            'driver',
            {'type': 'hold', 'linear_x': 0.4, 'angular_z': 0.0, 'speed_cap': 0.4},
        )
        assert held['type'] == 'ack'
        assert _spin_until(
            [node, probe],
            lambda: any(msg.linear.x > 0.1 for msg in twists),
            1.0,
            heartbeat_node=node,
        )
        node._estop_latched = True
        twists.clear()
        rejected = node.handle_client_message(
            'driver',
            {'type': 'hold', 'linear_x': 0.4, 'angular_z': 0.0, 'speed_cap': 0.4},
        )
        assert rejected == {'type': 'error', 'reason': 'estop latched'}
        zeroed = _spin_until(
            [node, probe],
            lambda: bool(twists) and abs(twists[-1].linear.x) < 1e-6,
            1.0,
        )
        assert zeroed, [msg.linear.x for msg in twists]
    finally:
        node.destroy_node()
        probe.destroy_node()


def test_halt_drive_clears_a_held_command(ros_context: None, tmp_path: Path) -> None:
    del ros_context
    node = _node(tmp_path)
    probe = rclpy.create_node('dashboard_halt_probe')
    twists: list[Twist] = []
    probe.create_subscription(Twist, '/cmd_vel', twists.append, 10)
    try:
        node.register_client('driver', object())
        node.handle_client_message('driver', {'type': 'claim'})
        node.handle_client_message(
            'driver',
            {'type': 'hold', 'linear_x': 0.4, 'angular_z': 0.0, 'speed_cap': 0.4},
        )
        assert _spin_until(
            [node, probe],
            lambda: any(msg.linear.x > 0.1 for msg in twists),
            1.0,
            heartbeat_node=node,
        )
        twists.clear()
        node.halt_drive()
        assert _spin_until(
            [node, probe],
            lambda: bool(twists) and abs(twists[-1].linear.x) < 1e-6,
            1.0,
        )
        node.handle_client_message('driver', {'type': 'heartbeat'})
        time.sleep(0.15)
        rclpy.spin_once(node, timeout_sec=0.1)
        rclpy.spin_once(probe, timeout_sec=0.1)
        assert abs(twists[-1].linear.x) < 1e-6
    finally:
        node.destroy_node()
        probe.destroy_node()


def test_dynamic_tf_merges_by_parent_and_child(ros_context: None, tmp_path: Path) -> None:
    del ros_context
    node = _node(tmp_path)
    try:
        node._on_tf(_tf('odom', 'base_footprint', 1.0))
        node._on_tf(_tf('map', 'odom', 2.0))
        frames = _dynamic_frames(node)
        assert frames[('odom', 'base_footprint')] == pytest.approx(1.0)
        assert frames[('map', 'odom')] == pytest.approx(2.0)
        node._on_tf(_tf('odom', 'base_footprint', 3.0))
        frames = _dynamic_frames(node)
        assert frames[('odom', 'base_footprint')] == pytest.approx(3.0)
        assert frames[('map', 'odom')] == pytest.approx(2.0)
    finally:
        node.destroy_node()


def test_security_diagnostics_stamp_and_active_lockout(ros_context: None, tmp_path: Path) -> None:
    del ros_context
    node = _node(tmp_path)
    probe = rclpy.create_node('dashboard_diag_probe')
    received: list[DiagnosticArray] = []
    probe.create_subscription(DiagnosticArray, '/diagnostics', received.append, 10)
    try:
        node._publish_security_diagnostics()
        assert _spin_until([node, probe], lambda: bool(received), 1.0)
        first = received[-1]
        assert first.header.stamp.sec != 0 or first.header.stamp.nanosec != 0
        status = first.status[0]
        assert status.name == DASHBOARD_DIAGNOSTIC_NAME
        assert status.level == DiagnosticStatus.OK
        for _ in range(5):
            node.gate.record_failure('peer-lock', 'test')
        received.clear()
        node._publish_security_diagnostics()
        assert _spin_until([node, probe], lambda: bool(received), 1.0)
        locked = received[-1].status[0]
        assert locked.level == DiagnosticStatus.WARN
        values = {item.key: item.value for item in locked.values}
        assert values['active_lockouts'] == '1'
        assert int(values['lockout']) >= 1
    finally:
        node.destroy_node()
        probe.destroy_node()


def test_hold_is_rejected_while_estop_engage_is_pending(ros_context: None, tmp_path: Path) -> None:
    del ros_context
    node = _node(tmp_path)
    try:
        node.register_client('driver', object())
        claimed = node.handle_client_message('driver', {'type': 'claim'})
        assert claimed['ok'] is True
        node._estop_engage_pending = True
        rejected = node.handle_client_message(
            'driver',
            {'type': 'hold', 'linear_x': 0.4, 'angular_z': 0.0, 'speed_cap': 0.4},
        )
        assert rejected == {'type': 'error', 'reason': 'estop latched'}
    finally:
        node.destroy_node()


def test_cli_estop_diagnostics_halt_a_held_drive(ros_context: None, tmp_path: Path) -> None:
    del ros_context
    node = _node(tmp_path)
    probe = rclpy.create_node('dashboard_cli_estop_probe')
    twists: list[Twist] = []
    probe.create_subscription(Twist, '/cmd_vel', twists.append, 10)
    try:
        node.register_client('driver', object())
        node.handle_client_message('driver', {'type': 'claim'})
        node.handle_client_message(
            'driver',
            {'type': 'hold', 'linear_x': 0.4, 'angular_z': 0.0, 'speed_cap': 0.4},
        )
        assert _spin_until(
            [node, probe],
            lambda: any(msg.linear.x > 0.1 for msg in twists),
            1.0,
            heartbeat_node=node,
        )
        twists.clear()
        status = DiagnosticStatus()
        status.name = 'nomad_motor_driver: drive'
        status.values = [KeyValue(key='estop_latched', value='true')]
        msg = DiagnosticArray()
        msg.status = [status]
        node._on_diagnostics(msg)
        assert node._guard.driver_id == 'driver'
        # Heartbeats stay fresh, so a missing halt cannot hide behind the 0.30 s deadman.
        assert _spin_until(
            [node, probe],
            lambda: bool(twists) and abs(twists[-1].linear.x) < 1e-6,
            0.15,
            heartbeat_node=node,
        )
        node.handle_client_message('driver', {'type': 'heartbeat'})
        time.sleep(0.15)
        rclpy.spin_once(node, timeout_sec=0.1)
        rclpy.spin_once(probe, timeout_sec=0.1)
        assert abs(twists[-1].linear.x) < 1e-6
    finally:
        node.destroy_node()
        probe.destroy_node()


class _PendingFuture:
    """rclpy future stand-in that never completes."""

    def add_done_callback(self, callback: object) -> None:
        del callback


class _TimeoutEstopClient:
    """E-STOP client whose service call stays pending until the dashboard times out."""

    def __init__(self) -> None:
        self.removed: object | None = None
        self.future = _PendingFuture()

    def service_is_ready(self) -> bool:
        return True

    def wait_for_service(self, timeout_sec: float) -> bool:
        del timeout_sec
        return True

    def call_async(self, request: SetBool.Request) -> _PendingFuture:
        del request
        return self.future

    def remove_pending_request(self, future: object) -> None:
        self.removed = future


def test_estop_timeout_drops_the_pending_request(ros_context: None, tmp_path: Path) -> None:
    del ros_context
    node = _node(tmp_path)
    client = _TimeoutEstopClient()
    node._estop_client = client  # type: ignore[assignment]
    try:
        reply = asyncio.run(node.call_estop(True))
        assert reply['ok'] is False
        assert reply['reason'] == 'estop call timed out'
        assert client.removed is client.future
        assert node._estop_engage_pending is False
    finally:
        node.destroy_node()


class _ControlledFuture:
    """rclpy future stand-in completed manually by the test."""

    def __init__(self) -> None:
        self._callbacks: list[object] = []
        self._result: SetBool.Response | None = None
        self._done = False

    def add_done_callback(self, callback: object) -> None:
        if self._done and callable(callback):
            callback(self)
        else:
            self._callbacks.append(callback)

    def finish(self, response: SetBool.Response) -> None:
        self._result = response
        self._done = True
        for callback in list(self._callbacks):
            if callable(callback):
                callback(self)

    def result(self) -> SetBool.Response | None:
        return self._result


class _ScriptedEstopClient:
    """E-STOP client whose first call stays pending until the test releases it."""

    def __init__(self) -> None:
        self.calls: list[bool] = []
        self.futures: list[_ControlledFuture] = []

    def service_is_ready(self) -> bool:
        return True

    def wait_for_service(self, timeout_sec: float) -> bool:
        del timeout_sec
        return True

    def call_async(self, request: SetBool.Request) -> _ControlledFuture:
        self.calls.append(bool(request.data))
        future = _ControlledFuture()
        self.futures.append(future)
        if len(self.futures) > 1:
            response = SetBool.Response()
            response.success = True
            response.message = 'ok'
            future.finish(response)
        return future

    def remove_pending_request(self, future: object) -> None:
        del future


def test_estop_engage_halts_before_slow_release_and_aborts_queued_release(
    ros_context: None, tmp_path: Path
) -> None:
    del ros_context
    node = _node(tmp_path)
    client = _ScriptedEstopClient()
    node._estop_client = client  # type: ignore[assignment]
    try:
        node.register_client('driver', object())
        node.handle_client_message('driver', {'type': 'claim'})
        node.handle_client_message(
            'driver',
            {'type': 'hold', 'linear_x': 0.4, 'angular_z': 0.0, 'speed_cap': 0.4},
        )

        async def _scenario() -> None:
            slow_release = asyncio.create_task(node.call_estop(False))
            await asyncio.sleep(0.01)
            assert client.calls == [False]

            queued_release = asyncio.create_task(node.call_estop(False))
            await asyncio.sleep(0.01)

            engage_task = asyncio.create_task(node.call_estop(True))
            await asyncio.sleep(0.01)

            assert node._estop_engage_pending is True
            hold_reply = node.handle_client_message(
                'driver',
                {'type': 'hold', 'linear_x': 0.4, 'angular_z': 0.0, 'speed_cap': 0.4},
            )
            assert hold_reply == {'type': 'error', 'reason': 'estop latched'}

            response = SetBool.Response()
            response.success = True
            response.message = 'released'
            client.futures[0].finish(response)

            _first_rel, second_rel, engage_reply = await asyncio.gather(
                slow_release, queued_release, engage_task
            )
            assert second_rel['ok'] is False
            assert engage_reply['ok'] is True
            assert client.calls == [False, True]
            assert node._estop_latched is True
            assert node._estop_engage_pending is False

        asyncio.run(_scenario())
    finally:
        node.destroy_node()
