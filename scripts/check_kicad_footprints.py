#!/usr/bin/env python3
"""Fail when a schematic symbol's pin numbers do not match its footprint pads.

KiCad ERC does not compare pin numbers with footprint pads, and the power-board
PCBs are still unplaced, so a 2-pin symbol on a 4-pad shunt or a 4-pin connector
on a 6-pad Qwiic footprint would otherwise pass CI.

The v2 Pololu sockets use every pad number, so pad-set equality cannot catch a
mirrored pin map. This script also exports the v2 netlist and checks the socket
pins against the top-view map.
"""

from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess  # nosec B404
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SCH_DIRS = (
    ROOT / 'hardware' / 'power-board',
    ROOT / 'hardware' / 'power-board-v2',
    ROOT / 'hardware' / 'power-board-v3',
    ROOT / 'hardware' / 'power-board-v4',
)
V2_SCHEMATIC = ROOT / 'hardware' / 'power-board-v2' / 'nomad-power-board-v2.kicad_sch'

PIN_RE = re.compile(r'\(number "([^"]+)"')
PAD_RE = re.compile(r'\(pad "([^"]*)"')

# Top view, PinSocket_2x06_P2.54mm_Vertical at 0 degrees, module pins on the
# left and the module body on the right. Pin 1 is the square pad.
V2_SOCKET_NETS = {
    'U1': {
        '1': '+5V',
        '2': '+5V',
        '3': 'GND',
        '4': 'GND',
        '5': 'GND',
        '6': 'GND',
        '7': 'VIN_20',
        '8': 'VIN_20',
        '12': 'EN_5V',
    },
    'U2': {
        '1': '+6V_PRE',
        '2': '+6V_PRE',
        '3': 'GND',
        '4': 'GND',
        '5': 'GND',
        '6': 'GND',
        '7': 'VIN_20',
        '8': 'VIN_20',
        '12': 'EN_6V',
    },
}
V2_OPEN_PINS = ('9', '10', '11')


def _blocks(text: str, opener: str) -> list[str]:
    """Return top-level s-expression blocks that start with opener."""
    blocks: list[str] = []
    start = 0
    while True:
        index = text.find(opener, start)
        if index < 0:
            return blocks
        depth = 0
        for cursor, char in enumerate(text[index:], index):
            if char == '(':
                depth += 1
            elif char == ')':
                depth -= 1
                if depth == 0:
                    blocks.append(text[index : cursor + 1])
                    start = cursor + 1
                    break
        else:
            raise ValueError(f'unbalanced s-expression starting at {index}')


def library_pins(schematic: str) -> dict[str, set[str]]:
    """Map each embedded lib_id to the pin numbers declared on that symbol."""
    lib_start = schematic.find('(lib_symbols')
    if lib_start < 0:
        return {}
    lib_text = _blocks(schematic[lib_start:], '(lib_symbols')[0]
    pins: dict[str, set[str]] = {}
    for block in _blocks(lib_text, '(symbol "'):
        name_match = re.match(r'\(symbol "([^"]+)"', block)
        if name_match is None:
            continue
        name = name_match.group(1)
        # Unit drawings are nested as Name_0_1 / Name_1_1. Keep the parent id.
        if re.search(r'_\d+_\d+$', name):
            continue
        pins[name] = set(PIN_RE.findall(block))
    return pins


def placed_symbols(schematic: str) -> list[tuple[str, str, str]]:
    """Return (reference, lib_id, footprint) for each placed symbol."""
    body = schematic
    lib_start = schematic.find('(lib_symbols')
    if lib_start >= 0:
        lib_block = _blocks(schematic[lib_start:], '(lib_symbols')[0]
        body = schematic.replace(lib_block, '', 1)
    placed: list[tuple[str, str, str]] = []
    for block in _blocks(body, '(symbol\n'):
        lib_match = re.search(r'\(lib_id "([^"]+)"\)', block)
        if lib_match is None:
            continue
        ref_match = re.search(r'\(property "Reference" "([^"]+)"', block)
        fp_match = re.search(r'\(property "Footprint" "([^"]*)"', block)
        reference = ref_match.group(1) if ref_match else '?'
        footprint = fp_match.group(1) if fp_match else ''
        placed.append((reference, lib_match.group(1), footprint))
    return placed


def footprint_roots() -> list[Path]:
    """Return footprint library roots, honoring KICAD10_FOOTPRINT_DIR."""
    roots: list[Path] = []
    env = os.environ.get('KICAD10_FOOTPRINT_DIR')
    if env:
        roots.append(Path(env))
    roots.append(Path('/usr/share/kicad/footprints'))
    return roots


def footprint_path(footprint: str, project_pretty: Path) -> Path | None:
    if ':' not in footprint:
        return None
    library, name = footprint.split(':', 1)
    candidates = [project_pretty / f'{library}.pretty' / f'{name}.kicad_mod']
    for root in footprint_roots():
        candidates.append(root / f'{library}.pretty' / f'{name}.kicad_mod')
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def footprint_pads(path: Path) -> set[str]:
    text = path.read_text(encoding='utf-8')
    return {pad for pad in PAD_RE.findall(text) if pad}


def check_schematic(path: Path) -> list[str]:
    text = path.read_text(encoding='utf-8')
    pins_by_lib = library_pins(text)
    errors: list[str] = []
    project_pretty = path.parent / 'lib'
    for reference, lib_id, footprint in placed_symbols(text):
        if not footprint:
            if reference.startswith('#'):
                continue
            errors.append(f'{path.name}: {reference} has no footprint')
            continue
        pins = pins_by_lib.get(lib_id)
        if pins is None:
            errors.append(f'{path.name}: {reference} lib_id {lib_id} is not in lib_symbols')
            continue
        resolved = footprint_path(footprint, project_pretty)
        if resolved is None:
            errors.append(f'{path.name}: {reference} footprint {footprint} was not found')
            continue
        pads = footprint_pads(resolved)
        missing_pads = sorted(pins - pads)
        missing_pins = sorted(pads - pins)
        if missing_pads or missing_pins:
            errors.append(
                f'{path.name}: {reference} ({lib_id} / {footprint}) '
                f'pins {sorted(pins)} pads {sorted(pads)}; '
                f'pins without pads {missing_pads}; pads without pins {missing_pins}'
            )
    return errors


def _net_name(raw: str) -> str:
    return raw[1:] if raw.startswith('/') else raw


def check_v2_pin_map(schematic: Path) -> list[str]:
    """Check the v2 socket nets. Pad numbers alone cannot see a mirrored map."""
    kicad_cli = shutil.which('kicad-cli')
    if kicad_cli is None:
        return ['kicad-cli is required to check the v2 socket pin map']
    errors: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        netlist = Path(tmp) / 'v2.net'
        completed = subprocess.run(  # nosec B603
            [
                kicad_cli,
                'sch',
                'export',
                'netlist',
                '--format',
                'kicadsexpr',
                '-o',
                str(netlist),
                str(schematic),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if completed.returncode != 0 or not netlist.is_file():
            detail = (
                completed.stderr.strip() or completed.stdout.strip() or 'netlist export failed'
            )
            return [f'v2 netlist export failed: {detail}']
        text = netlist.read_text(encoding='utf-8')
    pin_nets: dict[tuple[str, str], str] = {}
    for block in text.split('(net\n')[1:]:
        name_match = re.search(r'\(name "([^"]+)"\)', block)
        if name_match is None:
            continue
        name = _net_name(name_match.group(1))
        for ref, pin in re.findall(r'\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', block):
            pin_nets[(ref, pin)] = name
    for ref, expected in V2_SOCKET_NETS.items():
        for pin, net in expected.items():
            actual = pin_nets.get((ref, pin))
            if actual != net:
                errors.append(f'{schematic.name}: {ref} pin {pin} is on {actual}, expected {net}')
        for pin in V2_OPEN_PINS:
            actual = pin_nets.get((ref, pin), '')
            if not actual.startswith('unconnected-'):
                errors.append(f'{schematic.name}: {ref} pin {pin} is on {actual}, expected open')
    return errors


def main() -> int:
    sheets: list[Path] = []
    for directory in SCH_DIRS:
        found = sorted(directory.glob('*.kicad_sch'))
        if not found:
            print(f'no schematics found in {directory}', file=sys.stderr)
            return 1
        sheets.extend(found)
    errors: list[str] = []
    checked = 0
    for sheet in sheets:
        sheet_errors = check_schematic(sheet)
        errors.extend(sheet_errors)
        checked += 1
    errors.extend(check_v2_pin_map(V2_SCHEMATIC))
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'footprint pin check passed on {checked} sheets')
    return 0


if __name__ == '__main__':
    sys.exit(main())
