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

"""MDD3A outputs. ``SysfsPwmBackend`` drives Pi 5 RP1 PWM0; ``DryRunBackend`` does not."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import errno
import logging
import math
import os
from pathlib import Path
import threading
import time
from typing import Protocol

from nomad_motor_driver.controller import DriveOutput, HARD_MAX_DUTY_CYCLE, PinPair

DEFAULT_PWM_HZ = 20_000
MAX_PWM_HZ = 20_000
RP1_PWM_CHANNEL_COUNT = 4
RP1_PWM_COMPATIBLE = 'raspberrypi,rp1-pwm'
DEFAULT_SYSFS_PWM_ROOT = Path('/sys/class/pwm')

_RP1_HEADER_TOKENS = ('98000.pwm', 'pwm@98000')
_RP1_FAN_TOKENS = ('9c000.pwm', 'pwm@9c000')
_NS_PER_SEC = 1_000_000_000
_EXPORT_POLL_INTERVAL_SEC = 0.01

logger = logging.getLogger(__name__)


def _is_finite_number(value: object) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _require_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f'{name} must be an int, got {type(value).__name__}')
    return value


@dataclass(frozen=True)
class PwmChannels:
    """
    Four RP1 PWM0 channel indices (0..3) wired to MDD3A M1A, M1B, M2A, M2B.

    On Raspberry Pi 5 RP1 ``pwm0``: channel 0 = GPIO 12 (pin 32, a0),
    channel 1 = GPIO 13 (pin 33, a0), channel 2 = GPIO 18 (pin 12, a3),
    channel 3 = GPIO 19 (pin 35, a3). ``-1`` means unset and is rejected.
    """

    m1a: int
    m1b: int
    m2a: int
    m2b: int

    def __post_init__(self) -> None:
        self.validate()

    def as_tuple(self) -> tuple[int, int, int, int]:
        """Return the four channel indices in ``(m1a, m1b, m2a, m2b)`` order."""
        return (self.m1a, self.m1b, self.m2a, self.m2b)

    def validate(self) -> None:
        """Reject unset, bool, out-of-range, or duplicate channel indices."""
        named = (
            ('m1a', self.m1a),
            ('m1b', self.m1b),
            ('m2a', self.m2a),
            ('m2b', self.m2b),
        )
        channels: list[int] = []
        for field_name, ch in named:
            value = _require_int(ch, f'pwm_{field_name}')
            if value == -1:
                raise ValueError(
                    f'pwm_{field_name} is unset (-1); set all four RP1 PWM channels (0..3) '
                    'before running with dry_run:=false'
                )
            if not 0 <= value < RP1_PWM_CHANNEL_COUNT:
                raise ValueError(
                    f'pwm_{field_name} must be in 0..{RP1_PWM_CHANNEL_COUNT - 1}, got {value}'
                )
            channels.append(value)
        if len(set(channels)) != RP1_PWM_CHANNEL_COUNT:
            raise ValueError(f'duplicate PWM channel indices: {channels}')


class MotorBackend(Protocol):
    """Interface between ``MotorNode`` and the PWM layer."""

    def start(self) -> None:
        """Claim hardware if any, and force all outputs to 0."""
        ...

    def write(self, output: DriveOutput) -> None:
        """Apply pin duties to both MDD3A channels."""
        ...

    def stop(self) -> None:
        """Force all outputs to 0 and release hardware. Safe to call twice."""
        ...


def _read_npwm(chip_dir: Path) -> int | None:
    npwm_path = chip_dir / 'npwm'
    try:
        text = npwm_path.read_text(encoding='utf-8').strip()
        return int(text)
    except (OSError, ValueError):
        return None


def _read_uevent(chip_dir: Path) -> dict[str, str]:
    uevent_path = chip_dir / 'device' / 'uevent'
    result: dict[str, str] = {}
    try:
        lines = uevent_path.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return result
    for line in lines:
        if '=' in line:
            key, val = line.split('=', 1)
            result[key.strip()] = val.strip()
    return result


def _read_compatible(chip_dir: Path) -> tuple[str, ...]:
    compat: list[str] = []
    of_compat = chip_dir / 'device' / 'of_node' / 'compatible'
    try:
        raw = of_compat.read_bytes()
        for entry in raw.split(b'\x00'):
            decoded = entry.decode('utf-8', errors='replace').strip()
            if decoded:
                compat.append(decoded)
    except OSError:
        pass
    uevent = _read_uevent(chip_dir)
    for key, val in sorted(uevent.items()):
        if (
            key.startswith('OF_COMPATIBLE_')
            and key != 'OF_COMPATIBLE_N'
            and val
            and val not in compat
        ):
            compat.append(val)
    return tuple(compat)


def _device_identity_strings(chip_dir: Path) -> tuple[str, ...]:
    identities: list[str] = []
    device_path = chip_dir / 'device'
    try:
        if device_path.exists():
            identities.append(str(device_path.resolve()))
    except OSError:
        pass
    of_node = device_path / 'of_node'
    try:
        if of_node.exists():
            identities.append(str(of_node.resolve()))
    except OSError:
        pass
    uevent = _read_uevent(chip_dir)
    for key in ('OF_FULLNAME', 'OF_NAME'):
        if key in uevent:
            identities.append(uevent[key])
    return tuple(identities)


def _is_rp1_fan_pwm(chip_dir: Path) -> bool:
    if (chip_dir / 'device' / 'consumer:platform:cooling_fan').exists():
        return True
    for text in _device_identity_strings(chip_dir):
        if any(token in text for token in _RP1_FAN_TOKENS):
            return True
    return False


def _is_rp1_header_pwm(chip_dir: Path) -> bool:
    for text in _device_identity_strings(chip_dir):
        if any(token in text for token in _RP1_HEADER_TOKENS):
            return True
    return False


def _parse_chip_index(name: str) -> int | None:
    if not name.startswith('pwmchip'):
        return None
    suffix = name.removeprefix('pwmchip')
    if not suffix.isdigit():
        return None
    return int(suffix)


def validate_rp1_pwm_chip(
    chip_index: int,
    sysfs_root: Path = DEFAULT_SYSFS_PWM_ROOT,
) -> Path:
    """
    Validate that ``pwmchip<chip_index>`` is the 4-channel RP1 header PWM controller.

    Refuses missing chips, chips with ``npwm != 4``, non-RP1 chips, and the
    Pi 5 cooling-fan controller (``pwm@9c000`` / ``1f0009c000.pwm``).
    """
    idx = _require_int(chip_index, 'pwm_chip')
    if idx < 0:
        raise ValueError(f'pwm_chip must be >= 0 for explicit validation, got {idx}')
    chip_dir = Path(sysfs_root) / f'pwmchip{idx}'
    if not chip_dir.is_dir():
        raise RuntimeError(f'PWM chip directory does not exist: {chip_dir}')
    npwm = _read_npwm(chip_dir)
    if npwm != RP1_PWM_CHANNEL_COUNT:
        raise RuntimeError(
            f'{chip_dir} reports npwm={npwm}, expected {RP1_PWM_CHANNEL_COUNT} '
            'for RP1 4-channel PWM0'
        )
    compat = _read_compatible(chip_dir)
    if RP1_PWM_COMPATIBLE not in compat:
        raise RuntimeError(
            f'{chip_dir} compatible={compat!r} does not match {RP1_PWM_COMPATIBLE!r}; '
            'refusing non-RP1 PWM chip'
        )
    if _is_rp1_fan_pwm(chip_dir):
        raise RuntimeError(
            f'{chip_dir} is the Pi 5 cooling-fan controller (rp1_pwm1 / pwm@9c000), '
            'not the 40-pin header controller (rp1_pwm0 / pwm@98000)'
        )
    return chip_dir


def discover_rp1_pwm_chip(sysfs_root: Path = DEFAULT_SYSFS_PWM_ROOT) -> Path:
    """
    Auto-detect the Pi 5 RP1 4-channel header PWM chip under ``sysfs_root``.

    Matches ``npwm == 4`` and compatible ``raspberrypi,rp1-pwm`` while excluding
    the cooling-fan controller (``pwm@9c000``).
    """
    root = Path(sysfs_root)
    if not root.is_dir():
        raise RuntimeError(
            f'PWM sysfs root does not exist: {root}. '
            'Enable the Pi 5 RP1 4-channel PWM overlay in /boot/firmware/config.txt.'
        )

    indexed_dirs: list[tuple[int, Path]] = []
    for entry in root.iterdir():
        idx = _parse_chip_index(entry.name)
        if idx is not None and entry.is_dir():
            indexed_dirs.append((idx, entry))
    indexed_dirs.sort(key=lambda item: item[0])

    matches: list[Path] = []
    for _, chip_dir in indexed_dirs:
        if _read_npwm(chip_dir) != RP1_PWM_CHANNEL_COUNT:
            continue
        if RP1_PWM_COMPATIBLE not in _read_compatible(chip_dir):
            continue
        if _is_rp1_fan_pwm(chip_dir):
            continue
        matches.append(chip_dir)

    if not matches:
        raise RuntimeError(
            f'No 4-channel RP1 header PWM chip ({RP1_PWM_COMPATIBLE}, npwm=4) found under {root}. '
            'Enable dtoverlay=pwm-4chan-pi5 under [pi5] in /boot/firmware/config.txt and reboot.'
        )
    if len(matches) == 1:
        return matches[0]

    header_matches = [chip for chip in matches if _is_rp1_header_pwm(chip)]
    if len(header_matches) == 1:
        return header_matches[0]
    raise RuntimeError(
        f'Ambiguous RP1 PWM chips under {root}: {[str(p) for p in matches]}. '
        'Specify pwm_chip explicitly.'
    )


class DryRunBackend:
    """Backend that counts and optionally bounds-records outputs without touching hardware."""

    def __init__(self, max_recorded_writes: int = 0) -> None:
        limit = _require_int(max_recorded_writes, 'max_recorded_writes')
        if limit < 0:
            raise ValueError('max_recorded_writes must be >= 0')
        self.max_recorded_writes = limit
        self.started = False
        self.stopped = False
        self.write_count = 0
        self.last_output: DriveOutput | None = None
        self.writes: deque[DriveOutput] = deque(maxlen=limit)
        self._lock = threading.Lock()

    def start(self) -> None:
        """Mark the backend started."""
        with self._lock:
            self.started = True
            self.stopped = False

    def write(self, output: DriveOutput) -> None:
        """Record the latest output in bounded memory."""
        with self._lock:
            self.write_count += 1
            self.last_output = output
            if self.max_recorded_writes > 0:
                self.writes.append(output)

    def stop(self) -> None:
        """Mark the backend stopped."""
        with self._lock:
            self.stopped = True


class SysfsPwmBackend:
    """
    Raspberry Pi 5 RP1 4-channel hardware PWM backend via Linux sysfs.

    Drives ``/sys/class/pwm/pwmchipN/pwm{0..3}`` at up to 20 kHz (50,000 ns
    period). Enforces ``HARD_MAX_DUTY_CYCLE`` (0.50) independently unless
    ``allow_full_duty_for_6v_rail=True``, zeroes the inactive H-bridge channel
    before driving the active channel on every reversal, fails closed on
    non-finite or invalid duty values, and serializes writes and shutdown with
    a lock.
    """

    def __init__(
        self,
        channels: PwmChannels,
        pwm_hz: int = DEFAULT_PWM_HZ,
        pwm_chip: int = -1,
        max_duty_cycle: float | None = None,
        allow_full_duty_for_6v_rail: bool = False,
        sysfs_root: Path = DEFAULT_SYSFS_PWM_ROOT,
        export_timeout_sec: float = 1.0,
    ) -> None:
        if not isinstance(channels, PwmChannels):
            raise TypeError('channels must be a PwmChannels')
        channels.validate()
        if not isinstance(allow_full_duty_for_6v_rail, bool):
            raise TypeError('allow_full_duty_for_6v_rail must be a bool')

        hz = _require_int(pwm_hz, 'pwm_hz')
        if not 1 <= hz <= MAX_PWM_HZ:
            raise ValueError(f'pwm_hz must be in [1, {MAX_PWM_HZ}], got {hz}')

        chip = _require_int(pwm_chip, 'pwm_chip')
        if chip < -1:
            raise ValueError(f'pwm_chip must be -1 (auto-detect) or >= 0, got {chip}')

        duty_ceiling = 1.0 if allow_full_duty_for_6v_rail else HARD_MAX_DUTY_CYCLE
        if max_duty_cycle is None:
            resolved_max_duty = duty_ceiling
        else:
            if not _is_finite_number(max_duty_cycle) or not 0.0 < float(max_duty_cycle) <= 1.0:
                raise ValueError('max_duty_cycle must be in (0, 1]')
            resolved_max_duty = float(max_duty_cycle)
            if resolved_max_duty > duty_ceiling:
                raise ValueError(
                    f'max_duty_cycle {resolved_max_duty} exceeds HARD_MAX_DUTY_CYCLE '
                    f'({HARD_MAX_DUTY_CYCLE}); set allow_full_duty_for_6v_rail=True '
                    'only with a regulated 6 V motor rail'
                )

        if not _is_finite_number(export_timeout_sec) or float(export_timeout_sec) < 0.0:
            raise ValueError('export_timeout_sec must be >= 0 and finite')

        self._channels = channels
        self._pwm_hz = hz
        self._period_ns = _NS_PER_SEC // hz
        self._pwm_chip = chip
        self._allow_full_duty_for_6v_rail = allow_full_duty_for_6v_rail
        self._duty_ceiling = resolved_max_duty
        self._max_duty_ns = int(self._duty_ceiling * self._period_ns)
        self._sysfs_root = Path(sysfs_root)
        self._export_timeout_sec = float(export_timeout_sec)

        self._lock = threading.Lock()
        self._chip_dir: Path | None = None
        self._active = False
        self._managed_channels: set[int] = set()
        self._channel_state: dict[int, tuple[int, bool]] = {}

    @property
    def period_ns(self) -> int:
        """Return the configured PWM period in nanoseconds."""
        return self._period_ns

    @property
    def max_duty_ns(self) -> int:
        """Return the hard-enforced maximum duty cycle in nanoseconds."""
        return self._max_duty_ns

    @property
    def chip_dir(self) -> Path | None:
        """Return the resolved ``pwmchipN`` directory while active, or ``None``."""
        return self._chip_dir

    def duty_to_ns(self, duty: float) -> int:
        """Convert a duty fraction to nanoseconds, failing closed to 0 and capping at ceiling."""
        if not _is_finite_number(duty):
            return 0
        value = float(duty)
        if value <= 0.0:
            return 0
        clamped = min(value, self._duty_ceiling)
        duty_ns = int(clamped * self._period_ns)
        if duty_ns <= 0:
            return 0
        return min(duty_ns, self._max_duty_ns)

    def start(self) -> None:
        """Discover/validate the RP1 PWM chip, export all four channels, and zero outputs."""
        with self._lock:
            if self._active:
                return
            if self._pwm_chip == -1:
                chip_dir = discover_rp1_pwm_chip(self._sysfs_root)
            else:
                chip_dir = validate_rp1_pwm_chip(self._pwm_chip, self._sysfs_root)
            self._chip_dir = chip_dir
            self._managed_channels.clear()
            self._channel_state.clear()
            try:
                for ch in self._channels.as_tuple():
                    self._init_channel_locked(chip_dir, ch)
                self._active = True
            except Exception:
                self._stop_locked()
                raise

    def write(self, output: DriveOutput) -> None:
        """Apply duties to both MDD3A channels with zero-before-drive H-bridge safety."""
        with self._lock:
            if not self._active or self._chip_dir is None:
                raise RuntimeError('SysfsPwmBackend is not started')
            self._write_pair_locked(self._channels.m1a, self._channels.m1b, output.left)
            self._write_pair_locked(self._channels.m2a, self._channels.m2b, output.right)

    def stop(self) -> None:
        """Unconditionally force duty=0 and enable=0 on all 4 channels, then unexport."""
        with self._lock:
            self._stop_locked()

    def _init_channel_locked(self, chip_dir: Path, channel: int) -> None:
        ch_dir = chip_dir / f'pwm{channel}'
        if not ch_dir.is_dir():
            try:
                self._write_sysfs(chip_dir / 'export', str(channel))
            except OSError as exc:
                if exc.errno != errno.EBUSY:
                    raise
        self._managed_channels.add(channel)
        self._wait_for_channel_ready(ch_dir)
        # Zero enable and force normal polarity before period so shrinking period never raises
        # EINVAL and a previously inverted channel cannot idle or drive active-low.
        self._write_sysfs(ch_dir / 'enable', '0')
        polarity_path = ch_dir / 'polarity'
        if polarity_path.is_file():
            self._write_sysfs(polarity_path, 'normal')
        self._write_sysfs(ch_dir / 'duty_cycle', '0')
        self._write_sysfs(ch_dir / 'period', str(self._period_ns))
        self._write_sysfs(ch_dir / 'duty_cycle', '0')
        self._write_sysfs(ch_dir / 'enable', '0')
        self._channel_state[channel] = (0, False)

    def _wait_for_channel_ready(self, ch_dir: Path) -> None:
        required = (ch_dir / 'period', ch_dir / 'duty_cycle', ch_dir / 'enable')
        polarity_path = ch_dir / 'polarity'
        deadline = time.monotonic() + self._export_timeout_sec
        while True:
            polarity_ok = not polarity_path.exists() or (
                polarity_path.is_file() and os.access(polarity_path, os.W_OK)
            )
            if polarity_ok and all(p.is_file() and os.access(p, os.W_OK) for p in required):
                return
            if time.monotonic() >= deadline:
                checks = (*required, polarity_path) if polarity_path.exists() else required
                missing_or_ro = [
                    str(p) for p in checks if not (p.is_file() and os.access(p, os.W_OK))
                ]
                raise PermissionError(
                    f'PWM sysfs attributes not writable after export: {missing_or_ro}. '
                    'Install udev/99-nomad-pwm.rules and confirm user is in the gpio group.'
                )
            time.sleep(_EXPORT_POLL_INTERVAL_SEC)

    def _write_pair_locked(self, ch_a: int, ch_b: int, pair: PinPair) -> None:
        if not (_is_finite_number(pair.a) and _is_finite_number(pair.b)):
            a_ns = 0
            b_ns = 0
        else:
            a_ns = self.duty_to_ns(pair.a)
            b_ns = self.duty_to_ns(pair.b)
            if a_ns > 0 and b_ns > 0:
                a_ns = 0
                b_ns = 0

        if a_ns > 0:
            self._set_channel_locked(ch_b, 0)
            self._set_channel_locked(ch_a, a_ns)
        elif b_ns > 0:
            self._set_channel_locked(ch_a, 0)
            self._set_channel_locked(ch_b, b_ns)
        else:
            self._set_channel_locked(ch_a, 0)
            self._set_channel_locked(ch_b, 0)

    def _set_channel_locked(self, channel: int, duty_ns: int) -> None:
        if self._chip_dir is None:
            raise RuntimeError('PWM chip is not configured')
        desired: tuple[int, bool] = (0, False) if duty_ns <= 0 else (duty_ns, True)
        current = self._channel_state.get(channel)
        if current == desired:
            return

        ch_dir = self._chip_dir / f'pwm{channel}'
        self._channel_state.pop(channel, None)
        if desired[1]:
            self._write_sysfs(ch_dir / 'duty_cycle', str(desired[0]))
            if current is None or not current[1]:
                self._write_sysfs(ch_dir / 'enable', '1')
        else:
            self._write_sysfs(ch_dir / 'duty_cycle', '0')
            self._write_sysfs(ch_dir / 'enable', '0')
        self._channel_state[channel] = desired

    def _stop_locked(self) -> None:
        chip_dir = self._chip_dir
        self._active = False
        self._chip_dir = None
        self._channel_state.clear()
        managed = set(self._managed_channels)
        self._managed_channels.clear()

        if chip_dir is None:
            return

        for ch in self._channels.as_tuple():
            ch_dir = chip_dir / f'pwm{ch}'
            if ch_dir.is_dir():
                for attr in ('duty_cycle', 'enable'):
                    try:
                        self._write_sysfs(ch_dir / attr, '0')
                    except OSError as exc:
                        logger.error(
                            'Failed to zero %s during PWM stop: %s',
                            ch_dir / attr,
                            exc,
                        )
            if ch in managed or ch_dir.is_dir():
                try:
                    self._write_sysfs(chip_dir / 'unexport', str(ch))
                except OSError as exc:
                    if exc.errno not in (errno.EINVAL, errno.ENOENT):
                        logger.error(
                            'Failed to unexport pwm%d on %s during PWM stop: %s',
                            ch,
                            chip_dir,
                            exc,
                        )

    def _write_sysfs(self, path: Path, value: str) -> None:
        path.write_text(f'{value}\n', encoding='utf-8')
