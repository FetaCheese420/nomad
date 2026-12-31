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

"""HTTP headers and WebSocket pairing, Origin, schema, lockout, and E-STOP roles."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import socket
import threading
import time
from typing import Any

from aiohttp import ClientSession, WSMsgType
from aiohttp.test_utils import unused_port
from nomad_dashboard import auth
from nomad_dashboard.auth import LOCKOUT_FAILURES, SessionGate
from nomad_dashboard.bridge import authorize_estop
from nomad_dashboard.http_app import build_app
from nomad_dashboard.safety import TeleopGuard
import pytest

WEB_ROOT = Path(__file__).resolve().parents[1] / 'web'


class StubNode:
    """Minimal dashboard node for HTTP tests. No ROS graph."""

    def __init__(self) -> None:
        self._guard = TeleopGuard()
        self._clients: dict[str, Any] = {}
        self.halt_calls = 0

    def register_client(self, client_id: str, ws: Any) -> dict[str, Any]:
        self._guard.add_client(client_id)
        self._clients[client_id] = ws
        return {
            'type': 'hello',
            'role': self._guard.role_for(client_id),
            'driver': self._guard.driver_id is not None,
        }

    def unregister_client(self, client_id: str) -> None:
        self._guard.remove_client(client_id)
        self._clients.pop(client_id, None)

    def snapshot_messages(self) -> list[tuple[str, Any]]:
        return [('json', self._status_payload())]

    def handle_client_message(self, client_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        kind = payload.get('type')
        if kind == 'claim':
            ok, reason = self._guard.claim(client_id)
            return {'type': 'claim_result', 'ok': ok, 'reason': reason}
        if kind == 'release_drive':
            self._guard.release_drive(client_id)
            return {'type': 'status', 'driver_present': self._guard.driver_id is not None}
        if kind in {'hold', 'heartbeat', 'stop'}:
            return {'type': 'ack'}
        return {'type': 'error', 'reason': 'unknown message type'}

    def authorize_client_estop(self, client_id: str, engage: bool) -> tuple[bool, str]:
        return authorize_estop(client_id, self._guard.driver_id, engage)

    def halt_drive(self) -> None:
        self.halt_calls += 1
        driver = self._guard.driver_id
        if driver is not None:
            self._guard.stop_hold(driver)

    async def call_estop(self, engage: bool) -> dict[str, Any]:
        return {
            'type': 'estop_result',
            'ok': True,
            'reason': 'latched' if engage else 'released',
            'engage': engage,
        }

    def _status_payload(self) -> dict[str, Any]:
        return {
            'type': 'status',
            'driver_present': self._guard.driver_id is not None,
            'roles': {cid: self._guard.role_for(cid) for cid in self._clients},
        }

    def _broadcast_json(self, payload: dict[str, Any]) -> None:
        del payload


def _free_port() -> int:
    try:
        return unused_port()
    except Exception:
        sock = socket.socket()
        sock.bind(('127.0.0.1', 0))
        port = int(sock.getsockname()[1])
        sock.close()
        return port


class Harness:
    """One dashboard HTTP server bound to a free port."""

    def __init__(self, tmp_path: Path) -> None:
        self.port = _free_port()
        self.origin = f'http://127.0.0.1:{self.port}'
        self.gate = SessionGate(tmp_path, port=self.port)
        self.node = StubNode()
        self.app = build_app(self.node, WEB_ROOT, self.gate)
        self.runner: Any = None

    async def start(self) -> None:
        from aiohttp import web

        self.runner = web.AppRunner(self.app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, '127.0.0.1', self.port)
        await site.start()

    async def stop(self) -> None:
        if self.runner is not None:
            await self.runner.cleanup()

    def url(self, path: str) -> str:
        return f'http://127.0.0.1:{self.port}{path}'


async def _recv_json(ws: Any) -> dict[str, Any]:
    msg = await ws.receive(timeout=2.0)
    assert msg.type == WSMsgType.TEXT
    payload = json.loads(msg.data)
    assert isinstance(payload, dict)
    return payload


async def _pair(session: ClientSession, harness: Harness, name: str = 'mac') -> tuple[Any, str]:
    code = harness.gate.begin_pairing()
    ws = await session.ws_connect(harness.url('/ws'), headers={'Origin': harness.origin})
    await ws.send_str(json.dumps({'type': 'pair', 'code': code, 'device_name': name}))
    paired = await _recv_json(ws)
    assert paired['type'] == 'pair_result'
    hello = await _recv_json(ws)
    assert hello['type'] == 'hello'
    status = await _recv_json(ws)
    assert status['type'] == 'status'
    return ws, str(paired['credential'])


def test_http_security_headers_and_static_page(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with (
                ClientSession() as session,
                session.get(harness.url('/')) as response,
            ):
                assert response.status == 200
                body = await response.text()
                assert 'Pair this device' in body
                csp = response.headers['Content-Security-Policy']
                assert "default-src 'self'" in csp
                assert "frame-ancestors 'none'" in csp
                assert response.headers['X-Content-Type-Options'] == 'nosniff'
                assert response.headers['Referrer-Policy'] == 'no-referrer'
                assert response.headers['X-Frame-Options'] == 'DENY'
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_unpaired_client_gets_no_telemetry(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                ws = await session.ws_connect(
                    harness.url('/ws'), headers={'Origin': harness.origin}
                )
                await ws.send_str(json.dumps({'type': 'claim'}))
                reply = await _recv_json(ws)
                assert reply['type'] == 'error'
                await ws.close()
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_query_string_token_is_rejected(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with (
                ClientSession() as session,
                session.get(
                    harness.url('/ws?token=secret'),
                    headers={'Origin': harness.origin},
                ) as response,
            ):
                assert response.status == 400
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_bad_origin_is_rejected(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                async with session.get(
                    harness.url('/ws'),
                    headers={'Origin': 'http://evil.example:8787'},
                ) as response:
                    assert response.status == 403
                async with session.get(harness.url('/ws')) as missing:
                    assert missing.status == 403  # noqa: SIM117
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_pair_auth_revoke_and_reuse(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                ws, credential = await _pair(session, harness)
                await ws.close()

                reused = await session.ws_connect(
                    harness.url('/ws'), headers={'Origin': harness.origin}
                )
                code_again = harness.gate.begin_pairing()
                # The previous code was consumed. A fresh code is unrelated.
                del code_again
                await reused.send_str(json.dumps({'type': 'auth', 'credential': credential}))
                auth = await _recv_json(reused)
                assert auth['type'] == 'auth_result'
                hello = await _recv_json(reused)
                assert hello['type'] == 'hello'
                await reused.close()

                devices = harness.gate.list_devices()
                assert len(devices) == 1
                harness.gate.revoke(devices[0].device_id)
                denied = await session.ws_connect(
                    harness.url('/ws'), headers={'Origin': harness.origin}
                )
                await denied.send_str(json.dumps({'type': 'auth', 'credential': credential}))
                reply = await _recv_json(denied)
                assert reply['reason'] == 'authentication failed'
                await denied.close()
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_reused_pairing_code_is_denied(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                code = harness.gate.begin_pairing()
                first = await session.ws_connect(
                    harness.url('/ws'), headers={'Origin': harness.origin}
                )
                await first.send_str(
                    json.dumps({'type': 'pair', 'code': code, 'device_name': 'mac'})
                )
                paired = await _recv_json(first)
                assert paired['type'] == 'pair_result'
                await first.close()
                second = await session.ws_connect(
                    harness.url('/ws'), headers={'Origin': harness.origin}
                )
                await second.send_str(
                    json.dumps({'type': 'pair', 'code': code, 'device_name': 'phone'})
                )
                reply = await _recv_json(second)
                assert reply['reason'] == 'pairing failed'
                await second.close()
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_malformed_and_unknown_fields_are_rejected(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                ws, _credential = await _pair(session, harness)
                await ws.send_str('{')
                bad = await _recv_json(ws)
                assert bad['reason'] == 'invalid json'
                await ws.send_str(json.dumps({'type': 'claim', 'extra': True}))
                extra = await _recv_json(ws)
                assert extra['reason'] == 'unknown fields'
                await ws.close()
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_oversized_frame_closes_or_errors(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                ws, _credential = await _pair(session, harness)
                huge = json.dumps({'type': 'auth', 'credential': 'a' * 5000})
                await ws.send_str(huge)
                msg = await ws.receive(timeout=2.0)
                assert msg.type in {WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR}
                await ws.close()
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_lockout_after_repeated_failures(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                for _ in range(LOCKOUT_FAILURES):
                    ws = await session.ws_connect(
                        harness.url('/ws'), headers={'Origin': harness.origin}
                    )
                    await ws.send_str(json.dumps({'type': 'auth', 'credential': 'nope'}))
                    reply = await _recv_json(ws)
                    assert reply['reason'] in {'authentication failed', 'locked out'}
                    await ws.close()
                async with session.get(
                    harness.url('/ws'),
                    headers={'Origin': harness.origin},
                ) as response:
                    assert response.status == 403
                    assert 'locked out' in await response.text()
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_observer_release_is_denied_over_websocket(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                driver, _cred_a = await _pair(session, harness, 'mac')
                observer, _cred_b = await _pair(session, harness, 'phone')
                await driver.send_str(json.dumps({'type': 'claim'}))
                claimed = await _recv_json(driver)
                assert claimed['type'] == 'claim_result'
                assert claimed['ok'] is True
                # Drain the status broadcast if it arrives as a second frame.
                await driver.send_str(json.dumps({'type': 'estop', 'engage': True}))
                engaged = await _recv_json(driver)
                while engaged.get('type') != 'estop_result':
                    engaged = await _recv_json(driver)
                assert engaged['ok'] is True
                await observer.send_str(json.dumps({'type': 'estop', 'engage': False}))
                denied = await _recv_json(observer)
                while denied.get('type') != 'estop_result':
                    denied = await _recv_json(observer)
                assert denied['ok'] is False
                assert denied['reason'] == 'only the active driver may release E-STOP'
                await driver.send_str(json.dumps({'type': 'estop', 'engage': False}))
                released = await _recv_json(driver)
                while released.get('type') != 'estop_result':
                    released = await _recv_json(driver)
                assert released['ok'] is True
                await driver.close()
                await observer.close()
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_passive_observer_is_disconnected_after_revoke(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _run() -> None:
        monkeypatch.setattr('nomad_dashboard.http_app.REVOKE_POLL_SEC', 0.2)
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                ws, _credential = await _pair(session, harness, 'observer')
                devices = harness.gate.list_devices()
                assert len(devices) == 1
                harness.gate.revoke(devices[0].device_id)
                reply = await _recv_json(ws)
                deadline = asyncio.get_running_loop().time() + 1.2
                while reply.get('reason') != 'device revoked':
                    remaining = deadline - asyncio.get_running_loop().time()
                    assert remaining > 0.0, 'passive observer stayed connected after revoke'
                    msg = await ws.receive(timeout=remaining)
                    if msg.type != WSMsgType.TEXT:
                        continue
                    reply = json.loads(msg.data)
                closed = await ws.receive(timeout=1.0)
                assert closed.type in {WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR}
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_estop_release_also_halts_drive(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                driver, _credential = await _pair(session, harness, 'mac')
                await driver.send_str(json.dumps({'type': 'claim'}))
                claimed = await _recv_json(driver)
                while claimed.get('type') != 'claim_result':
                    claimed = await _recv_json(driver)
                assert claimed['ok'] is True
                await driver.send_str(json.dumps({'type': 'estop', 'engage': True}))
                engaged = await _recv_json(driver)
                while engaged.get('type') != 'estop_result':
                    engaged = await _recv_json(driver)
                assert engaged['ok'] is True
                halted_after_engage = harness.node.halt_calls
                assert halted_after_engage >= 1
                await driver.send_str(json.dumps({'type': 'estop', 'engage': False}))
                released = await _recv_json(driver)
                while released.get('type') != 'estop_result':
                    released = await _recv_json(driver)
                assert released['ok'] is True
                assert harness.node.halt_calls > halted_after_engage
                await driver.close()
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_preauth_socket_cap_returns_429(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        pending: list[Any] = []
        try:
            async with ClientSession() as session:
                for _ in range(4):
                    pending.append(
                        await session.ws_connect(
                            harness.url('/ws'), headers={'Origin': harness.origin}
                        )
                    )
                with pytest.raises(Exception) as caught:
                    await session.ws_connect(
                        harness.url('/ws'), headers={'Origin': harness.origin}
                    )
                assert '429' in str(caught.value) or getattr(caught.value, 'status', None) == 429
        finally:
            for ws in pending:
                await ws.close()
            await harness.stop()

    asyncio.run(_run())


def test_auth_timeout_counts_toward_lockout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _run() -> None:
        monkeypatch.setattr('nomad_dashboard.http_app.AUTH_TIMEOUT_SEC', 0.15)
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                for _ in range(LOCKOUT_FAILURES):
                    ws = await session.ws_connect(
                        harness.url('/ws'), headers={'Origin': harness.origin}
                    )
                    reply = await _recv_json(ws)
                    assert reply['reason'] == 'auth timeout'
                    await ws.close()
                async with session.get(
                    harness.url('/ws'),
                    headers={'Origin': harness.origin},
                ) as response:
                    assert response.status == 403
                    assert 'locked out' in await response.text()
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_auth_timeout_closes_idle_socket(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def _run() -> None:
        monkeypatch.setattr('nomad_dashboard.http_app.AUTH_TIMEOUT_SEC', 0.2)
        harness = Harness(tmp_path)
        await harness.start()
        try:
            async with ClientSession() as session:
                ws = await session.ws_connect(
                    harness.url('/ws'), headers={'Origin': harness.origin}
                )
                reply = await _recv_json(ws)
                assert reply['reason'] == 'auth timeout'
                await ws.close()
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_estop_stays_fast_while_pairing_hash_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _run() -> None:
        monkeypatch.setattr('nomad_dashboard.http_app.REVOKE_POLL_SEC', 0.05)
        harness = Harness(tmp_path)
        await harness.start()
        started = threading.Event()
        hold_seen = threading.Event()
        real_hash = auth.hash_pairing_code
        original_handle = harness.node.handle_client_message

        def _slow_hash(normalized: str, salt: bytes) -> str:
            started.set()
            time.sleep(0.4)
            return real_hash(normalized, salt)

        def _handle(client_id: str, payload: dict[str, Any]) -> dict[str, Any]:
            if payload.get('type') == 'hold':
                hold_seen.set()
            return original_handle(client_id, payload)

        harness.node.handle_client_message = _handle  # type: ignore[method-assign]
        try:
            async with ClientSession() as session:
                driver, _credential = await _pair(session, harness, 'mac')
                harness.gate.begin_pairing()
                monkeypatch.setattr(auth, 'hash_pairing_code', _slow_hash)
                attacker = await session.ws_connect(
                    harness.url('/ws'), headers={'Origin': harness.origin}
                )
                await attacker.send_str(
                    json.dumps({'type': 'pair', 'code': '000000', 'device_name': 'atk'})
                )
                assert await asyncio.to_thread(started.wait, 1.0)
                began = time.monotonic()
                await driver.send_str(json.dumps({'type': 'estop', 'engage': True}))
                reply = await _recv_json(driver)
                while reply.get('type') != 'estop_result':
                    reply = await _recv_json(driver)
                elapsed = time.monotonic() - began
                assert reply['ok'] is True
                assert elapsed < 0.15, elapsed
                began = time.monotonic()
                await driver.send_str(
                    json.dumps(
                        {'type': 'hold', 'linear_x': 0.2, 'angular_z': 0.0, 'speed_cap': 0.4}
                    )
                )
                assert await asyncio.to_thread(hold_seen.wait, 1.0)
                hold_elapsed = time.monotonic() - began
                assert hold_elapsed < 0.15, hold_elapsed
                await attacker.close()
                await driver.close()
        finally:
            await harness.stop()

    asyncio.run(_run())


def test_preauth_cap_applies_before_lockout_lookup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        original = harness.gate.is_locked

        def _slow_locked(peer: str) -> bool:
            time.sleep(0.25)
            return original(peer)

        monkeypatch.setattr(harness.gate, 'is_locked', _slow_locked)
        pending: list[Any] = []
        try:
            async with ClientSession() as session:
                for _ in range(4):
                    pending.append(
                        await session.ws_connect(
                            harness.url('/ws'), headers={'Origin': harness.origin}
                        )
                    )
                began = time.monotonic()
                with pytest.raises(Exception) as caught:
                    await session.ws_connect(
                        harness.url('/ws'), headers={'Origin': harness.origin}
                    )
                elapsed = time.monotonic() - began
                assert '429' in str(caught.value) or getattr(caught.value, 'status', None) == 429
                assert elapsed < 0.1, elapsed
        finally:
            for ws in pending:
                await ws.close()
            await harness.stop()

    asyncio.run(_run())


def test_origin_denied_audit_runs_off_the_event_loop(tmp_path: Path) -> None:
    async def _run() -> None:
        harness = Harness(tmp_path)
        await harness.start()
        seen: list[int] = []
        original = harness.gate.audit

        def _audit(event: str, **fields: object) -> None:
            if event == 'origin_denied':
                seen.append(threading.get_ident())
            original(event, **fields)

        harness.gate.audit = _audit  # type: ignore[method-assign]
        loop_thread = threading.get_ident()
        try:
            async with ClientSession() as session:
                with pytest.raises(Exception) as caught:
                    await session.ws_connect(
                        harness.url('/ws'), headers={'Origin': 'http://evil.example'}
                    )
                assert '403' in str(caught.value) or getattr(caught.value, 'status', None) == 403
            assert seen
            assert seen[0] != loop_thread
        finally:
            await harness.stop()

    asyncio.run(_run())
