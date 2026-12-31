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

"""Pi 5 host and TF health evaluation with injectable readers."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import math
from pathlib import Path
import re
import shutil
import subprocess  # noqa: S404  # nosec B404

OK = 0
WARN = 1
ERROR = 2

HOST_DIAGNOSTIC_NAME = 'nomad_health: pi5_host'
TF_DIAGNOSTIC_NAME = 'nomad_health: tf'
PI5_HARDWARE_ID = 'nomad/pi5'

TEMP_WARN_C = 70.0
TEMP_ERROR_C = 80.0
DISK_WARN_GB = 4.0
DISK_ERROR_GB = 1.0
RAM_WARN_PCT = 85.0
RAM_ERROR_PCT = 95.0
RSSI_WARN_DBM = -75.0
ODOM_TF_WARN_SEC = 0.5
ODOM_TF_ERROR_SEC = 1.0

_THROTTLED_RE = re.compile(r'(?:throttled=)?(0x[0-9a-fA-F]+|\d+)')
_LIVE_THROTTLE_MASK = 0xF
_STICKY_THROTTLE_MASK = 0xF0000


@dataclass(frozen=True)
class ThrottleFlags:
    """Decoded Raspberry Pi ``get_throttled`` bits."""

    raw: int
    undervoltage_now: bool
    throttled_now: bool
    undervoltage_occurred: bool
    live: bool
    sticky: bool


@dataclass(frozen=True)
class HostSample:
    """One host snapshot. ``None`` means the reader was unavailable."""

    soc_temp_c: float | None
    throttled_hex: int | None
    fan_rpm: int | None
    mem_used_pct: float | None
    disk_free_gb: float | None
    wifi_rssi_dbm: float | None


@dataclass(frozen=True)
class TfSample:
    """Laser and optional odometry TF snapshot."""

    laser_tf_ok: bool
    odom_tf_age_sec: float | None


@dataclass(frozen=True)
class EvaluatedStatus:
    """Diagnostic level, message, and string key/value pairs."""

    level: int
    message: str
    values: tuple[tuple[str, str], ...]


def parse_throttled(text: str) -> int | None:
    """Parse ``vcgencmd get_throttled`` output into an integer bitmask."""
    match = _THROTTLED_RE.search(text.strip())
    if match is None:
        return None
    token = match.group(1)
    try:
        return int(token, 16) if token.lower().startswith('0x') else int(token, 10)
    except ValueError:
        return None


def decode_throttled(value: int) -> ThrottleFlags:
    """Decode live and sticky throttle / undervoltage bits."""
    return ThrottleFlags(
        raw=value,
        undervoltage_now=bool(value & 0x1),
        throttled_now=bool(value & 0x4),
        undervoltage_occurred=bool(value & 0x10000),
        live=bool(value & _LIVE_THROTTLE_MASK),
        sticky=bool(value & _STICKY_THROTTLE_MASK),
    )


def _fmt(value: object) -> str:
    if value is None:
        return 'unavailable'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, float):
        if not math.isfinite(value):
            return 'unavailable'
        return f'{value:.6g}'
    return str(value)


def _raise(level: int, candidate: int) -> int:
    return candidate if candidate > level else level


def evaluate_host(sample: HostSample) -> EvaluatedStatus:
    """Score Pi 5 host metrics. Missing throttle flags are WARN, not a pass."""
    level = OK
    reasons: list[str] = []
    flags = decode_throttled(sample.throttled_hex) if sample.throttled_hex is not None else None

    if sample.soc_temp_c is not None:
        if sample.soc_temp_c >= TEMP_ERROR_C:
            level = _raise(level, ERROR)
            reasons.append('soc temperature')
        elif sample.soc_temp_c >= TEMP_WARN_C:
            level = _raise(level, WARN)
            reasons.append('soc temperature')

    if flags is None:
        level = _raise(level, WARN)
        reasons.append('throttle flags unreadable; check /dev/vcio and video group')
    elif flags.live:
        level = _raise(level, ERROR)
        reasons.append('live throttle or undervoltage')
    elif flags.sticky or flags.raw != 0:
        level = _raise(level, WARN)
        reasons.append('sticky throttle bits')

    if sample.disk_free_gb is not None:
        if sample.disk_free_gb < DISK_ERROR_GB:
            level = _raise(level, ERROR)
            reasons.append('disk free')
        elif sample.disk_free_gb < DISK_WARN_GB:
            level = _raise(level, WARN)
            reasons.append('disk free')

    if sample.mem_used_pct is not None:
        if sample.mem_used_pct >= RAM_ERROR_PCT:
            level = _raise(level, ERROR)
            reasons.append('memory used')
        elif sample.mem_used_pct >= RAM_WARN_PCT:
            level = _raise(level, WARN)
            reasons.append('memory used')

    if sample.wifi_rssi_dbm is not None and sample.wifi_rssi_dbm <= RSSI_WARN_DBM:
        level = _raise(level, WARN)
        reasons.append('wifi rssi')

    if level == OK:
        message = 'pi5 host healthy'
    elif level == WARN:
        message = 'pi5 host warning: ' + ', '.join(reasons)
    else:
        message = 'pi5 host error: ' + ', '.join(reasons)

    values = (
        ('soc_temp_c', _fmt(sample.soc_temp_c)),
        (
            'throttled_hex',
            'unavailable' if sample.throttled_hex is None else hex(sample.throttled_hex),
        ),
        ('undervoltage_now', _fmt(None if flags is None else flags.undervoltage_now)),
        ('throttled_now', _fmt(None if flags is None else flags.throttled_now)),
        ('undervoltage_occurred', _fmt(None if flags is None else flags.undervoltage_occurred)),
        ('fan_rpm', _fmt(sample.fan_rpm)),
        ('mem_used_pct', _fmt(sample.mem_used_pct)),
        ('disk_free_gb', _fmt(sample.disk_free_gb)),
        ('wifi_rssi_dbm', _fmt(sample.wifi_rssi_dbm)),
    )
    return EvaluatedStatus(level=level, message=message, values=values)


def evaluate_tf(sample: TfSample, *, use_slam: bool) -> EvaluatedStatus:
    """Score laser TF, and odom TF only when SLAM is enabled."""
    level = OK
    reasons: list[str] = []
    if not sample.laser_tf_ok:
        level = ERROR
        reasons.append('base_link to laser_frame missing')

    odom_age = sample.odom_tf_age_sec
    if use_slam:
        if odom_age is None or odom_age > ODOM_TF_ERROR_SEC:
            level = ERROR
            reasons.append('odom to base_footprint missing or stale')
        elif odom_age >= ODOM_TF_WARN_SEC:
            level = _raise(level, WARN)
            reasons.append('odom to base_footprint aging')

    if level == OK:
        message = 'tf healthy'
    elif level == WARN:
        message = 'tf warning: ' + ', '.join(reasons)
    else:
        message = 'tf error: ' + ', '.join(reasons)

    values = (
        ('laser_tf_ok', _fmt(sample.laser_tf_ok)),
        ('odom_tf_age_sec', _fmt(odom_age)),
        ('use_slam', _fmt(use_slam)),
    )
    return EvaluatedStatus(level=level, message=message, values=values)


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding='utf-8')
    except OSError:
        return None


def read_soc_temp_c(
    thermal_path: Path = Path('/sys/class/thermal/thermal_zone0/temp'),
) -> float | None:
    """Read SoC temperature in Celsius from sysfs millidegrees."""
    text = _read_text(thermal_path)
    if text is None:
        return None
    try:
        return float(text.strip()) / 1000.0
    except ValueError:
        return None


def read_throttled_hex(
    runner: Callable[[list[str]], str | None] | None = None,
) -> int | None:
    """Read ``vcgencmd get_throttled``. Missing binary or a failed read returns ``None``."""
    if runner is None:
        binary = shutil.which('vcgencmd')
        if binary is None:
            return None

        def _run(argv: list[str]) -> str | None:
            try:
                completed = subprocess.run(  # noqa: S603  # nosec B603
                    argv,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=1.0,
                )
            except (OSError, subprocess.TimeoutExpired):
                return None
            if completed.returncode != 0:
                return None
            return completed.stdout

        runner = _run
        output = runner([binary, 'get_throttled'])
    else:
        output = runner(['vcgencmd', 'get_throttled'])
    if output is None:
        return None
    return parse_throttled(output)


def read_fan_rpm(hwmon_root: Path = Path('/sys/class/hwmon')) -> int | None:
    """Read the first available hwmon fan RPM."""
    if not hwmon_root.is_dir():
        return None
    for fan_input in sorted(hwmon_root.glob('hwmon*/fan*_input')):
        text = _read_text(fan_input)
        if text is None:
            continue
        try:
            return int(text.strip())
        except ValueError:
            continue
    return None


def read_mem_used_pct(meminfo_path: Path = Path('/proc/meminfo')) -> float | None:
    """Return used RAM percent from ``MemTotal`` and ``MemAvailable``."""
    text = _read_text(meminfo_path)
    if text is None:
        return None
    total_kb: float | None = None
    available_kb: float | None = None
    for line in text.splitlines():
        if line.startswith('MemTotal:'):
            total_kb = float(line.split()[1])
        elif line.startswith('MemAvailable:'):
            available_kb = float(line.split()[1])
    if total_kb is None or available_kb is None or total_kb <= 0.0:
        return None
    used = (1.0 - (available_kb / total_kb)) * 100.0
    return used if math.isfinite(used) else None


def read_disk_free_gb(path: str = '/') -> float | None:
    """Return free disk space in gigabytes."""
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return None
    return float(usage.free) / 1.0e9


def read_wifi_rssi_dbm(wireless_path: Path = Path('/proc/net/wireless')) -> float | None:
    """Return numeric RSSI in dBm from ``/proc/net/wireless``. Never reads SSIDs."""
    text = _read_text(wireless_path)
    if text is None:
        return None
    for line in text.splitlines():
        if ':' not in line:
            continue
        fields = line.split(':', 1)[1].split()
        # status, link, level, noise, ...
        if len(fields) < 3:
            continue
        try:
            rssi = float(fields[2].rstrip('.'))
        except ValueError:
            continue
        if not math.isfinite(rssi):
            continue
        if rssi == 0.0:
            return None
        if 63.0 < rssi <= 255.0:
            rssi -= 256.0
        if rssi >= 0.0:
            return None
        return rssi
    return None


class HostReader:
    """Injectable host readers so unit tests do not need Pi 5 sysfs or vcgencmd."""

    def __init__(
        self,
        *,
        thermal_path: Path = Path('/sys/class/thermal/thermal_zone0/temp'),
        hwmon_root: Path = Path('/sys/class/hwmon'),
        meminfo_path: Path = Path('/proc/meminfo'),
        disk_path: str = '/',
        wireless_path: Path = Path('/proc/net/wireless'),
        throttled_runner: Callable[[list[str]], str | None] | None = None,
    ) -> None:
        self.thermal_path = thermal_path
        self.hwmon_root = hwmon_root
        self.meminfo_path = meminfo_path
        self.disk_path = disk_path
        self.wireless_path = wireless_path
        self.throttled_runner = throttled_runner

    def sample(self) -> HostSample:
        """Read one host snapshot. Unavailable sources become ``None``."""
        return HostSample(
            soc_temp_c=read_soc_temp_c(self.thermal_path),
            throttled_hex=read_throttled_hex(self.throttled_runner),
            fan_rpm=read_fan_rpm(self.hwmon_root),
            mem_used_pct=read_mem_used_pct(self.meminfo_path),
            disk_free_gb=read_disk_free_gb(self.disk_path),
            wifi_rssi_dbm=read_wifi_rssi_dbm(self.wireless_path),
        )
