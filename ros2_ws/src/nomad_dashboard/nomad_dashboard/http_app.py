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


"""HTTP static frontend, security headers, and the paired WebSocket."""

from __future__ import annotations

import asyncio
from contextlib import suppress
import json
from pathlib import Path
import secrets
from typing import Any

from aiohttp import web, WSMsgType
from nomad_dashboard.auth import AUTH_TIMEOUT_SEC, AuthError, MAX_FRAME_BYTES, SessionGate
from nomad_dashboard.protocol import parse_client_message, ProtocolError

CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)
SECURITY_HEADERS = {
    'Content-Security-Policy': CSP,
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'no-referrer',
    'X-Frame-Options': 'DENY',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
    'Cache-Control': 'no-store',
}
REVOKE_POLL_SEC = 2.0
MAX_MESSAGES_PER_SEC = 50


def apply_security_headers(response: web.StreamResponse) -> web.StreamResponse:
    """Attach browser security headers to one response."""
    for key, value in SECURITY_HEADERS.items():
        response.headers[key] = value
    return response


@web.middleware
async def security_middleware(
    request: web.Request,
    handler: Any,
) -> web.StreamResponse:
    """Add security headers to every HTTP response, including errors."""
    try:
        response = await handler(request)
    except web.HTTPException as exc:
        apply_security_headers(exc)
        raise
    apply_security_headers(response)
    return response


def _peer(request: web.Request) -> str:
    return request.remote or 'unknown'


async def _index(request: web.Request) -> web.FileResponse:
    root: Path = request.app['web_root']
    return web.FileResponse(root / 'index.html')


async def _send(ws: web.WebSocketResponse, payload: dict[str, Any]) -> None:
    await ws.send_str(json.dumps(payload, separators=(',', ':')))


async def _close_with(ws: web.WebSocketResponse, payload: dict[str, Any], code: int) -> None:
    if not ws.closed:
        with suppress(ConnectionError):
            await _send(ws, payload)
        await ws.close(code=code)


async def _websocket(request: web.Request) -> web.WebSocketResponse:
    node = request.app['node']
    gate: SessionGate = request.app['gate']
    peer = _peer(request)
    if request.query_string:
        raise web.HTTPBadRequest(text='query strings are not allowed on /ws')
    origin = request.headers.get('Origin', '')
    if not gate.origin_allowed(origin):
        gate.audit('origin_denied', peer=peer, origin=origin or '')
        raise web.HTTPForbidden(text='origin not allowed')
    if gate.is_locked(peer):
        gate.audit('lockout_reject', peer=peer)
        raise web.HTTPForbidden(text='locked out')

    ws = web.WebSocketResponse(
        heartbeat=20.0,
        max_msg_size=MAX_FRAME_BYTES,
        compress=False,
    )
    await ws.prepare(request)

    try:
        first = await asyncio.wait_for(ws.receive(), timeout=AUTH_TIMEOUT_SEC)
    except TimeoutError:
        gate.audit('auth_timeout', peer=peer)
        await _close_with(ws, {'type': 'error', 'reason': 'auth timeout'}, 4001)
        return ws

    if first.type != WSMsgType.TEXT:
        gate.record_failure(peer, 'first frame was not text')
        await _close_with(ws, {'type': 'error', 'reason': 'authentication failed'}, 4003)
        return ws

    try:
        hello_msg = parse_client_message(first.data, authenticated=False)
    except ProtocolError:
        gate.record_failure(peer, 'malformed auth frame')
        await _close_with(ws, {'type': 'error', 'reason': 'authentication failed'}, 4003)
        return ws

    device_id = ''
    try:
        if hello_msg['type'] == 'pair':
            device, credential = gate.consume_pairing(
                hello_msg['code'], hello_msg['device_name'], peer
            )
            device_id = device.device_id
            await _send(
                ws,
                {
                    'type': 'pair_result',
                    'ok': True,
                    'device_id': device.device_id,
                    'name': device.name,
                    'credential': credential,
                },
            )
        else:
            device = gate.authenticate(hello_msg['credential'], peer)
            device_id = device.device_id
            await _send(ws, {'type': 'auth_result', 'ok': True, 'device_id': device.device_id})
    except AuthError as exc:
        await _close_with(ws, {'type': 'error', 'reason': exc.reason}, 4003)
        return ws

    client_id = secrets.token_hex(8)
    hello = node.register_client(client_id, ws)
    hello['device_id'] = device_id
    await _send(ws, hello)
    for kind, payload in node.snapshot_messages():
        if kind == 'bytes':
            await ws.send_bytes(payload)
        else:
            await _send(ws, payload)

    window_start = asyncio.get_running_loop().time()
    window_count = 0
    last_revoke_check = window_start
    try:
        async for msg in ws:
            now = asyncio.get_running_loop().time()
            if now - last_revoke_check >= REVOKE_POLL_SEC:
                last_revoke_check = now
                if gate.device_by_id(device_id) is None:
                    gate.audit('revoke_disconnect', peer=peer, device_id=device_id)
                    await _close_with(ws, {'type': 'error', 'reason': 'device revoked'}, 4003)
                    break
            if now - window_start >= 1.0:
                window_start = now
                window_count = 0
            window_count += 1
            if window_count > MAX_MESSAGES_PER_SEC:
                gate.audit('rate_limited', peer=peer, device_id=device_id)
                await _close_with(ws, {'type': 'error', 'reason': 'rate limited'}, 4008)
                break
            if msg.type == WSMsgType.TEXT:
                try:
                    payload = parse_client_message(msg.data, authenticated=True)
                except ProtocolError as exc:
                    await _send(ws, {'type': 'error', 'reason': str(exc)})
                    continue
                reply: dict[str, Any]
                if payload['type'] == 'estop':
                    engage = bool(payload['engage'])
                    allowed, reason = node.authorize_client_estop(client_id, engage)
                    if not allowed:
                        reply = {
                            'type': 'estop_result',
                            'ok': False,
                            'reason': reason,
                            'engage': engage,
                        }
                    else:
                        if engage:
                            node.halt_drive()
                        reply = await node.call_estop(engage)
                        if reply.get('ok'):
                            gate.audit(
                                'estop_engage' if engage else 'estop_release',
                                peer=peer,
                                device_id=device_id,
                            )
                else:
                    reply = node.handle_client_message(client_id, payload)
                    if payload['type'] == 'claim' and reply.get('ok'):
                        gate.audit('seat_claim', peer=peer, device_id=device_id)
                    if payload['type'] == 'release_drive':
                        gate.audit('seat_release', peer=peer, device_id=device_id)
                if reply.get('type') != 'ack':
                    await _send(ws, reply)
                    node._broadcast_json(node._status_payload())
            elif msg.type == WSMsgType.BINARY:
                await _send(ws, {'type': 'error', 'reason': 'binary frames are not accepted'})
            elif msg.type in (WSMsgType.CLOSE, WSMsgType.ERROR):
                break
    finally:
        node.unregister_client(client_id)
    return ws


def build_app(node: Any, web_root: Path, gate: SessionGate) -> web.Application:
    """HTTP routes: static frontend plus the paired WebSocket."""
    app = web.Application(middlewares=[security_middleware])
    app['node'] = node
    app['web_root'] = web_root
    app['gate'] = gate
    app.router.add_get('/', _index)
    app.router.add_get('/ws', _websocket)
    # colcon --symlink-install points share/web at the build tree.
    app.router.add_static('/', web_root, show_index=False, follow_symlinks=True)
    return app
