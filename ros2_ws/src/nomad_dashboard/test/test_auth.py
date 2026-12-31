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

"""Pairing store, revocation, origin allowlist, and lockout."""

from __future__ import annotations

from pathlib import Path
import stat
import threading
import time

from nomad_dashboard import auth
from nomad_dashboard.auth import (
    AuthError,
    LOCKOUT_FAILURES,
    PAIRING_TTL_SEC,
    SessionGate,
)
from nomad_dashboard.cli import devices_main, pair_main
import pytest


def _gate(tmp_path: Path, clock: dict[str, float] | None = None) -> SessionGate:
    now = clock if clock is not None else {'t': 1_000.0}

    def _clock() -> float:
        return now['t']

    return SessionGate(tmp_path, port=8787, clock=_clock)


def test_pairing_code_is_single_use(tmp_path: Path) -> None:
    gate = _gate(tmp_path)
    code = gate.begin_pairing()
    device, credential = gate.consume_pairing(code, 'mac', 'peer-a')
    assert device.name == 'mac'
    assert credential
    stored = gate.devices_path.read_text(encoding='utf-8')
    assert credential not in stored
    assert code.replace('-', '') not in stored
    with pytest.raises(AuthError, match='pairing failed'):
        gate.consume_pairing(code, 'mac', 'peer-a')


def test_expired_pairing_code_is_rejected(tmp_path: Path) -> None:
    clock = {'t': 1_000.0}
    gate = _gate(tmp_path, clock)
    code = gate.begin_pairing()
    clock['t'] += PAIRING_TTL_SEC + 1.0
    with pytest.raises(AuthError, match='pairing failed'):
        gate.consume_pairing(code, 'phone', 'peer-b')


def test_revoked_device_cannot_authenticate(tmp_path: Path) -> None:
    gate = _gate(tmp_path)
    code = gate.begin_pairing()
    device, credential = gate.consume_pairing(code, 'mac', 'peer-a')
    assert gate.authenticate(credential, 'peer-a').device_id == device.device_id
    assert gate.revoke(device.device_id) is True
    with pytest.raises(AuthError, match='authentication failed'):
        gate.authenticate(credential, 'peer-a')


def test_store_files_are_private(tmp_path: Path) -> None:
    gate = _gate(tmp_path)
    gate.begin_pairing()
    dir_mode = tmp_path.stat().st_mode
    assert dir_mode & (stat.S_IRWXG | stat.S_IRWXO) == 0
    for path in (gate.pairing_path, gate.lock_path, gate.audit_path):
        mode = path.stat().st_mode
        assert mode & (stat.S_IRWXG | stat.S_IRWXO) == 0


def test_audit_log_does_not_contain_secrets(tmp_path: Path) -> None:
    gate = _gate(tmp_path)
    code = gate.begin_pairing()
    _device, credential = gate.consume_pairing(code, 'mac', 'peer-a')
    text = gate.audit_path.read_text(encoding='utf-8')
    assert credential not in text
    assert code not in text
    assert 'pair_ok' in text


def test_lockout_after_repeated_failures(tmp_path: Path) -> None:
    gate = _gate(tmp_path)
    for _ in range(LOCKOUT_FAILURES):
        with pytest.raises(AuthError):
            gate.authenticate('not-a-credential', 'peer-lock')
    assert gate.is_locked('peer-lock') is True
    with pytest.raises(AuthError, match='locked out'):
        gate.authenticate('not-a-credential', 'peer-lock')
    audit = gate.audit_path.read_text(encoding='utf-8')
    assert 'lockout' in audit


def test_origin_allowlist_includes_nomad_local_and_rejects_others(tmp_path: Path) -> None:
    gate = SessionGate(tmp_path, port=8787, extra_origins=['http://tailnet-host:8787'])
    assert gate.origin_allowed('http://nomad.local:8787') is True
    assert gate.origin_allowed('http://127.0.0.1:8787') is True
    assert gate.origin_allowed('http://tailnet-host:8787') is True
    assert gate.origin_allowed('http://evil.example:8787') is False
    assert gate.origin_allowed('') is False


def test_cli_pair_and_revoke(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pair_main(['--state-dir', str(tmp_path), '--no-qr'])
    printed = capsys.readouterr().out
    assert 'Pairing code:' in printed
    gate = SessionGate(tmp_path, port=8787)
    code = printed.split('Pairing code:', 1)[1].splitlines()[0].strip()
    device, _credential = gate.consume_pairing(code, 'cli', 'peer-cli')
    devices_main(['--state-dir', str(tmp_path), 'list'])
    listed = capsys.readouterr().out
    assert device.device_id in listed
    devices_main(['--state-dir', str(tmp_path), 'revoke', device.device_id])
    assert gate.device_by_id(device.device_id) is None


def test_pairing_hash_does_not_block_device_lookup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gate = _gate(tmp_path)
    code = gate.begin_pairing()
    device, _credential = gate.consume_pairing(code, 'mac', 'peer-a')
    gate.begin_pairing()
    started = threading.Event()

    def _slow_hash(normalized: str, salt: bytes) -> str:
        del normalized, salt
        started.set()
        time.sleep(0.35)
        return '00' * 32

    monkeypatch.setattr(auth, 'hash_pairing_code', _slow_hash)

    def _consume_bad_code() -> None:
        try:
            gate.consume_pairing('000000', 'phone', 'peer-b')
        except AuthError:
            return

    worker = threading.Thread(target=_consume_bad_code, daemon=True)
    worker.start()
    assert started.wait(1.0)
    began = time.monotonic()
    found = gate.device_by_id(device.device_id)
    elapsed = time.monotonic() - began
    worker.join(2.0)
    assert found is not None
    assert elapsed < 0.15


def test_lockout_state_survives_concurrent_diagnostics_reads(tmp_path: Path) -> None:
    gate = SessionGate(tmp_path, port=8787)
    errors: list[BaseException] = []
    stop = threading.Event()

    def _writer(peer: str) -> None:
        try:
            for _ in range(40):
                gate.record_failure(peer, 'stress')
                gate.record_success(peer)
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    def _reader() -> None:
        try:
            while not stop.is_set():
                gate.active_lockout_count()
                gate.audit_summary()
                gate.is_locked('peer-0')
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    readers = [threading.Thread(target=_reader) for _ in range(3)]
    writers = [threading.Thread(target=_writer, args=(f'peer-{index}',)) for index in range(4)]
    for thread in readers + writers:
        thread.start()
    for thread in writers:
        thread.join(5.0)
    stop.set()
    for thread in readers:
        thread.join(2.0)
    assert errors == []
