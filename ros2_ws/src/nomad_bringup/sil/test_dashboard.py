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

"""SIL checks for dashboard E-STOP while holding and passive-observer revocation."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest

from aiohttp import ClientSession, WSMsgType
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import Twist
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
import launch_testing
from launch_testing.actions import ReadyToTest
import pytest
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from std_msgs.msg import Float32MultiArray

_DUTY_TOPIC = '/nomad_motor_driver/duty'
_CMD_QOS = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
_STATE_DIR = Path(tempfile.mkdtemp(prefix='nomad-dash-sil-'))
os.environ['NOMAD_DASHBOARD_STATE_DIR'] = str(_STATE_DIR)


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(('127.0.0.1', 0))
    port = int(sock.getsockname()[1])
    sock.close()
    return port


_PORT = _free_port()
_ORIGIN = f'http://127.0.0.1:{_PORT}'


async def _spin_until(predicate, timeout_sec: float) -> bool:
    deadline = time.monotonic() + timeout_sec
    while True:
        if predicate():
            return True
        remaining = deadline - time.monotonic()
        if remaining <= 0.0:
            return False
        await asyncio.sleep(min(0.05, remaining))


@pytest.mark.launch_test
def generate_test_description():
    """Start dry-run bringup with the dashboard bound to loopback."""
    share = get_package_share_directory('nomad_bringup')
    bringup = os.path.join(share, 'launch', 'bringup.launch.py')
    return LaunchDescription(
        [
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(bringup),
                launch_arguments={
                    'dry_run': 'true',
                    'use_lidar': 'false',
                    'use_slam': 'false',
                    'use_dashboard': 'true',
                    'dashboard_bind': '127.0.0.1',
                    'dashboard_port': str(_PORT),
                }.items(),
            ),
            ReadyToTest(),
        ]
    )


async def _recv_json(ws, timeout: float = 2.0) -> dict:
    msg = await ws.receive(timeout=timeout)
    assert msg.type == WSMsgType.TEXT
    payload = json.loads(msg.data)
    assert isinstance(payload, dict)
    return payload


async def _wait_http() -> None:
    deadline = time.monotonic() + 15.0
    last_error = 'dashboard HTTP did not start'
    while time.monotonic() < deadline:
        try:
            async with (
                ClientSession() as session,
                session.get(_ORIGIN + '/') as response,
            ):
                if response.status == 200:
                    return
                last_error = f'HTTP {response.status}'
        except Exception as exc:
            last_error = str(exc)
        await asyncio.sleep(0.2)
    raise AssertionError(last_error)


async def _pair(session: ClientSession, name: str):
    from nomad_dashboard.auth import SessionGate

    gate = SessionGate(_STATE_DIR, port=_PORT)
    code = gate.begin_pairing()
    ws = await session.ws_connect(_ORIGIN + '/ws', headers={'Origin': _ORIGIN})
    await ws.send_str(json.dumps({'type': 'pair', 'code': code, 'device_name': name}))
    paired = await _recv_json(ws)
    assert paired['type'] == 'pair_result'
    hello = await _recv_json(ws)
    assert hello['type'] == 'hello'
    return ws, gate


class TestDashboardSil(unittest.TestCase):
    """Drive the live dashboard against dry-run motors."""

    node: Node
    duties: list[tuple[float, list[float]]]
    twists: list[tuple[float, Twist]]
    _stop_spin: threading.Event
    _spin_thread: threading.Thread

    @classmethod
    def setUpClass(cls) -> None:
        rclpy.init()
        cls.node = rclpy.create_node('sil_dashboard_probe')
        cls.duties = []
        cls.twists = []
        cls.node.create_subscription(
            Float32MultiArray,
            _DUTY_TOPIC,
            lambda msg: cls.duties.append(
                (time.monotonic(), [float(value) for value in msg.data])
            ),
            50,
        )
        cls.node.create_subscription(
            Twist,
            '/cmd_vel',
            lambda msg: cls.twists.append((time.monotonic(), msg)),
            _CMD_QOS,
        )
        cls._stop_spin = threading.Event()
        cls._spin_thread = threading.Thread(target=cls._spin_probe, daemon=True)
        cls._spin_thread.start()

    @classmethod
    def _spin_probe(cls) -> None:
        while not cls._stop_spin.is_set() and rclpy.ok():
            try:
                rclpy.spin_once(cls.node, timeout_sec=0.05)
            except Exception:
                if cls._stop_spin.is_set() or not rclpy.ok():
                    return
                raise

    @classmethod
    def tearDownClass(cls) -> None:
        cls._stop_spin.set()
        cls._spin_thread.join(timeout=2.0)
        cls.node.destroy_node()
        rclpy.try_shutdown()

    def test_estop_while_holding_stays_stopped_after_release(self) -> None:
        async def _run() -> None:
            await _wait_http()
            async with ClientSession() as session:
                driver, _gate = await _pair(session, 'sil-driver')
                await driver.send_str(json.dumps({'type': 'claim'}))
                claimed = await _recv_json(driver)
                while claimed.get('type') != 'claim_result':
                    claimed = await _recv_json(driver)
                assert claimed['ok'] is True

                async def hold_loop(stop: asyncio.Event) -> None:
                    while not stop.is_set():
                        await driver.send_str(json.dumps({'type': 'heartbeat'}))
                        await driver.send_str(
                            json.dumps(
                                {
                                    'type': 'hold',
                                    'linear_x': 0.4,
                                    'angular_z': 0.0,
                                    'speed_cap': 0.4,
                                }
                            )
                        )
                        await asyncio.sleep(0.1)

                stop = asyncio.Event()
                holder = asyncio.create_task(hold_loop(stop))
                try:
                    moved = await _spin_until(
                        lambda: bool(self.duties) and max(self.duties[-1][1]) >= 0.08,
                        4.0,
                    )
                    assert moved, 'held drive never produced duty'
                    await driver.send_str(json.dumps({'type': 'estop', 'engage': True}))
                    engaged = await _recv_json(driver)
                    while engaged.get('type') != 'estop_result':
                        engaged = await _recv_json(driver)
                    assert engaged['ok'] is True
                    stop.set()
                    await holder
                    zeroed = await _spin_until(
                        lambda: bool(self.duties) and max(self.duties[-1][1]) <= 1e-3,
                        2.0,
                    )
                    assert zeroed, 'E-STOP did not zero duty'
                    await driver.send_str(
                        json.dumps(
                            {
                                'type': 'hold',
                                'linear_x': 0.4,
                                'angular_z': 0.0,
                                'speed_cap': 0.4,
                            }
                        )
                    )
                    rejected = None
                    reject_deadline = time.monotonic() + 1.0
                    while time.monotonic() < reject_deadline:
                        remaining = reject_deadline - time.monotonic()
                        msg = await driver.receive(timeout=max(0.1, remaining))
                        if msg.type != WSMsgType.TEXT:
                            continue
                        payload = json.loads(msg.data)
                        if payload.get('type') == 'ack':
                            raise AssertionError('hold was accepted while E-STOP was latched')
                        if payload.get('type') == 'error':
                            rejected = payload
                            break
                    assert rejected is not None, 'hold while E-STOP latched produced no error'
                    assert rejected.get('reason') == 'estop latched'
                    released_at = time.monotonic()
                    await driver.send_str(json.dumps({'type': 'estop', 'engage': False}))
                    released = await _recv_json(driver)
                    while released.get('type') != 'estop_result':
                        released = await _recv_json(driver)
                    assert released['ok'] is True
                    stopped = await _spin_until(
                        lambda: (
                            any(
                                stamp >= released_at and abs(msg.linear.x) < 1e-6
                                for stamp, msg in self.twists
                            )
                            and bool(self.duties)
                            and max(self.duties[-1][1]) <= 1e-3
                        ),
                        1.0,
                    )
                    assert stopped, (
                        'E-STOP release resumed drive: '
                        f'twist={self.twists[-1][1].linear.x if self.twists else None} '
                        f'duty={self.duties[-1][1] if self.duties else None}'
                    )
                    stay_zero_until = time.monotonic() + 0.4
                    while time.monotonic() < stay_zero_until:
                        await asyncio.sleep(0.05)
                        if self.duties:
                            assert max(self.duties[-1][1]) <= 1e-3
                        later = [
                            msg.linear.x for stamp, msg in self.twists if stamp >= released_at
                        ]
                        if later:
                            assert abs(later[-1]) < 1e-6
                    stop = asyncio.Event()
                    holder = asyncio.create_task(hold_loop(stop))
                    resumed = await _spin_until(
                        lambda: bool(self.duties) and max(self.duties[-1][1]) >= 0.08,
                        3.0,
                    )
                    assert resumed, 'a fresh hold after release did not move duty'
                finally:
                    stop.set()
                    if not holder.done():
                        holder.cancel()
                    await driver.close()

        asyncio.run(_run())

    def test_passive_observer_is_disconnected_after_revoke(self) -> None:
        async def _run() -> None:
            await _wait_http()
            async with ClientSession() as session:
                observer, gate = await _pair(session, 'sil-observer')
                devices = gate.list_devices()
                observer_ids = [item.device_id for item in devices if item.name == 'sil-observer']
                assert observer_ids
                assert gate.revoke(observer_ids[0]) is True
                deadline = time.monotonic() + 3.5
                revoked = False
                while time.monotonic() < deadline:
                    remaining = deadline - time.monotonic()
                    msg = await observer.receive(timeout=max(0.1, remaining))
                    if msg.type != WSMsgType.TEXT:
                        if msg.type in {WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR}:
                            break
                        continue
                    payload = json.loads(msg.data)
                    if payload.get('reason') == 'device revoked':
                        revoked = True
                        break
                assert revoked, 'passive observer stayed connected after revoke'
                closed = await observer.receive(timeout=1.0)
                assert closed.type in {WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR}

        asyncio.run(_run())


@launch_testing.post_shutdown_test()
class TestDashboardSilShutdown(unittest.TestCase):
    """Require a clean process exit after launch_testing stops the graph."""

    def test_exit_codes(self, proc_info) -> None:
        allowed = {0, -2, 130}
        failures: list[str] = []
        for info in proc_info:
            code = info.returncode
            if code not in allowed:
                failures.append(f'{info.process_name} exited with {code}')
        self.assertFalse(failures, '\n'.join(failures))
