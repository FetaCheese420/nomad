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

"""RP1 sysfs hardware PWM backend, chip/channel validation, fail-closed safety, and dry run."""

from __future__ import annotations

import errno
import math
from pathlib import Path
import threading
import time

from nomad_motor_driver.controller import DriveOutput, HARD_MAX_DUTY_CYCLE, PinPair
from nomad_motor_driver.pwm_backend import (
    DEFAULT_PWM_HZ,
    discover_rp1_pwm_chip,
    DryRunBackend,
    PwmChannels,
    RP1_PWM_COMPATIBLE,
    SysfsPwmBackend,
    validate_rp1_pwm_chip,
)
import pytest

_ZERO = DriveOutput(PinPair(0.0, 0.0), PinPair(0.0, 0.0))


def _create_fake_pwm_chip(
    sysfs_root: Path,
    chip_index: int,
    *,
    npwm: int = 4,
    compatible: str | None = RP1_PWM_COMPATIBLE,
    device_name: str = '1f00098000.pwm',
    uevent_lines: list[str] | None = None,
    cooling_fan: bool = False,
    pre_export: bool = False,
) -> Path:
    chip_dir = sysfs_root / f'pwmchip{chip_index}'
    chip_dir.mkdir(parents=True, exist_ok=True)
    (chip_dir / 'npwm').write_text(f'{npwm}\n', encoding='utf-8')
    (chip_dir / 'export').write_text('', encoding='utf-8')
    (chip_dir / 'unexport').write_text('', encoding='utf-8')

    dev_target = sysfs_root / '_devices' / f'{chip_index}_{device_name}'
    dev_target.mkdir(parents=True, exist_ok=True)
    if compatible is not None:
        of_node = dev_target / 'of_node'
        of_node.mkdir(exist_ok=True)
        (of_node / 'compatible').write_bytes(compatible.encode('utf-8') + b'\x00')
    if uevent_lines is not None:
        (dev_target / 'uevent').write_text('\n'.join(uevent_lines) + '\n', encoding='utf-8')
    if cooling_fan:
        (dev_target / 'consumer:platform:cooling_fan').mkdir(exist_ok=True)

    device_link = chip_dir / 'device'
    if not device_link.exists():
        device_link.symlink_to(dev_target)

    if pre_export:
        for ch in range(npwm):
            _create_channel_files(chip_dir, ch)
    return chip_dir


def _read_attr(chip_dir: Path, channel: int, attr: str) -> str:
    return (chip_dir / f'pwm{channel}' / attr).read_text(encoding='utf-8').strip()


def _create_channel_files(chip_dir: Path, channel: int) -> Path:
    ch_dir = chip_dir / f'pwm{channel}'
    ch_dir.mkdir(exist_ok=True)
    for attr in ('period', 'duty_cycle', 'enable'):
        attr_path = ch_dir / attr
        if not attr_path.exists():
            attr_path.write_text('0\n', encoding='utf-8')
    polarity_path = ch_dir / 'polarity'
    if not polarity_path.exists():
        polarity_path.write_text('normal\n', encoding='utf-8')
    return ch_dir


class _RecordingSysfsPwmBackend(SysfsPwmBackend):
    """Test helper that records sysfs writes and simulates kernel export/unexport."""

    def __init__(
        self,
        *args: object,
        fail_on: dict[str, OSError] | None = None,
        export_delay_sec: float = 0.0,
        **kwargs: object,
    ) -> None:
        super().__init__(*args, **kwargs)  # type: ignore[arg-type]
        self.write_log: list[tuple[str, str]] = []
        self._fail_on = fail_on or {}
        self._export_delay_sec = export_delay_sec

    def _write_sysfs(self, path: Path, value: str) -> None:
        rel = (
            str(path.relative_to(self._chip_dir))
            if self._chip_dir is not None and path.is_relative_to(self._chip_dir)
            else path.name
        )
        self.write_log.append((rel, value))
        if rel in self._fail_on:
            raise self._fail_on[rel]
        super()._write_sysfs(path, value)
        if path.name == 'export' and self._chip_dir is not None:
            ch = int(value)
            chip_dir = self._chip_dir
            if self._export_delay_sec > 0.0:

                def _delayed() -> None:
                    time.sleep(self._export_delay_sec)
                    _create_channel_files(chip_dir, ch)

                threading.Thread(target=_delayed, daemon=True).start()
            else:
                _create_channel_files(chip_dir, ch)


class TestPwmChannels:
    """Validation of the four RP1 PWM0 channel indices."""

    def test_accepts_valid_distinct_channels(self) -> None:
        ch = PwmChannels(0, 1, 2, 3)
        assert ch.as_tuple() == (0, 1, 2, 3)
        assert PwmChannels(3, 2, 1, 0).as_tuple() == (3, 2, 1, 0)

    @pytest.mark.parametrize(
        'args',
        [
            (True, 1, 2, 3),
            (0, False, 2, 3),
            (0, 1, True, 3),
            (0, 1, 2, False),
        ],
    )
    def test_rejects_bool_channels(self, args: tuple[object, ...]) -> None:
        with pytest.raises(TypeError):
            PwmChannels(*args)  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        'args',
        [
            (-1, 1, 2, 3),
            (0, -1, 2, 3),
            (0, 1, -1, 3),
            (0, 1, 2, -1),
            (0, 1, 2, 4),
            (12, 13, 18, 19),
            (-2, 1, 2, 3),
            (0, 0, 2, 3),
            (1, 2, 3, 1),
        ],
    )
    def test_rejects_unset_out_of_range_and_duplicate_channels(
        self,
        args: tuple[int, int, int, int],
    ) -> None:
        with pytest.raises(ValueError):
            PwmChannels(*args)


class TestRp1ChipDiscovery:
    """RP1 4-channel header PWM chip auto-detection and strict validation."""

    def test_auto_detects_rp1_header_chip_ignoring_other_and_fan_chips(
        self,
        tmp_path: Path,
    ) -> None:
        _create_fake_pwm_chip(
            tmp_path,
            0,
            npwm=2,
            compatible='pwm-gpio',
            device_name='pwm-gpio.0',
        )
        _create_fake_pwm_chip(
            tmp_path,
            1,
            npwm=4,
            compatible=RP1_PWM_COMPATIBLE,
            device_name='1f0009c000.pwm',
            cooling_fan=True,
        )
        expected = _create_fake_pwm_chip(
            tmp_path,
            2,
            npwm=4,
            compatible=RP1_PWM_COMPATIBLE,
            device_name='1f00098000.pwm',
        )
        assert discover_rp1_pwm_chip(tmp_path) == expected

    def test_auto_detects_via_uevent_compatible_fallback(self, tmp_path: Path) -> None:
        expected = _create_fake_pwm_chip(
            tmp_path,
            0,
            npwm=4,
            compatible=None,
            device_name='1f00098000.pwm',
            uevent_lines=[
                f'OF_COMPATIBLE_0={RP1_PWM_COMPATIBLE}',
                'OF_FULLNAME=/axi/pcie@1000120000/rp1/pwm@98000',
            ],
        )
        assert discover_rp1_pwm_chip(tmp_path) == expected

    def test_fails_when_no_rp1_chip_or_missing_sysfs_root(self, tmp_path: Path) -> None:
        with pytest.raises(RuntimeError):
            discover_rp1_pwm_chip(tmp_path / 'does_not_exist')
        _create_fake_pwm_chip(tmp_path, 0, npwm=2, compatible='brcm,bcm2835-pwm')
        with pytest.raises(RuntimeError):
            discover_rp1_pwm_chip(tmp_path)

    def test_explicit_chip_validation_rejects_mismatched_and_fan_chips(
        self,
        tmp_path: Path,
    ) -> None:
        valid = _create_fake_pwm_chip(
            tmp_path,
            0,
            npwm=4,
            compatible=RP1_PWM_COMPATIBLE,
            device_name='1f00098000.pwm',
        )
        _create_fake_pwm_chip(
            tmp_path,
            1,
            npwm=4,
            compatible=RP1_PWM_COMPATIBLE,
            device_name='1f0009c000.pwm',
        )
        _create_fake_pwm_chip(
            tmp_path,
            2,
            npwm=2,
            compatible=RP1_PWM_COMPATIBLE,
            device_name='1f00098000.pwm',
        )
        _create_fake_pwm_chip(
            tmp_path,
            3,
            npwm=4,
            compatible='brcm,bcm2835-pwm',
            device_name='fe20c000.pwm',
        )
        assert validate_rp1_pwm_chip(0, tmp_path) == valid
        with pytest.raises(RuntimeError, match='cooling-fan'):
            validate_rp1_pwm_chip(1, tmp_path)
        with pytest.raises(RuntimeError, match='npwm'):
            validate_rp1_pwm_chip(2, tmp_path)
        with pytest.raises(RuntimeError, match='non-RP1'):
            validate_rp1_pwm_chip(3, tmp_path)
        with pytest.raises(RuntimeError, match='does not exist'):
            validate_rp1_pwm_chip(9, tmp_path)
        with pytest.raises(TypeError):
            validate_rp1_pwm_chip(True, tmp_path)
        with pytest.raises(ValueError):
            validate_rp1_pwm_chip(-1, tmp_path)


class TestSysfsPwmBackend:
    """20 kHz period, hard duty cap, fail-closed safety, reversal ordering, and shutdown."""

    def test_validates_constructor_parameters(self, tmp_path: Path) -> None:
        ch = PwmChannels(0, 1, 2, 3)
        with pytest.raises(ValueError):
            SysfsPwmBackend(ch, pwm_hz=0, sysfs_root=tmp_path)
        with pytest.raises(ValueError):
            SysfsPwmBackend(ch, pwm_hz=20_001, sysfs_root=tmp_path)
        with pytest.raises(TypeError):
            SysfsPwmBackend(ch, pwm_hz=True, sysfs_root=tmp_path)
        with pytest.raises(ValueError):
            SysfsPwmBackend(ch, pwm_chip=-2, sysfs_root=tmp_path)
        with pytest.raises(TypeError):
            SysfsPwmBackend(ch, pwm_chip=False, sysfs_root=tmp_path)
        with pytest.raises(ValueError, match='HARD_MAX_DUTY_CYCLE'):
            SysfsPwmBackend(ch, max_duty_cycle=0.51, sysfs_root=tmp_path)
        with pytest.raises(TypeError):
            SysfsPwmBackend(
                ch,
                allow_full_duty_for_6v_rail=1,  # type: ignore[arg-type]
                sysfs_root=tmp_path,
            )

    def test_start_sets_20khz_period_after_zeroing_enable_and_duty(
        self,
        tmp_path: Path,
    ) -> None:
        chip_dir = _create_fake_pwm_chip(tmp_path, 0)
        backend = _RecordingSysfsPwmBackend(
            PwmChannels(0, 1, 2, 3),
            pwm_hz=DEFAULT_PWM_HZ,
            sysfs_root=tmp_path,
        )
        assert backend.period_ns == 50_000
        assert backend.max_duty_ns == 25_000

        backend.start()
        try:
            assert backend.chip_dir == chip_dir
            for ch in range(4):
                assert _read_attr(chip_dir, ch, 'period') == '50000'
                assert _read_attr(chip_dir, ch, 'duty_cycle') == '0'
                assert _read_attr(chip_dir, ch, 'enable') == '0'
                # Verify enable=0, polarity=normal, and duty_cycle=0 happen before period write.
                idx_enable = backend.write_log.index((f'pwm{ch}/enable', '0'))
                idx_polarity = backend.write_log.index((f'pwm{ch}/polarity', 'normal'))
                idx_duty = backend.write_log.index((f'pwm{ch}/duty_cycle', '0'))
                idx_period = backend.write_log.index((f'pwm{ch}/period', '50000'))
                assert idx_enable < idx_polarity < idx_period
                assert idx_duty < idx_period
        finally:
            backend.stop()

    def test_start_forces_normal_polarity_when_previously_inversed(self, tmp_path: Path) -> None:
        chip_dir = _create_fake_pwm_chip(tmp_path, 0, pre_export=True)
        for ch in range(4):
            (chip_dir / f'pwm{ch}' / 'polarity').write_text('inversed\n', encoding='utf-8')
        backend = _RecordingSysfsPwmBackend(
            PwmChannels(0, 1, 2, 3),
            pwm_hz=DEFAULT_PWM_HZ,
            sysfs_root=tmp_path,
        )
        backend.start()
        try:
            for ch in range(4):
                assert _read_attr(chip_dir, ch, 'polarity') == 'normal'
                idx_enable = backend.write_log.index((f'pwm{ch}/enable', '0'))
                idx_polarity = backend.write_log.index((f'pwm{ch}/polarity', 'normal'))
                assert idx_enable < idx_polarity
        finally:
            backend.stop()

    def test_hard_50_percent_duty_cap_enforced_independently(self, tmp_path: Path) -> None:
        chip_dir = _create_fake_pwm_chip(tmp_path, 0, pre_export=True)
        backend = _RecordingSysfsPwmBackend(
            PwmChannels(0, 1, 2, 3),
            pwm_hz=20_000,
            sysfs_root=tmp_path,
        )
        backend.start()
        try:
            assert pytest.approx(0.50) == HARD_MAX_DUTY_CYCLE
            backend.write(DriveOutput(PinPair(0.95, 0.0), PinPair(0.0, 1.5)))
            assert _read_attr(chip_dir, 0, 'duty_cycle') == '25000'
            assert _read_attr(chip_dir, 0, 'enable') == '1'
            assert _read_attr(chip_dir, 3, 'duty_cycle') == '25000'
            assert _read_attr(chip_dir, 3, 'enable') == '1'
        finally:
            backend.stop()

    def test_explicit_6v_rail_opt_in_unlocks_higher_duty(self, tmp_path: Path) -> None:
        chip_dir = _create_fake_pwm_chip(tmp_path, 0, pre_export=True)
        backend = _RecordingSysfsPwmBackend(
            PwmChannels(0, 1, 2, 3),
            pwm_hz=20_000,
            max_duty_cycle=0.80,
            allow_full_duty_for_6v_rail=True,
            sysfs_root=tmp_path,
        )
        backend.start()
        try:
            backend.write(DriveOutput(PinPair(0.80, 0.0), PinPair(0.0, 1.0)))
            assert _read_attr(chip_dir, 0, 'duty_cycle') == '40000'
            assert _read_attr(chip_dir, 3, 'duty_cycle') == '40000'
        finally:
            backend.stop()

    @pytest.mark.parametrize(
        'bad_pair',
        [
            PinPair(math.nan, 0.0),
            PinPair(0.0, math.nan),
            PinPair(math.inf, 0.0),
            PinPair(-math.inf, 0.0),
            PinPair(-0.25, 0.0),
            PinPair(0.0, -0.25),
            PinPair(0.25, 0.25),
            PinPair(0.25, math.nan),
            PinPair(1.0e-9, 0.0),
        ],
    )
    def test_non_finite_negative_and_dual_active_fail_closed_to_zero(
        self,
        tmp_path: Path,
        bad_pair: PinPair,
    ) -> None:
        chip_dir = _create_fake_pwm_chip(tmp_path, 0, pre_export=True)
        backend = _RecordingSysfsPwmBackend(
            PwmChannels(0, 1, 2, 3),
            pwm_hz=20_000,
            sysfs_root=tmp_path,
        )
        backend.start()
        try:
            # First drive channel 0 active so fail-closed must actively turn it off.
            backend.write(DriveOutput(PinPair(0.30, 0.0), PinPair(0.0, 0.0)))
            assert (chip_dir / 'pwm0' / 'enable').read_text(encoding='utf-8').strip() == '1'

            backend.write(DriveOutput(bad_pair, PinPair(0.0, 0.0)))
            for ch in (0, 1):
                assert _read_attr(chip_dir, ch, 'duty_cycle') == '0'
                assert _read_attr(chip_dir, ch, 'enable') == '0'
        finally:
            backend.stop()

    def test_reversal_zeros_inactive_channel_before_driving_active_channel(
        self,
        tmp_path: Path,
    ) -> None:
        _create_fake_pwm_chip(tmp_path, 0, pre_export=True)
        backend = _RecordingSysfsPwmBackend(
            PwmChannels(0, 1, 2, 3),
            pwm_hz=20_000,
            sysfs_root=tmp_path,
        )
        backend.start()
        try:
            # Forward on left (ch 0)
            backend.write(DriveOutput(PinPair(0.30, 0.0), PinPair(0.0, 0.0)))
            backend.write_log.clear()

            # Flip directly to reverse (ch 1): ch 0 MUST be zeroed+disabled before ch 1 drives.
            backend.write(DriveOutput(PinPair(0.0, 0.30), PinPair(0.0, 0.0)))
            assert backend.write_log == [
                ('pwm0/duty_cycle', '0'),
                ('pwm0/enable', '0'),
                ('pwm1/duty_cycle', '15000'),
                ('pwm1/enable', '1'),
            ]

            # Flip back to forward (ch 0): ch 1 MUST be zeroed+disabled before ch 0 drives.
            backend.write_log.clear()
            backend.write(DriveOutput(PinPair(0.20, 0.0), PinPair(0.0, 0.0)))
            assert backend.write_log == [
                ('pwm1/duty_cycle', '0'),
                ('pwm1/enable', '0'),
                ('pwm0/duty_cycle', '10000'),
                ('pwm0/enable', '1'),
            ]
        finally:
            backend.stop()

    def test_skips_redundant_writes_when_output_unchanged(self, tmp_path: Path) -> None:
        _create_fake_pwm_chip(tmp_path, 0, pre_export=True)
        backend = _RecordingSysfsPwmBackend(
            PwmChannels(0, 1, 2, 3),
            pwm_hz=20_000,
            sysfs_root=tmp_path,
        )
        backend.start()
        try:
            backend.write_log.clear()
            backend.write(_ZERO)
            assert backend.write_log == []

            cmd = DriveOutput(PinPair(0.25, 0.0), PinPair(0.0, 0.10))
            backend.write(cmd)
            assert len(backend.write_log) == 4
            backend.write_log.clear()
            backend.write(cmd)
            assert backend.write_log == []

            # Updating duty on already-enabled channel writes only duty_cycle.
            backend.write(DriveOutput(PinPair(0.30, 0.0), PinPair(0.0, 0.10)))
            assert backend.write_log == [('pwm0/duty_cycle', '15000')]
        finally:
            backend.stop()

    def test_async_udev_export_wait_and_permission_timeout(self, tmp_path: Path) -> None:
        _create_fake_pwm_chip(tmp_path, 0, pre_export=False)
        backend = _RecordingSysfsPwmBackend(
            PwmChannels(0, 1, 2, 3),
            sysfs_root=tmp_path,
            export_delay_sec=0.02,
            export_timeout_sec=1.0,
        )
        backend.start()
        backend.stop()

        # Without kernel creating pwmN dirs, start() must fail with PermissionError and clean up.
        timeout_root = tmp_path / 'no_udev'
        _create_fake_pwm_chip(timeout_root, 0, pre_export=False)
        plain = SysfsPwmBackend(
            PwmChannels(0, 1, 2, 3),
            sysfs_root=timeout_root,
            export_timeout_sec=0.02,
        )
        with pytest.raises(PermissionError, match='99-nomad-pwm.rules'):
            plain.start()
        assert plain.chip_dir is None

    def test_stop_forces_all_channels_zero_handles_errors_and_is_idempotent(
        self,
        tmp_path: Path,
    ) -> None:
        chip_dir = _create_fake_pwm_chip(tmp_path, 0, pre_export=True)
        backend = _RecordingSysfsPwmBackend(
            PwmChannels(0, 1, 2, 3),
            sysfs_root=tmp_path,
        )
        backend.start()
        backend.write(DriveOutput(PinPair(0.25, 0.0), PinPair(0.0, 0.25)))
        backend.write_log.clear()

        # Inject OSError on channel 0 duty_cycle and unexport; remaining channels MUST still stop.
        backend._fail_on = {
            'pwm0/duty_cycle': OSError(errno.EIO, 'simulated I/O error'),
            'unexport': OSError(errno.EACCES, 'simulated permission error'),
        }
        backend.stop()

        assert _read_attr(chip_dir, 0, 'enable') == '0'
        for ch in (1, 2, 3):
            assert _read_attr(chip_dir, ch, 'duty_cycle') == '0'
            assert _read_attr(chip_dir, ch, 'enable') == '0'

        # Second stop() is a safe no-op.
        backend.write_log.clear()
        backend.stop()
        assert backend.write_log == []

        with pytest.raises(RuntimeError, match='not started'):
            backend.write(_ZERO)

    def test_concurrent_write_and_stop_are_lock_serialized(self, tmp_path: Path) -> None:
        chip_dir = _create_fake_pwm_chip(tmp_path, 0, pre_export=True)
        backend = _RecordingSysfsPwmBackend(
            PwmChannels(0, 1, 2, 3),
            sysfs_root=tmp_path,
        )
        backend.start()
        unexpected: list[Exception] = []
        stop_flag = threading.Event()

        def _writer() -> None:
            toggle = False
            while not stop_flag.is_set():
                toggle = not toggle
                pair = PinPair(0.20, 0.0) if toggle else PinPair(0.0, 0.20)
                try:
                    backend.write(DriveOutput(pair, PinPair(0.0, 0.0)))
                except RuntimeError:
                    break
                except Exception as exc:  # pragma: no cover
                    unexpected.append(exc)
                    break

        worker = threading.Thread(target=_writer)
        worker.start()
        time.sleep(0.03)
        backend.stop()
        stop_flag.set()
        worker.join(timeout=2.0)

        assert not unexpected
        for ch in range(4):
            assert _read_attr(chip_dir, ch, 'duty_cycle') == '0'
            assert _read_attr(chip_dir, ch, 'enable') == '0'


class TestDryRunBackend:
    """Dry-run backend must not leak memory across unbounded writes."""

    def test_default_records_no_unbounded_history(self) -> None:
        backend = DryRunBackend()
        backend.start()
        out = DriveOutput(PinPair(0.2, 0.0), PinPair(0.2, 0.0))
        for _ in range(10_000):
            backend.write(out)
        assert backend.write_count == 10_000
        assert len(backend.writes) == 0
        assert backend.last_output == out
        backend.stop()
        assert backend.stopped

    def test_bounded_history_keeps_most_recent_writes(self) -> None:
        backend = DryRunBackend(max_recorded_writes=3)
        backend.start()
        for i in range(10):
            backend.write(DriveOutput(PinPair(i * 0.01, 0.0), PinPair(0.0, 0.0)))
        assert backend.write_count == 10
        assert len(backend.writes) == 3
        assert [o.left.a for o in backend.writes] == pytest.approx([0.07, 0.08, 0.09])

    def test_rejects_invalid_max_recorded_writes(self) -> None:
        with pytest.raises(ValueError):
            DryRunBackend(max_recorded_writes=-1)
        with pytest.raises(TypeError):
            DryRunBackend(max_recorded_writes=True)
