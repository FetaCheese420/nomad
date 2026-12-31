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
Serve the NOMAD dashboard and a fixed-allowlist WebSocket bridge.

The browser never names a topic or a service. ``/scan`` is streamed as compact
binary. Drive commands go through :class:`TeleopGuard`. E-STOP is the only
service call, and it is hard-wired to ``/nomad_motor_driver/estop``. Any paired
client may engage it. Only the active driver may release it.
"""

from __future__ import annotations

import asyncio
from contextlib import suppress
import json
from pathlib import Path
import threading
from typing import Any

from aiohttp import web
from ament_index_python.packages import get_package_share_directory, PackageNotFoundError
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import Twist
from nomad_dashboard.auth import default_state_dir, parse_extra_origins, SessionGate
from nomad_dashboard.bridge import (
    ALLOWED_TOPICS,
    authorize_estop,
    CMD_VEL_TOPIC,
    diag_level,
    DIAGNOSTICS_TOPIC,
    DUTY_TOPIC,
    ESTOP_SERVICE,
    SCAN_TOPIC,
    TF_STATIC_TOPIC,
    TF_TOPIC,
)
from nomad_dashboard.http_app import build_app
from nomad_dashboard.safety import (
    CMD_PUBLISH_PERIOD_SEC,
    DEFAULT_SPEED_CAP,
    HEARTBEAT_PERIOD_SEC,
    HEARTBEAT_TIMEOUT_SEC,
    MAX_NORMALIZED_CMD,
    TeleopGuard,
)
from nomad_dashboard.scan_codec import encode_scan
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.exceptions import InvalidHandle
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.subscription import RCLError
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Float32MultiArray
from std_srvs.srv import SetBool
from tf2_msgs.msg import TFMessage

# Bind all interfaces so a Mac and a phone can open the page on home Wi-Fi or
# Tailscale. This is not an invitation to port-forward. Docs forbid internet
# exposure. Pairing still gates the WebSocket.
DEFAULT_BIND = '0.0.0.0'  # noqa: S104  # nosec B104
DEFAULT_PORT = 8787
DASHBOARD_DIAGNOSTIC_NAME = 'nomad_dashboard: security'
DASHBOARD_HARDWARE_ID = 'nomad/dashboard'

_SCAN_QOS = QoSProfile(
    reliability=ReliabilityPolicy.BEST_EFFORT,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=5,
)
_DIAGNOSTICS_QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=10,
)
_DUTY_QOS = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
_CMD_VEL_QOS = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE)
_TF_QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=100,
)
_TF_STATIC_QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    history=HistoryPolicy.KEEP_LAST,
    depth=100,
)

# Provisional URDF envelope from nomad.urdf.xacro. Not an as-built measurement.
FOOTPRINT_LENGTH_M = 0.225
FOOTPRINT_WIDTH_M = 0.220


def resolve_web_root() -> Path:
    """Return the installed or source tree directory that holds the frontend."""
    try:
        share = Path(get_package_share_directory('nomad_dashboard'))
        installed = share / 'web'
        if installed.is_dir():
            return installed
    except PackageNotFoundError:
        pass
    source = Path(__file__).resolve().parents[1] / 'web'
    if source.is_dir():
        return source
    raise FileNotFoundError('nomad_dashboard web assets are missing')


class DashboardNode(Node):
    """rclpy node that owns the allowlisted subscriptions and ``/cmd_vel``."""

    def __init__(self, *, parameter_overrides: list[Parameter] | None = None) -> None:
        super().__init__('nomad_dashboard', parameter_overrides=parameter_overrides)
        self.declare_parameter('bind', DEFAULT_BIND)
        self.declare_parameter('port', DEFAULT_PORT)
        self.declare_parameter('origins', '')
        self.declare_parameter('state_dir', '')
        self._bind = str(self.get_parameter('bind').value)
        self._port = int(self.get_parameter('port').value)
        if not 1 <= self._port <= 65535:
            raise ValueError(f'port must be in [1, 65535], got {self._port}')
        origins = parse_extra_origins(str(self.get_parameter('origins').value))
        state_raw = str(self.get_parameter('state_dir').value).strip()
        state_dir = Path(state_raw) if state_raw else default_state_dir()
        self.gate = SessionGate(state_dir, port=self._port, extra_origins=origins)

        self._steady = Clock(clock_type=ClockType.STEADY_TIME)
        self._guard = TeleopGuard()
        self._lock = threading.Lock()
        self._ws_clients: dict[str, web.WebSocketResponse] = {}
        self._latest_scan: bytes | None = None
        self._latest_diag: dict[str, Any] | None = None
        self._diag_by_name: dict[str, dict[str, Any]] = {}
        self._latest_duty: list[float] | None = None
        self._tf_static: list[dict[str, Any]] = []
        self._tf_dynamic: list[dict[str, Any]] = []
        self._scan_times: list[float] = []
        self._estop_latched = False
        self._estop_engage_pending = False
        self._estop_engage_waiters = 0
        self._estop_engage_seq = 0
        self._estop_lock = threading.Lock()
        self._estop_call_lock: asyncio.Lock | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

        self._cmd_pub = self.create_publisher(Twist, CMD_VEL_TOPIC, _CMD_VEL_QOS)
        self._diag_pub = self.create_publisher(
            DiagnosticArray, DIAGNOSTICS_TOPIC, _DIAGNOSTICS_QOS
        )
        self._estop_client = self.create_client(SetBool, ESTOP_SERVICE)
        self.create_subscription(LaserScan, SCAN_TOPIC, self._on_scan, _SCAN_QOS)
        self.create_subscription(
            DiagnosticArray, DIAGNOSTICS_TOPIC, self._on_diagnostics, _DIAGNOSTICS_QOS
        )
        self.create_subscription(Float32MultiArray, DUTY_TOPIC, self._on_duty, _DUTY_QOS)
        self.create_subscription(TFMessage, TF_TOPIC, self._on_tf, _TF_QOS)
        self.create_subscription(TFMessage, TF_STATIC_TOPIC, self._on_tf_static, _TF_STATIC_QOS)
        self.create_timer(CMD_PUBLISH_PERIOD_SEC, self._on_cmd_timer, clock=self._steady)
        self.create_timer(1.0, self._publish_security_diagnostics, clock=self._steady)

        self.get_logger().info(
            f'dashboard bind={self._bind} port={self._port} '
            f'heartbeat_timeout_sec={HEARTBEAT_TIMEOUT_SEC:.2f} '
            f'origins={len(self.gate.allowed_origins())}'
        )

    @property
    def bind(self) -> str:
        """HTTP bind address."""
        return self._bind

    @property
    def port(self) -> int:
        """HTTP port."""
        return self._port

    def attach_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Remember the aiohttp loop so ROS callbacks can schedule broadcasts."""
        self._loop = loop

    def now(self) -> float:
        """Monotonic seconds for the teleop heartbeat."""
        return self._steady.now().nanoseconds * 1e-9

    def hello_payload(self, client_id: str) -> dict[str, Any]:
        """Session snapshot sent after a successful WebSocket handshake."""
        with self._lock:
            role = self._guard.role_for(client_id)
            driver = self._guard.driver_id
        return {
            'type': 'hello',
            'role': role,
            'driver': driver is not None,
            'heartbeat_period_sec': HEARTBEAT_PERIOD_SEC,
            'heartbeat_timeout_sec': HEARTBEAT_TIMEOUT_SEC,
            'default_speed_cap': DEFAULT_SPEED_CAP,
            'max_speed_cap': MAX_NORMALIZED_CMD,
            'footprint_length_m': FOOTPRINT_LENGTH_M,
            'footprint_width_m': FOOTPRINT_WIDTH_M,
            'allowed_topics': sorted(ALLOWED_TOPICS),
        }

    def register_client(self, client_id: str, ws: web.WebSocketResponse) -> dict[str, Any]:
        """Add an observer and return the hello payload."""
        with self._lock:
            self._guard.add_client(client_id)
            self._ws_clients[client_id] = ws
        return self.hello_payload(client_id)

    def unregister_client(self, client_id: str) -> None:
        """Drop a client. A driving disconnect publishes zero and leaves E-STOP latched."""
        with self._lock:
            self._guard.remove_client(client_id)
            self._ws_clients.pop(client_id, None)
            tick = self._guard.tick(self.now())
        if tick.publish:
            self._publish_twist(tick.linear_x, tick.angular_z)
        self._broadcast_json(self._status_payload())

    def handle_client_message(self, client_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Apply one allowlisted client message. Unknown types are ignored."""
        kind = payload.get('type')
        now = self.now()
        if kind == 'claim':
            with self._lock:
                ok, reason = self._guard.claim(client_id)
            return {'type': 'claim_result', 'ok': ok, 'reason': reason, **self._role_fields()}
        if kind == 'release_drive':
            with self._lock:
                self._guard.release_drive(client_id)
                tick = self._guard.tick(now)
            if tick.publish:
                self._publish_twist(tick.linear_x, tick.angular_z)
            return {'type': 'status', **self._status_fields()}
        if kind == 'hold':
            with self._lock:
                if self._estop_latched or self._estop_engage_pending:
                    driver = self._guard.driver_id
                    if driver is not None:
                        self._guard.stop_hold(driver)
                    tick = self._guard.tick(now)
                    latched = True
                else:
                    latched = False
                    self._guard.set_hold(
                        client_id,
                        payload.get('linear_x'),
                        payload.get('angular_z'),
                        payload.get('speed_cap', DEFAULT_SPEED_CAP),
                        now,
                    )
                    tick = self._guard.tick(now)
            if latched:
                if tick.publish:
                    self._publish_twist(tick.linear_x, tick.angular_z)
                else:
                    self.publish_zero()
                return {'type': 'error', 'reason': 'estop latched'}
            if tick.publish:
                self._publish_twist(tick.linear_x, tick.angular_z)
            return {'type': 'ack'}
        if kind == 'heartbeat':
            with self._lock:
                self._guard.heartbeat(client_id, now)
            return {'type': 'ack'}
        if kind == 'stop':
            with self._lock:
                self._guard.stop_hold(client_id)
                tick = self._guard.tick(now)
            if tick.publish:
                self._publish_twist(tick.linear_x, tick.angular_z)
            return {'type': 'status', **self._status_fields()}
        return {'type': 'error', 'reason': 'unknown message type'}

    def snapshot_messages(self) -> list[tuple[str, Any]]:
        """Return the latest scan, diagnostics, duty, and TF for a new client."""
        messages: list[tuple[str, Any]] = []
        with self._lock:
            scan = self._latest_scan
            diag = self._latest_diag
            duty = self._latest_duty
            tf_static = list(self._tf_static)
            tf_dynamic = list(self._tf_dynamic)
        if scan is not None:
            messages.append(('bytes', scan))
        if diag is not None:
            messages.append(('json', diag))
        if duty is not None:
            messages.append(('json', {'type': 'duty', 'values': duty}))
        messages.append(('json', {'type': 'tf', 'static': tf_static, 'dynamic': tf_dynamic}))
        messages.append(('json', self._status_payload()))
        return messages

    def _role_fields(self) -> dict[str, Any]:
        with self._lock:
            driver = self._guard.driver_id
        return {'driver_present': driver is not None}

    def _status_fields(self) -> dict[str, Any]:
        with self._lock:
            driver = self._guard.driver_id
            scan_hz = self._scan_hz_locked()
            latched = self._estop_latched or self._estop_engage_pending
            diag = self._latest_diag
        dry_run = None
        temp = None
        rssi = None
        if isinstance(diag, dict):
            for status in diag.get('statuses', []):
                values = status.get('values', {})
                if status.get('name') == 'nomad_motor_driver: drive':
                    dry_run = values.get('dry_run')
                if status.get('name') == 'nomad_health: pi5_host':
                    temp = values.get('soc_temp_c')
                    rssi = values.get('wifi_rssi_dbm')
        return {
            'driver_present': driver is not None,
            'dry_run': dry_run,
            'estop_latched': 'true' if latched else 'false',
            'soc_temp_c': temp,
            'wifi_rssi_dbm': rssi,
            'battery': 'not measured',
            'scan_hz': scan_hz,
        }

    def _status_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {'type': 'status'}
        payload.update(self._status_fields())
        with self._lock:
            roles = {cid: self._guard.role_for(cid) for cid in self._ws_clients}
        payload['roles'] = roles
        return payload

    def _scan_hz_locked(self) -> float | None:
        if len(self._scan_times) < 2:
            return None
        elapsed = self._scan_times[-1] - self._scan_times[0]
        if elapsed <= 0.0:
            return None
        return (len(self._scan_times) - 1) / elapsed

    def _on_scan(self, msg: LaserScan) -> None:
        payload = encode_scan(
            msg.ranges,
            angle_min=float(msg.angle_min),
            angle_increment=float(msg.angle_increment),
            range_min=float(msg.range_min),
            range_max=float(msg.range_max),
        )
        now = self.now()
        with self._lock:
            self._latest_scan = payload
            self._scan_times.append(now)
            cutoff = now - 2.0
            self._scan_times = [stamp for stamp in self._scan_times if stamp >= cutoff]
        self._broadcast_bytes(payload)

    def _on_diagnostics(self, msg: DiagnosticArray) -> None:
        statuses = []
        for status in msg.status:
            statuses.append(
                {
                    'name': status.name,
                    'level': diag_level(status.level),
                    'message': status.message,
                    'hardware_id': status.hardware_id,
                    'values': {item.key: item.value for item in status.values},
                }
            )
        became_latched = False
        with self._lock:
            for status in statuses:
                self._diag_by_name[str(status['name'])] = status
                if status.get('name') == 'nomad_motor_driver: drive':
                    estop = status.get('values', {}).get('estop_latched')
                    if estop in {'true', 'false', True, False}:
                        latched = estop in {'true', True}
                        became_latched = latched and not self._estop_latched
                        self._estop_latched = latched
            merged = [self._diag_by_name[name] for name in sorted(self._diag_by_name)]
            payload = {'type': 'diagnostics', 'statuses': merged}
            self._latest_diag = payload
        if became_latched:
            self.halt_drive()
        self._broadcast_json(payload)
        self._broadcast_json(self._status_payload())

    def _on_duty(self, msg: Float32MultiArray) -> None:
        values = [float(value) for value in msg.data]
        with self._lock:
            self._latest_duty = values
        self._broadcast_json({'type': 'duty', 'values': values})

    def _tf_entry(self, transform: Any) -> dict[str, Any]:
        translation = transform.transform.translation
        rotation = transform.transform.rotation
        return {
            'parent': transform.header.frame_id,
            'child': transform.child_frame_id,
            'x': float(translation.x),
            'y': float(translation.y),
            'z': float(translation.z),
            'qx': float(rotation.x),
            'qy': float(rotation.y),
            'qz': float(rotation.z),
            'qw': float(rotation.w),
        }

    def _on_tf(self, msg: TFMessage) -> None:
        entries = [self._tf_entry(item) for item in msg.transforms]
        with self._lock:
            known = {(item['parent'], item['child']): item for item in self._tf_dynamic}
            for item in entries:
                known[(item['parent'], item['child'])] = item
            self._tf_dynamic = list(known.values())
            static = list(self._tf_static)
            dynamic = list(self._tf_dynamic)
        self._broadcast_json({'type': 'tf', 'static': static, 'dynamic': dynamic})

    def _on_tf_static(self, msg: TFMessage) -> None:
        entries = [self._tf_entry(item) for item in msg.transforms]
        with self._lock:
            known = {(item['parent'], item['child']): item for item in self._tf_static}
            for item in entries:
                known[(item['parent'], item['child'])] = item
            self._tf_static = list(known.values())
            static = list(self._tf_static)
            dynamic = list(self._tf_dynamic)
        self._broadcast_json({'type': 'tf', 'static': static, 'dynamic': dynamic})

    def _on_cmd_timer(self) -> None:
        with self._lock:
            tick = self._guard.tick(self.now())
        if tick.publish:
            self._publish_twist(tick.linear_x, tick.angular_z)

    def _publish_security_diagnostics(self) -> None:
        summary = self.gate.audit_summary()
        status = DiagnosticStatus()
        status.name = DASHBOARD_DIAGNOSTIC_NAME
        status.hardware_id = DASHBOARD_HARDWARE_ID
        active = self.gate.active_lockout_count()
        status.level = DiagnosticStatus.WARN if active else DiagnosticStatus.OK
        status.message = 'lockout active' if active else 'paired'
        values = []
        for key, value in summary.items():
            item = KeyValue()
            item.key = key
            item.value = value
            values.append(item)
        active_item = KeyValue()
        active_item.key = 'active_lockouts'
        active_item.value = str(active)
        values.append(active_item)
        status.values = values
        array = DiagnosticArray()
        array.header.stamp = self.get_clock().now().to_msg()
        array.status = [status]
        self._diag_pub.publish(array)

    def _publish_twist(self, linear_x: float, angular_z: float) -> None:
        msg = Twist()
        msg.linear.x = float(linear_x)
        msg.angular.z = float(angular_z)
        self._cmd_pub.publish(msg)

    def publish_zero(self) -> None:
        """Publish a single zero twist. Used on shutdown."""
        if not rclpy.ok():
            return
        with suppress(InvalidHandle, RCLError):
            self._publish_twist(0.0, 0.0)

    def authorize_client_estop(self, client_id: str, engage: bool) -> tuple[bool, str]:
        """Engage is open to every paired client. Release is limited to the active driver."""
        with self._lock:
            driver = self._guard.driver_id
        return authorize_estop(client_id, driver, engage)

    def halt_drive(self) -> None:
        """Stop any held command and publish zero. Used on E-STOP engage and release."""
        with self._lock:
            driver = self._guard.driver_id
            if driver is not None:
                self._guard.stop_hold(driver)
            tick = self._guard.tick(self.now())
        if tick.publish:
            self._publish_twist(tick.linear_x, tick.angular_z)
        else:
            self.publish_zero()

    async def call_estop(self, engage: bool) -> dict[str, Any]:
        """Call the hard-wired motor E-STOP service. The browser cannot pick a name."""
        if self._estop_call_lock is None:
            self._estop_call_lock = asyncio.Lock()
        if engage:
            with self._lock:
                self._estop_engage_waiters += 1
                self._estop_engage_seq += 1
                self._estop_engage_pending = True
            self.halt_drive()
            try:
                async with self._estop_call_lock:
                    return await self._call_estop_locked(True)
            finally:
                with self._lock:
                    self._estop_engage_waiters = max(0, self._estop_engage_waiters - 1)
                    self._estop_engage_pending = self._estop_engage_waiters > 0
        with self._lock:
            if self._estop_engage_pending:
                return {
                    'type': 'estop_result',
                    'ok': False,
                    'reason': 'estop engage pending',
                    'engage': False,
                }
            release_seq = self._estop_engage_seq
        async with self._estop_call_lock:
            with self._lock:
                if self._estop_engage_pending or self._estop_engage_seq != release_seq:
                    return {
                        'type': 'estop_result',
                        'ok': False,
                        'reason': 'estop engage superseded release',
                        'engage': False,
                    }
            return await self._call_estop_locked(False)

    async def _call_estop_locked(self, engage: bool) -> dict[str, Any]:
        if not self._estop_client.service_is_ready():
            ready = await asyncio.to_thread(self._wait_for_estop_service, 0.2)
            if not ready:
                return {
                    'type': 'estop_result',
                    'ok': False,
                    'reason': 'estop service unavailable',
                }
        request = SetBool.Request()
        request.data = engage
        loop = asyncio.get_running_loop()
        done: asyncio.Future[Any] = loop.create_future()

        def _complete(fut: Any) -> None:
            def _finish() -> None:
                if not done.done():
                    done.set_result(fut)

            with suppress(RuntimeError):
                loop.call_soon_threadsafe(_finish)

        with self._estop_lock:
            future = self._estop_client.call_async(request)
            future.add_done_callback(_complete)
        try:
            completed = await asyncio.wait_for(done, timeout=1.0)
        except TimeoutError:
            with suppress(Exception):
                self._estop_client.remove_pending_request(future)
            return {'type': 'estop_result', 'ok': False, 'reason': 'estop call timed out'}
        result = completed.result()
        if result is None:
            return {'type': 'estop_result', 'ok': False, 'reason': 'estop call timed out'}
        if result.success:
            with self._lock:
                self._estop_latched = engage
            if engage:
                self.halt_drive()
        return {
            'type': 'estop_result',
            'ok': bool(result.success),
            'reason': result.message,
            'engage': engage,
        }

    def _wait_for_estop_service(self, timeout_sec: float) -> bool:
        with self._estop_lock:
            return bool(self._estop_client.wait_for_service(timeout_sec=timeout_sec))

    def _broadcast_json(self, payload: dict[str, Any]) -> None:
        loop = self._loop
        if loop is None:
            return
        text = json.dumps(payload, separators=(',', ':'))
        asyncio.run_coroutine_threadsafe(self._send_all(text=text), loop)

    def _broadcast_bytes(self, payload: bytes) -> None:
        loop = self._loop
        if loop is None:
            return
        asyncio.run_coroutine_threadsafe(self._send_all(data=payload), loop)

    async def _send_all(self, *, text: str | None = None, data: bytes | None = None) -> None:
        with self._lock:
            clients = list(self._ws_clients.values())
        for ws in clients:
            if ws.closed:
                continue
            try:
                if data is not None:
                    await ws.send_bytes(data)
                elif text is not None:
                    await ws.send_str(text)
            except ConnectionError:
                continue


async def _run_async(node: DashboardNode) -> None:
    loop = asyncio.get_running_loop()
    node.attach_loop(loop)
    app = build_app(node, resolve_web_root(), node.gate)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, node.bind, node.port)
    await site.start()
    node.get_logger().info(f'dashboard ready on port {node.port}')
    try:
        while rclpy.ok():
            await asyncio.sleep(0.2)
    finally:
        node.publish_zero()
        await runner.cleanup()


def main(args: list[str] | None = None) -> None:
    """Spin ROS in a worker thread and serve HTTP on the main thread."""
    rclpy.init(args=args)
    node = DashboardNode()
    spinner = threading.Thread(target=rclpy.spin, args=(node,), daemon=True)
    spinner.start()
    try:
        asyncio.run(_run_async(node))
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.publish_zero()
        node.destroy_node()
        rclpy.try_shutdown()
        spinner.join(timeout=1.0)


if __name__ == '__main__':
    main()
