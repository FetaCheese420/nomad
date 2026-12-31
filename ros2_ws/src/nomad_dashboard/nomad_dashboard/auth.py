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


"""Device pairing store, origin allowlist, auth lockout, and audit log."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, UTC
import fcntl
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import secrets
import socket
import stat
import struct
import threading
import time
from typing import Any
from urllib.parse import urlsplit

PAIRING_TTL_SEC = 120.0
PAIRING_ALPHABET = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'
PAIRING_CODE_LEN = 8
PBKDF2_ITERATIONS = 200_000
DEVICE_CREDENTIAL_BYTES = 32
AUTH_TIMEOUT_SEC = 10.0
MAX_FRAME_BYTES = 4096
LOCKOUT_FAILURES = 5
LOCKOUT_WINDOW_SEC = 60.0
LOCKOUT_SEC = 300.0
LAST_SEEN_MIN_INTERVAL_SEC = 60.0
MAX_DEVICE_NAME_LEN = 32
MAX_AUDIT_BYTES = 1_048_576
AUDIT_KEEP_BYTES = 524_288
STATE_DIR_ENV = 'NOMAD_DASHBOARD_STATE_DIR'


def utc_now_iso() -> str:
    """Return an aware UTC timestamp for stored records and the audit log."""
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def default_state_dir() -> Path:
    """Return the dashboard state directory. Tests override it with an env var."""
    override = os.environ.get(STATE_DIR_ENV, '').strip()
    if override:
        return Path(override)
    xdg = os.environ.get('XDG_CONFIG_HOME', '').strip()
    root = Path(xdg) if xdg else Path.home() / '.config'
    return root / 'nomad' / 'dashboard'


def normalize_pairing_code(value: str) -> str:
    """Uppercase a pairing code and drop spaces or hyphens."""
    return ''.join(ch for ch in value.upper() if ch.isalnum())


def format_pairing_code(raw: str) -> str:
    """Return ``XXXX-XXXX`` for an 8-character pairing code."""
    compact = normalize_pairing_code(raw)
    if len(compact) != PAIRING_CODE_LEN:
        raise ValueError('pairing code must be 8 characters')
    return f'{compact[:4]}-{compact[4:]}'


def generate_pairing_code() -> str:
    """Return a new single-use pairing code from a CSPRNG."""
    raw = ''.join(secrets.choice(PAIRING_ALPHABET) for _ in range(PAIRING_CODE_LEN))
    return format_pairing_code(raw)


def generate_credential() -> str:
    """Return a high-entropy per-device credential."""
    return secrets.token_urlsafe(DEVICE_CREDENTIAL_BYTES)


def hash_credential(credential: str) -> str:
    """SHA-256 a CSPRNG device credential. Pairing codes use PBKDF2 instead."""
    return hashlib.sha256(credential.encode('utf-8')).hexdigest()


def hash_pairing_code(code: str, salt: bytes) -> str:
    """PBKDF2-HMAC-SHA256 of a normalized pairing code."""
    normalized = normalize_pairing_code(code).encode('utf-8')
    digest = hashlib.pbkdf2_hmac('sha256', normalized, salt, PBKDF2_ITERATIONS)
    return digest.hex()


def hashes_match(expected_hex: str, provided_hex: str) -> bool:
    """Constant-time compare of two hex digests."""
    if not expected_hex or not provided_hex:
        return False
    try:
        expected = bytes.fromhex(expected_hex)
        provided = bytes.fromhex(provided_hex)
    except ValueError:
        return False
    if len(expected) != len(provided):
        return False
    return hmac.compare_digest(expected, provided)


def sanitize_device_name(value: object) -> str:
    """Keep a short printable device name. Empty input becomes ``unnamed``."""
    if not isinstance(value, str):
        return 'unnamed'
    cleaned = ''.join(ch for ch in value.strip() if ch.isprintable() and ch not in '\r\n\t')
    cleaned = cleaned[:MAX_DEVICE_NAME_LEN].strip()
    return cleaned or 'unnamed'


def normalize_origin(value: str) -> str:
    """Lowercase scheme and host. Drop a default port and a trailing slash."""
    parsed = urlsplit(value.strip())
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or '').lower()
    if not scheme or not host:
        return ''
    port = parsed.port
    if port is None or (scheme == 'http' and port == 80) or (scheme == 'https' and port == 443):
        netloc = host
    else:
        netloc = f'{host}:{port}'
    return f'{scheme}://{netloc}'


def origin_for(host: str, port: int, *, scheme: str = 'http') -> str:
    """Build an origin string for ``host`` and ``port``."""
    host = host.strip().lower()
    if not host:
        return ''
    if (scheme == 'http' and port == 80) or (scheme == 'https' and port == 443):
        return f'{scheme}://{host}'
    return f'{scheme}://{host}:{port}'


def _ipv4_from_interfaces() -> list[str]:
    """Return IPv4 addresses from local interfaces. Linux ioctl; empty elsewhere."""
    found: list[str] = []
    try:
        names = [name for _index, name in socket.if_nameindex()]
    except OSError:
        return found
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        for name in names:
            try:
                ifreq = struct.pack('256s', name.encode('utf-8')[:15])
                packed = fcntl.ioctl(sock.fileno(), 0x8915, ifreq)  # SIOCGIFADDR
            except OSError:
                continue
            address = socket.inet_ntoa(packed[20:24])
            if address not in found:
                found.append(address)
    finally:
        sock.close()
    return found


def local_ipv4_addresses() -> list[str]:
    """Return non-loopback IPv4 addresses assigned to this host."""
    found: list[str] = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET, socket.SOCK_STREAM):
            address = info[4][0]
            if isinstance(address, str) and address not in found:
                found.append(address)
    except OSError:
        pass
    for address in _ipv4_from_interfaces():
        if address not in found:
            found.append(address)
    cleaned: list[str] = []
    for address in found:
        try:
            parsed = ipaddress.ip_address(address)
        except ValueError:
            continue
        if parsed.is_loopback or parsed.is_unspecified or parsed.is_multicast:
            continue
        cleaned.append(address)
    return cleaned


def default_origins(port: int) -> list[str]:
    """Allow loopback, ``nomad.local``, this hostname, and local IPv4 addresses."""
    hosts = {'localhost', '127.0.0.1', 'nomad.local', 'nomad'}
    hostname = socket.gethostname().strip().lower()
    if hostname:
        hosts.add(hostname.split('.')[0])
        hosts.add(hostname)
        if not hostname.endswith('.local'):
            hosts.add(f'{hostname.split(".")[0]}.local')
    hosts.update(local_ipv4_addresses())
    origins = [origin_for(host, port) for host in sorted(hosts) if host]
    return [item for item in origins if item]


def parse_extra_origins(value: str) -> list[str]:
    """Split a comma-separated origin list and drop empties."""
    origins: list[str] = []
    for part in value.split(','):
        normalized = normalize_origin(part)
        if normalized and normalized not in origins:
            origins.append(normalized)
    return origins


@dataclass(frozen=True)
class DeviceRecord:
    """One paired browser. The credential itself is never stored."""

    device_id: str
    name: str
    credential_hash: str
    created: str
    last_seen: str


@dataclass(frozen=True)
class PairingRecord:
    """Outstanding pairing code. Only the salted hash is stored."""

    salt_hex: str
    code_hash: str
    expires_at: float


class AuthError(Exception):
    """Authentication or pairing failed. ``reason`` is safe to send to the client."""

    def __init__(self, reason: str, *, event: str = 'auth_fail') -> None:
        super().__init__(reason)
        self.reason = reason
        self.event = event


class SessionGate:
    """
    Pairing, device credentials, Origin checks, lockout, and the audit log.

    The dashboard process and the ``pair`` / ``devices`` CLIs share one state
    directory. Files are created ``0600`` inside a ``0700`` directory.
    """

    def __init__(
        self,
        state_dir: Path | None = None,
        *,
        port: int = 8787,
        extra_origins: list[str] | None = None,
        clock: Any = time.time,
    ) -> None:
        self.state_dir = Path(state_dir) if state_dir is not None else default_state_dir()
        self.port = port
        self._clock = clock
        self._extra_origins = list(extra_origins or [])
        self._failures: dict[str, list[float]] = {}
        self._lockouts: dict[str, float] = {}
        self._audit_cache_key: tuple[int, int] | None = None
        self._audit_cache: dict[str, str] | None = None
        self._mem_lock = threading.Lock()
        self._ensure_state_dir()

    @property
    def devices_path(self) -> Path:
        """Paired-device store."""
        return self.state_dir / 'devices.json'

    @property
    def pairing_path(self) -> Path:
        """Outstanding pairing-code store."""
        return self.state_dir / 'pairing.json'

    @property
    def audit_path(self) -> Path:
        """Append-only audit log."""
        return self.state_dir / 'audit.log'

    @property
    def lock_path(self) -> Path:
        """Advisory lock file for store updates."""
        return self.state_dir / 'state.lock'

    def allowed_origins(self) -> frozenset[str]:
        """Return the Origin allowlist for this process."""
        origins = {normalize_origin(item) for item in default_origins(self.port)}
        origins.update(normalize_origin(item) for item in self._extra_origins)
        origins.discard('')
        return frozenset(origins)

    def origin_allowed(self, origin: str) -> bool:
        """Return True when ``origin`` is on the allowlist. Missing Origin fails."""
        normalized = normalize_origin(origin)
        if not normalized:
            return False
        return normalized in self.allowed_origins()

    def is_locked(self, peer: str) -> bool:
        """Return True when ``peer`` is inside a lockout window."""
        with self._mem_lock:
            until = self._lockouts.get(peer)
            if until is None:
                return False
            if self._clock() >= until:
                self._lockouts.pop(peer, None)
                self._failures.pop(peer, None)
                return False
            return True

    def lockout_remaining(self, peer: str) -> float:
        """Seconds left in the current lockout, or 0."""
        with self._mem_lock:
            until = self._lockouts.get(peer)
            if until is None:
                return 0.0
            remaining = until - self._clock()
            return remaining if remaining > 0.0 else 0.0

    def active_lockout_count(self) -> int:
        """Return how many peers are inside a lockout window right now."""
        now = float(self._clock())
        with self._mem_lock:
            expired = [peer for peer, until in self._lockouts.items() if now >= until]
            for peer in expired:
                self._lockouts.pop(peer, None)
                self._failures.pop(peer, None)
            return len(self._lockouts)

    def record_failure(self, peer: str, reason: str) -> bool:
        """Count a failed pair or auth. Return True when this failure caused a lockout."""
        now = float(self._clock())
        with self._mem_lock:
            window = [
                stamp
                for stamp in self._failures.get(peer, [])
                if now - stamp <= LOCKOUT_WINDOW_SEC
            ]
            window.append(now)
            self._failures[peer] = window
            locked_out = len(window) >= LOCKOUT_FAILURES
            if locked_out:
                self._lockouts[peer] = now + LOCKOUT_SEC
            failures = len(window)
        self.audit('auth_fail', peer=peer, reason=reason)
        if locked_out:
            self.audit('lockout', peer=peer, failures=failures, lockout_sec=int(LOCKOUT_SEC))
            return True
        return False

    def record_success(self, peer: str) -> None:
        """Clear the failure window after a successful pair or auth."""
        with self._mem_lock:
            self._failures.pop(peer, None)

    def begin_pairing(self) -> str:
        """Replace any outstanding code and return the new plaintext code once."""
        code = generate_pairing_code()
        salt = secrets.token_bytes(16)
        record = {
            'salt_hex': salt.hex(),
            'code_hash': hash_pairing_code(code, salt),
            'expires_at': float(self._clock()) + PAIRING_TTL_SEC,
        }
        with self._locked():
            self._write_json(self.pairing_path, record)
        self.audit('pair_begin', ttl_sec=int(PAIRING_TTL_SEC))
        return code

    def consume_pairing(
        self, code: str, device_name: object, peer: str
    ) -> tuple[DeviceRecord, str]:
        """
        Exchange a valid pairing code for a device record and a new credential.

        The plaintext credential is returned once and is not written to disk.
        """
        if self.is_locked(peer):
            raise AuthError('locked out', event='lockout')
        normalized = normalize_pairing_code(code)
        failure = ''
        device: DeviceRecord | None = None
        credential = ''
        salt = b''
        salt_hex = ''
        expected_hash = ''
        expires_at = 0.0
        with self._locked():
            pairing = self._read_pairing_unlocked()
            if pairing is None:
                failure = 'no pairing code'
            elif float(self._clock()) > pairing.expires_at:
                self._unlink(self.pairing_path)
                failure = 'pairing code expired'
            else:
                try:
                    salt = bytes.fromhex(pairing.salt_hex)
                except ValueError:
                    self._unlink(self.pairing_path)
                    failure = 'pairing store unreadable'
                else:
                    salt_hex = pairing.salt_hex
                    expected_hash = pairing.code_hash
                    expires_at = pairing.expires_at
        if not failure:
            provided = hash_pairing_code(normalized, salt)
            if len(normalized) != PAIRING_CODE_LEN or not hashes_match(expected_hash, provided):
                failure = 'pairing code mismatch'
        if not failure:
            with self._locked():
                pairing = self._read_pairing_unlocked()
                if (
                    pairing is None
                    or pairing.salt_hex != salt_hex
                    or pairing.code_hash != expected_hash
                    or pairing.expires_at != expires_at
                ):
                    failure = 'pairing code mismatch'
                elif float(self._clock()) > pairing.expires_at:
                    self._unlink(self.pairing_path)
                    failure = 'pairing code expired'
                else:
                    self._unlink(self.pairing_path)
                    credential = generate_credential()
                    now = utc_now_iso()
                    device = DeviceRecord(
                        device_id=secrets.token_hex(4),
                        name=sanitize_device_name(device_name),
                        credential_hash=hash_credential(credential),
                        created=now,
                        last_seen=now,
                    )
                    devices = self._read_devices_unlocked()
                    devices.append(device)
                    self._write_devices_unlocked(devices)
        if failure or device is None:
            self.record_failure(peer, failure or 'pairing failed')
            raise AuthError('pairing failed')
        self.record_success(peer)
        self.audit('pair_ok', peer=peer, device_id=device.device_id, name=device.name)
        return device, credential

    def authenticate(self, credential: str, peer: str) -> DeviceRecord:
        """Return the matching device or raise :class:`AuthError`."""
        if self.is_locked(peer):
            raise AuthError('locked out', event='lockout')
        if not isinstance(credential, str) or not credential:
            self.record_failure(peer, 'empty credential')
            raise AuthError('authentication failed')
        digest = hash_credential(credential)
        updated: DeviceRecord | None = None
        with self._locked():
            devices = self._read_devices_unlocked()
            match: DeviceRecord | None = None
            for device in devices:
                if hashes_match(device.credential_hash, digest):
                    match = device
                    break
            if match is not None:
                updated = self._touch_unlocked(devices, match.device_id)
        if updated is None:
            self.record_failure(peer, 'unknown credential')
            raise AuthError('authentication failed')
        self.record_success(peer)
        self.audit('auth_ok', peer=peer, device_id=updated.device_id, name=updated.name)
        return updated

    def device_by_id(self, device_id: str) -> DeviceRecord | None:
        """Return a paired device, or None when it was revoked."""
        with self._locked():
            for device in self._read_devices_unlocked():
                if device.device_id == device_id:
                    return device
        return None

    def list_devices(self) -> list[DeviceRecord]:
        """Return paired devices without credential hashes."""
        with self._locked():
            return list(self._read_devices_unlocked())

    def revoke(self, device_id: str) -> bool:
        """Remove a device. Return False when the id is unknown."""
        target = device_id.strip()
        with self._locked():
            devices = self._read_devices_unlocked()
            kept = [device for device in devices if device.device_id != target]
            if len(kept) == len(devices):
                return False
            self._write_devices_unlocked(kept)
        self.audit('revoke', device_id=target)
        return True

    def audit(self, event: str, **fields: object) -> None:
        """Append one JSON line. Callers must not pass secrets."""
        record: dict[str, object] = {'ts': utc_now_iso(), 'event': event}
        for key, value in fields.items():
            if key in {'credential', 'code', 'token', 'secret'}:
                continue
            record[key] = value
        line = json.dumps(record, separators=(',', ':'), sort_keys=True) + '\n'
        self._ensure_state_dir()
        fd = os.open(self.lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            self._rotate_audit_unlocked()
            audit_fd = os.open(self.audit_path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
            try:
                os.write(audit_fd, line.encode('utf-8'))
            finally:
                os.close(audit_fd)
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def audit_summary(self) -> dict[str, str]:
        """Return counts for the dashboard ``/diagnostics`` entry. No secrets."""
        devices = self.list_devices()
        counts = {
            'devices': str(len(devices)),
            'auth_fail': '0',
            'lockout': '0',
            'pair_ok': '0',
            'revoke': '0',
            'estop_engage': '0',
            'estop_release': '0',
            'seat_claim': '0',
            'last_event': '',
        }
        if not self.audit_path.is_file():
            return counts
        try:
            stat_result = self.audit_path.stat()
            cache_key = (int(stat_result.st_mtime_ns), int(stat_result.st_size))
        except OSError:
            return counts
        with self._mem_lock:
            if cache_key == self._audit_cache_key and self._audit_cache is not None:
                cached = dict(self._audit_cache)
                cached['devices'] = counts['devices']
                return cached
        try:
            lines = self.audit_path.read_text(encoding='utf-8').splitlines()
        except OSError:
            return counts
        tallies = {key: 0 for key in counts if key not in {'devices', 'last_event'}}
        last_event = ''
        for line in lines[-400:]:
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            event = str(item.get('event', ''))
            last_event = event
            if event in tallies:
                tallies[event] += 1
        for key, value in tallies.items():
            counts[key] = str(value)
        counts['last_event'] = last_event
        with self._mem_lock:
            self._audit_cache_key = cache_key
            self._audit_cache = dict(counts)
        return counts

    def _touch_unlocked(self, devices: list[DeviceRecord], device_id: str) -> DeviceRecord:
        now_iso = utc_now_iso()
        now = float(self._clock())
        updated: list[DeviceRecord] = []
        match: DeviceRecord | None = None
        for device in devices:
            if device.device_id != device_id:
                updated.append(device)
                continue
            last_seen = device.last_seen
            try:
                previous = datetime.fromisoformat(device.last_seen).timestamp()
            except ValueError:
                previous = 0.0
            if now - previous >= LAST_SEEN_MIN_INTERVAL_SEC:
                last_seen = now_iso
            match = DeviceRecord(
                device_id=device.device_id,
                name=device.name,
                credential_hash=device.credential_hash,
                created=device.created,
                last_seen=last_seen,
            )
            updated.append(match)
        if match is None:
            raise AuthError('authentication failed')
        if match.last_seen != next(
            item.last_seen for item in devices if item.device_id == device_id
        ):
            self._write_devices_unlocked(updated)
        return match

    def _ensure_state_dir(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.state_dir, 0o700)

    def _check_private(self, path: Path) -> None:
        if not path.exists():
            return
        mode = path.stat().st_mode
        if mode & (stat.S_IRWXG | stat.S_IRWXO):
            raise PermissionError(f'{path} must not be group- or world-accessible')

    @contextmanager
    def _locked(self) -> Iterator[None]:
        self._ensure_state_dir()
        fd = os.open(self.lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _write_json(self, path: Path, payload: dict[str, Any]) -> None:
        tmp = path.with_suffix(path.suffix + '.tmp')
        data = json.dumps(payload, indent=2, sort_keys=True) + '\n'
        fd = os.open(tmp, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        try:
            os.write(fd, data.encode('utf-8'))
        finally:
            os.close(fd)
        tmp.replace(path)

    def _read_json(self, path: Path) -> dict[str, Any] | None:
        if not path.is_file():
            return None
        self._check_private(path)
        try:
            payload = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(payload, dict):
            return None
        return payload

    def _read_pairing_unlocked(self) -> PairingRecord | None:
        payload = self._read_json(self.pairing_path)
        if payload is None:
            return None
        try:
            return PairingRecord(
                salt_hex=str(payload['salt_hex']),
                code_hash=str(payload['code_hash']),
                expires_at=float(payload['expires_at']),
            )
        except (KeyError, TypeError, ValueError):
            return None

    def _read_devices_unlocked(self) -> list[DeviceRecord]:
        payload = self._read_json(self.devices_path)
        if payload is None:
            return []
        raw_devices = payload.get('devices', [])
        if not isinstance(raw_devices, list):
            return []
        devices: list[DeviceRecord] = []
        for item in raw_devices:
            if not isinstance(item, dict):
                continue
            try:
                devices.append(
                    DeviceRecord(
                        device_id=str(item['id']),
                        name=str(item['name']),
                        credential_hash=str(item['credential_hash']),
                        created=str(item['created']),
                        last_seen=str(item['last_seen']),
                    )
                )
            except KeyError:
                continue
        return devices

    def _write_devices_unlocked(self, devices: list[DeviceRecord]) -> None:
        payload = {
            'devices': [
                {
                    'id': device.device_id,
                    'name': device.name,
                    'credential_hash': device.credential_hash,
                    'created': device.created,
                    'last_seen': device.last_seen,
                }
                for device in devices
            ]
        }
        self._write_json(self.devices_path, payload)

    def _unlink(self, path: Path) -> None:
        try:
            path.unlink()
        except FileNotFoundError:
            return

    def _rotate_audit_unlocked(self) -> None:
        if not self.audit_path.is_file():
            return
        try:
            size = self.audit_path.stat().st_size
        except OSError:
            return
        if size <= MAX_AUDIT_BYTES:
            return
        data = self.audit_path.read_bytes()
        kept = data[-AUDIT_KEEP_BYTES:]
        newline = kept.find(b'\n')
        if newline != -1:
            start = newline + 1
            kept = kept[start:]
        fd = os.open(self.audit_path, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        try:
            os.write(fd, kept)
        finally:
            os.close(fd)
