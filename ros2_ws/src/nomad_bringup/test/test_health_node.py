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

"""Host throttle decoding, threshold boundaries, fallbacks, and privacy."""

from __future__ import annotations

from pathlib import Path
import re

from nomad_bringup.health_eval import (
    decode_throttled,
    ERROR,
    evaluate_host,
    evaluate_tf,
    HostReader,
    HostSample,
    OK,
    parse_throttled,
    read_throttled_hex,
    read_wifi_rssi_dbm,
    TfSample,
    WARN,
)
import pytest

_MAC_RE = re.compile(r'(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b')
_IPV4_RE = re.compile(r'\b\d{1,3}(?:\.\d{1,3}){3}\b')
_FORBIDDEN_KEYS = frozenset(
    {
        'ssid',
        'bssid',
        'mac',
        'mac_address',
        'ip',
        'ipv4',
        'ipv6',
        'address',
    }
)


def _healthy_host(**overrides: object) -> HostSample:
    values: dict[str, object] = {
        'soc_temp_c': 55.0,
        'throttled_hex': 0,
        'fan_rpm': 2500,
        'mem_used_pct': 40.0,
        'disk_free_gb': 16.0,
        'wifi_rssi_dbm': -50.0,
    }
    values.update(overrides)
    return HostSample(**values)  # type: ignore[arg-type]


class TestThrottledDecode:
    """``vcgencmd get_throttled`` parsing and bit masks."""

    def test_parse_hex_and_prefixed_output(self) -> None:
        assert parse_throttled('throttled=0x0') == 0
        assert parse_throttled('throttled=0x50005') == 0x50005
        assert parse_throttled('0x4') == 0x4
        assert parse_throttled('not-a-value') is None

    def test_decode_live_and_sticky_bits(self) -> None:
        live = decode_throttled(0x5)
        assert live.undervoltage_now is True
        assert live.throttled_now is True
        assert live.live is True
        sticky = decode_throttled(0x50000)
        assert sticky.undervoltage_occurred is True
        assert sticky.sticky is True
        assert sticky.live is False
        clear = decode_throttled(0)
        assert clear.raw == 0
        assert clear.live is False
        assert clear.sticky is False


class TestHostThresholds:
    """OK / WARN / ERROR boundaries for Pi 5 host metrics."""

    def test_healthy_sample_is_ok(self) -> None:
        result = evaluate_host(_healthy_host())
        assert result.level == OK

    @pytest.mark.parametrize(
        ('temp', 'level'),
        [(69.9, OK), (70.0, WARN), (79.9, WARN), (80.0, ERROR)],
    )
    def test_temperature_boundaries(self, temp: float, level: int) -> None:
        assert evaluate_host(_healthy_host(soc_temp_c=temp)).level == level

    def test_throttled_hex_zero_is_ok_live_bits_are_error_sticky_are_warn(self) -> None:
        zero = evaluate_host(_healthy_host(throttled_hex=0x0))
        assert zero.level == OK
        assert zero.message == 'pi5 host healthy'
        assert dict(zero.values)['throttled_hex'] == '0x0'
        assert evaluate_host(_healthy_host(throttled_hex=0x1)).level == ERROR
        assert evaluate_host(_healthy_host(throttled_hex=0x4)).level == ERROR
        assert evaluate_host(_healthy_host(throttled_hex=0x10000)).level == WARN
        assert evaluate_host(_healthy_host(throttled_hex=0x40000)).level == WARN

    def test_unreadable_throttle_flags_are_warn(self) -> None:
        result = evaluate_host(_healthy_host(throttled_hex=None))
        assert result.level == WARN
        assert 'throttle flags unreadable' in result.message
        assert '/dev/vcio' in result.message
        assert 'video' in result.message
        values = dict(result.values)
        assert values['throttled_hex'] == 'unavailable'
        assert values['undervoltage_now'] == 'unavailable'
        assert values['throttled_now'] == 'unavailable'
        assert values['undervoltage_occurred'] == 'unavailable'

    @pytest.mark.parametrize(
        ('disk', 'level'),
        [(4.0, OK), (3.9, WARN), (1.0, WARN), (0.9, ERROR)],
    )
    def test_disk_boundaries(self, disk: float, level: int) -> None:
        assert evaluate_host(_healthy_host(disk_free_gb=disk)).level == level

    @pytest.mark.parametrize(
        ('ram', 'level'),
        [(84.9, OK), (85.0, WARN), (94.9, WARN), (95.0, ERROR)],
    )
    def test_ram_boundaries(self, ram: float, level: int) -> None:
        assert evaluate_host(_healthy_host(mem_used_pct=ram)).level == level

    def test_rssi_warn_at_or_below_minus_75(self) -> None:
        assert evaluate_host(_healthy_host(wifi_rssi_dbm=-74.9)).level == OK
        assert evaluate_host(_healthy_host(wifi_rssi_dbm=-75.0)).level == WARN


class TestHostFallbackAndPrivacy:
    """Unreadable throttle flags WARN. Missing wireless stays non-ERROR."""

    def test_absent_vcgencmd_and_wireless_warn_on_unreadable_throttle(
        self, tmp_path: Path
    ) -> None:
        reader = HostReader(
            thermal_path=tmp_path / 'missing-temp',
            hwmon_root=tmp_path / 'missing-hwmon',
            meminfo_path=tmp_path / 'missing-meminfo',
            disk_path=str(tmp_path),
            wireless_path=tmp_path / 'missing-wireless',
            throttled_runner=lambda _argv: None,
        )
        sample = reader.sample()
        assert sample.throttled_hex is None
        assert sample.wifi_rssi_dbm is None
        result = evaluate_host(
            HostSample(
                soc_temp_c=sample.soc_temp_c,
                throttled_hex=sample.throttled_hex,
                fan_rpm=sample.fan_rpm,
                mem_used_pct=sample.mem_used_pct,
                disk_free_gb=16.0,
                wifi_rssi_dbm=sample.wifi_rssi_dbm,
            )
        )
        assert result.level == WARN
        assert 'throttle flags unreadable' in result.message
        keys = {key for key, _value in result.values}
        assert 'wifi_rssi_dbm' in keys
        assert dict(result.values)['throttled_hex'] == 'unavailable'
        assert dict(result.values)['wifi_rssi_dbm'] == 'unavailable'

    def test_vcgencmd_runner_decodes_without_hardware(self) -> None:
        value = read_throttled_hex(lambda _argv: 'throttled=0x50000\n')
        assert value == 0x50000

    def test_missing_vcgencmd_binary_is_unreadable(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr('nomad_bringup.health_eval.shutil.which', lambda _name: None)
        assert read_throttled_hex() is None
        result = evaluate_host(_healthy_host(throttled_hex=read_throttled_hex()))
        assert result.level == WARN
        assert dict(result.values)['throttled_hex'] == 'unavailable'

    def test_vcgencmd_nonzero_exit_is_unreadable(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            'nomad_bringup.health_eval.shutil.which', lambda _name: '/usr/bin/vcgencmd'
        )

        class _Failed:
            returncode = 1
            stdout = ''
            stderr = "Can't open device file: /dev/vcio\n"

        monkeypatch.setattr(
            'nomad_bringup.health_eval.subprocess.run',
            lambda *_args, **_kwargs: _Failed(),
        )
        value = read_throttled_hex()
        assert value is None
        result = evaluate_host(_healthy_host(throttled_hex=value))
        assert result.level == WARN
        assert 'throttle flags unreadable' in result.message
        assert dict(result.values)['throttled_hex'] == 'unavailable'

    def test_vcgencmd_permission_error_output_is_unreadable(self) -> None:
        value = read_throttled_hex(lambda _argv: "Can't open device file: /dev/vcio\n")
        assert value is None
        result = evaluate_host(_healthy_host(throttled_hex=value))
        assert result.level == WARN
        assert dict(result.values)['throttled_hex'] == 'unavailable'

    def test_wireless_reader_returns_numeric_rssi_only(self, tmp_path: Path) -> None:
        path = tmp_path / 'wireless'
        path.write_text(
            'Inter-| sta-|   Quality        |   Discarded packets\n'
            ' face | tus | link level noise |  nwid  crypt   frag\n'
            ' wlan0: 0000   70.  -42.  -256\n',
            encoding='utf-8',
        )
        assert read_wifi_rssi_dbm(path) == pytest.approx(-42.0)

    def test_wireless_reader_rejects_unassociated_zero(self, tmp_path: Path) -> None:
        path = tmp_path / 'wireless'
        path.write_text(
            'Inter-| sta-|   Quality        |   Discarded packets\n'
            ' face | tus | link level noise |  nwid  crypt   frag\n'
            ' wlan0: 0000   0.  0.  -256\n',
            encoding='utf-8',
        )
        assert read_wifi_rssi_dbm(path) is None

    def test_wireless_reader_converts_unsigned_level(self, tmp_path: Path) -> None:
        path = tmp_path / 'wireless'
        path.write_text(
            'Inter-| sta-|   Quality        |   Discarded packets\n'
            ' face | tus | link level noise |  nwid  crypt   frag\n'
            ' wlan0: 0000   70.  214.  -256\n',
            encoding='utf-8',
        )
        assert read_wifi_rssi_dbm(path) == pytest.approx(-42.0)

    def test_privacy_fields_are_absent(self) -> None:
        host = evaluate_host(_healthy_host())
        tf_status = evaluate_tf(TfSample(laser_tf_ok=True, odom_tf_age_sec=None), use_slam=False)
        for result in (host, tf_status):
            keys = {key.lower() for key, _value in result.values}
            assert keys.isdisjoint(_FORBIDDEN_KEYS)
            blob = ' '.join([result.message, *[f'{k}={v}' for k, v in result.values]])
            assert 'ssid' not in blob.lower()
            assert 'bssid' not in blob.lower()
            assert _MAC_RE.search(blob) is None
            assert _IPV4_RE.search(blob) is None


class TestTfThresholds:
    """Laser TF is always required; odom TF is enforced only with SLAM."""

    def test_laser_tf_present_is_ok_without_slam(self) -> None:
        result = evaluate_tf(TfSample(laser_tf_ok=True, odom_tf_age_sec=None), use_slam=False)
        assert result.level == OK

    def test_missing_laser_tf_is_error(self) -> None:
        result = evaluate_tf(TfSample(laser_tf_ok=False, odom_tf_age_sec=0.1), use_slam=False)
        assert result.level == ERROR

    def test_slam_odom_age_boundaries(self) -> None:
        ok = evaluate_tf(TfSample(laser_tf_ok=True, odom_tf_age_sec=0.49), use_slam=True)
        warn = evaluate_tf(TfSample(laser_tf_ok=True, odom_tf_age_sec=0.5), use_slam=True)
        still_warn = evaluate_tf(TfSample(laser_tf_ok=True, odom_tf_age_sec=1.0), use_slam=True)
        stale = evaluate_tf(TfSample(laser_tf_ok=True, odom_tf_age_sec=1.01), use_slam=True)
        missing = evaluate_tf(TfSample(laser_tf_ok=True, odom_tf_age_sec=None), use_slam=True)
        assert ok.level == OK
        assert warn.level == WARN
        assert still_warn.level == WARN
        assert stale.level == ERROR
        assert missing.level == ERROR
