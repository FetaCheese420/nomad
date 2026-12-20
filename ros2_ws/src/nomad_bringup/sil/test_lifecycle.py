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

"""Runtime check of bringup.launch.py configure -> inactive -> activate."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import time
import unittest

from launch import LaunchDescription
from launch_ros.actions import LifecycleNode
import launch_testing
from launch_testing.actions import ReadyToTest
from lifecycle_msgs.msg import State
from lifecycle_msgs.srv import GetState
import pytest
import rclpy
from rclpy.node import Node

_LAUNCH = Path(__file__).resolve().parents[1] / 'launch' / 'bringup.launch.py'


def _load_bringup_launch():
    """Load bringup.launch.py so the SIL test reuses its lifecycle handlers."""
    spec = importlib.util.spec_from_file_location('nomad_bringup_launch', _LAUNCH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'cannot load {_LAUNCH}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


@pytest.mark.launch_test
def generate_test_description():
    """Start a LifecycleNode with the same handler chain bringup uses for slam."""
    bringup = _load_bringup_launch()
    probe = LifecycleNode(
        package='nomad_bringup',
        executable='lifecycle_probe',
        name='lifecycle_probe',
        namespace='',
        output='screen',
    )
    activate, configure = bringup.make_configure_then_activate_handlers(
        probe,
        log_name='lifecycle_probe',
    )
    return LaunchDescription([probe, activate, configure, ReadyToTest()])


class TestLifecycleChain(unittest.TestCase):
    """Require the shared launch handlers to drive the probe to ACTIVE."""

    node: Node

    @classmethod
    def setUpClass(cls) -> None:
        rclpy.init()
        cls.node = rclpy.create_node('lifecycle_chain_probe')

    @classmethod
    def tearDownClass(cls) -> None:
        cls.node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

    def test_configure_then_activate_reaches_active(self) -> None:
        client = self.node.create_client(GetState, '/lifecycle_probe/get_state')
        self.assertTrue(
            client.wait_for_service(timeout_sec=15.0),
            'lifecycle_probe get_state service did not appear',
        )

        state = {'id': None}

        def poll() -> bool:
            if not client.service_is_ready():
                return False
            future = client.call_async(GetState.Request())
            rclpy.spin_until_future_complete(self.node, future, timeout_sec=1.0)
            if not future.done() or future.result() is None:
                return False
            state['id'] = future.result().current_state.id
            return state['id'] == State.PRIMARY_STATE_ACTIVE

        self.assertTrue(
            _spin_until(self.node, poll, 15.0),
            f'lifecycle_probe did not reach ACTIVE (last state id={state["id"]})',
        )


@launch_testing.post_shutdown_test()
class TestLifecycleShutdown(unittest.TestCase):
    """Require a clean process exit after launch_testing stops the graph."""

    def test_exit_codes(self, proc_info) -> None:
        allowed = {0, -2, 130}
        failures: list[str] = []
        for info in proc_info:
            code = info.returncode
            if code not in allowed:
                failures.append(f'{info.process_name} exited with {code}')
        self.assertFalse(failures, '\n'.join(failures))
