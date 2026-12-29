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


"""CLI for dashboard pairing, device listing, and revocation."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from nomad_dashboard.auth import default_state_dir, PAIRING_TTL_SEC, SessionGate


def _state_dir(value: str | None) -> Path:
    if value:
        return Path(value)
    return default_state_dir()


def _print_qr(code: str) -> None:
    try:
        import qrcode
    except ImportError:
        print('QR skipped: install python3-qrcode to print a terminal QR.', file=sys.stderr)
        return
    qr = qrcode.QRCode(border=1)
    qr.add_data(code)
    qr.make(fit=True)
    qr.print_ascii(invert=True)


def pair_main(argv: list[str] | None = None) -> None:
    """Print a one-time pairing code. The dashboard must use the same state dir."""
    parser = argparse.ArgumentParser(
        prog='pair',
        description='Print a one-time NOMAD dashboard pairing code.',
    )
    parser.add_argument('--state-dir', default='', help='Override the dashboard state directory.')
    parser.add_argument('--no-qr', action='store_true', help='Do not print a terminal QR.')
    args = parser.parse_args(argv)
    gate = SessionGate(_state_dir(args.state_dir or None))
    code = gate.begin_pairing()
    print(f'Pairing code: {code}')
    print(f'Valid for {int(PAIRING_TTL_SEC)} seconds, single use.')
    print('Enter it on the dashboard pairing form. Do not paste it into logs or chat.')
    if not args.no_qr:
        _print_qr(code)


def devices_main(argv: list[str] | None = None) -> None:
    """List or revoke paired dashboard devices."""
    parser = argparse.ArgumentParser(
        prog='devices',
        description='List or revoke NOMAD dashboard devices.',
    )
    parser.add_argument('--state-dir', default='', help='Override the dashboard state directory.')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list', help='List paired devices.')
    revoke = sub.add_parser('revoke', help='Revoke a paired device by id.')
    revoke.add_argument('device_id', help='Device id from devices list.')
    args = parser.parse_args(argv)
    gate = SessionGate(_state_dir(args.state_dir or None))
    if args.command == 'list':
        devices = gate.list_devices()
        if not devices:
            print('No paired devices.')
            return
        print(f'{"id":<10} {"name":<32} {"created":<22} last_seen')
        for device in devices:
            print(
                f'{device.device_id:<10} {device.name:<32} {device.created:<22} {device.last_seen}'
            )
        return
    if gate.revoke(args.device_id):
        print(f'Revoked {args.device_id}.')
        return
    print(f'Unknown device id {args.device_id}.', file=sys.stderr)
    raise SystemExit(1)
