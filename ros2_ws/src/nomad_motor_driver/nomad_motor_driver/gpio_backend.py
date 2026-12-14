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


"""MDD3A outputs. ``LgpioBackend`` talks to the Pi 5; ``DryRunBackend`` does not."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from nomad_motor_driver.controller import DriveOutput, PinPair

# MDD3A datasheet: PWM frequency is DC to 20 kHz.
_MAX_PWM_HZ = 20000


def _zero_output() -> DriveOutput:
    stopped = PinPair(0.0, 0.0)
    return DriveOutput(stopped, stopped)


@dataclass(frozen=True)
class GpioPins:
    """BCM numbers for M1 (left) and M2 (right). Assigned after a continuity check."""

    m1a: int
    m1b: int
    m2a: int
    m2b: int

    def __post_init__(self) -> None:
        pins = self.as_tuple()
        if any(pin < 0 for pin in pins):
            raise ValueError(
                'GPIO pins are unset. Assign gpio_m1a, gpio_m1b, gpio_m2a, and '
                'gpio_m2b before leaving dry-run.'
            )
        if len(set(pins)) != len(pins):
            raise ValueError('GPIO pin numbers must be unique')

    def as_tuple(self) -> tuple[int, int, int, int]:
        return (self.m1a, self.m1b, self.m2a, self.m2b)


class DryRunBackend:
    """Record pin duties and optionally log changes. No hardware is opened."""

    def __init__(self, log: Callable[[str], None] | None = None) -> None:
        self._log = log
        self.output = _zero_output()
        self.writes: list[DriveOutput] = []
        self.started = False
        self.stopped = False

    def start(self) -> None:
        self.started = True

    def write(self, output: DriveOutput) -> None:
        if not self.started:
            raise RuntimeError('dry-run backend is not started')
        if self.stopped:
            return
        self.writes.append(output)
        if output != self.output and self._log is not None:
            self._log(
                'dry-run '
                f'L({output.left.a:.3f},{output.left.b:.3f}) '
                f'R({output.right.a:.3f},{output.right.b:.3f})'
            )
        self.output = output

    def stop(self) -> None:
        if not self.stopped:
            self.started = True
            self.write(_zero_output())
        self.stopped = True


class LgpioBackend:
    """Pi 5 PWM via ``lgpio.tx_pwm`` on four GPIOs. Shutdown drives every pin low."""

    def __init__(self, pins: GpioPins, pwm_hz: int = _MAX_PWM_HZ, chip: int = 4) -> None:
        if not isinstance(pins, GpioPins):
            raise TypeError('pins must be a GpioPins')
        if not 0 < int(pwm_hz) <= _MAX_PWM_HZ:
            raise ValueError(f'pwm_hz must be in (0, {_MAX_PWM_HZ}]')
        if int(chip) < 0:
            raise ValueError('gpio chip must be >= 0')
        self._pins = pins
        self._pwm_hz = int(pwm_hz)
        self._chip = int(chip)
        self._lgpio = None
        self._handle = None
        self._started = False

    def start(self) -> None:
        import lgpio

        self._lgpio = lgpio
        self._handle = lgpio.gpiochip_open(self._chip)
        try:
            for pin in self._pins.as_tuple():
                lgpio.gpio_claim_output(self._handle, pin, level=0)
        except Exception:
            self.stop()
            raise
        self._started = True

    def write(self, output: DriveOutput) -> None:
        if not self._started:
            raise RuntimeError('GPIO backend is not started')
        if self._handle is None:
            return
        self._pwm(self._pins.m1a, output.left.a)
        self._pwm(self._pins.m1b, output.left.b)
        self._pwm(self._pins.m2a, output.right.a)
        self._pwm(self._pins.m2b, output.right.b)

    def stop(self) -> None:
        if self._handle is None or self._lgpio is None:
            self._started = False
            return
        handle = self._handle
        lg = self._lgpio
        self._handle = None
        self._started = False
        try:
            for pin in self._pins.as_tuple():
                _quiet(lg.tx_pwm, handle, pin, 0, 0)
                _quiet(lg.gpio_write, handle, pin, 0)
                _quiet(lg.gpio_free, handle, pin)
        finally:
            lg.gpiochip_close(handle)

    def _pwm(self, pin: int, duty: float) -> None:
        percent = 0.0 if duty <= 0.0 else min(100.0, duty * 100.0)
        self._lgpio.tx_pwm(self._handle, pin, self._pwm_hz, percent)


def _quiet(fn: Callable, *args: object) -> None:
    try:
        fn(*args)
    except Exception:
        return
