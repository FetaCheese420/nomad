#!/usr/bin/env python3
"""Fail when a v3 or v4 USB-C receptacle does not face outward at the board edge.

The USB4105 footprint marks the mating face with a Dwgs.User line at local
y = +3.675 mm. This check transforms that line into board coordinates and
requires it to sit on the left edge for J1 and the right edge for J2, with
the signal pads inboard of the mating face.
"""

from __future__ import annotations

import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]

# Board outline, mm. Each placed board keeps its own left and right edges.
BOARDS = (
    (ROOT / 'hardware' / 'power-board-v3' / 'nomad-power-board-v3.kicad_pcb', 20.0, 100.0),
    (ROOT / 'hardware' / 'power-board-v4' / 'nomad-power-board-v4.kicad_pcb', 20.0, 92.0),
)
EDGE_TOL = 0.15
MATING_Y = 3.675


def blocks(text: str, token: str) -> list[str]:
    found: list[str] = []
    start = 0
    key = f'({token}'
    while True:
        idx = text.find(key, start)
        if idx < 0:
            return found
        depth = 0
        for i, ch in enumerate(text[idx:], idx):
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
                if depth == 0:
                    found.append(text[idx : i + 1])
                    start = i + 1
                    break
        else:
            raise SystemExit(f'unbalanced {token}')


def footprint(text: str, ref: str) -> str:
    for block in blocks(text, 'footprint'):
        if re.search(rf'\(property "Reference" "{ref}"', block):
            return block
    raise SystemExit(f'{ref} not found')


def pose(block: str) -> tuple[float, float, float]:
    match = re.search(r'\n\t\t\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', block)
    if not match:
        raise SystemExit('footprint pose missing')
    rot = float(match.group(3) or 0.0)
    return float(match.group(1)), float(match.group(2)), rot


def to_board(x: float, y: float, ox: float, oy: float, rot: float) -> tuple[float, float]:
    # KiCad PCB rotation is clockwise on screen, and +Y points down.
    rad = math.radians(rot)
    return (
        ox + x * math.cos(rad) + y * math.sin(rad),
        oy - x * math.sin(rad) + y * math.cos(rad),
    )


def mating_x(block: str) -> float:
    ox, oy, rot = pose(block)
    samples = [to_board(x, MATING_Y, ox, oy, rot)[0] for x in (-4.0, 0.0, 4.0)]
    if max(samples) - min(samples) > 0.05:
        raise SystemExit('mating face is not parallel to a vertical board edge')
    return sum(samples) / len(samples)


def pad_x(block: str, number: str) -> float:
    ox, oy, rot = pose(block)
    for pad in blocks(block, 'pad'):
        if pad.startswith(f'(pad "{number}"'):
            match = re.search(r'\(at ([-\d.]+) ([-\d.]+)', pad)
            if not match:
                break
            return to_board(float(match.group(1)), float(match.group(2)), ox, oy, rot)[0]
    raise SystemExit(f'pad {number} missing')


def check_board(pcb: Path, left: float, right: float) -> list[str]:
    text = pcb.read_text()
    errors: list[str] = []
    checks = (
        ('J1', left, -1.0),
        ('J2', right, 1.0),
    )
    print(pcb.relative_to(ROOT))
    for ref, edge, outward in checks:
        block = footprint(text, ref)
        face = mating_x(block)
        pad = pad_x(block, 'A6')
        if abs(face - edge) > EDGE_TOL:
            errors.append(
                f'{pcb.name}: {ref} mating face is at X={face:.3f} mm, '
                f'not on the board edge X={edge:.1f} mm'
            )
        if (pad - face) * outward > -0.5:
            errors.append(f'{pcb.name}: {ref} pads are not inboard of the mating face')
        side = 'left' if outward < 0 else 'right'
        print(f'{ref}: mating face X={face:.3f} mm, pad A6 X={pad:.3f} mm, expected {side} edge')
    return errors


def main() -> int:
    errors: list[str] = []
    for pcb, left, right in BOARDS:
        errors.extend(check_board(pcb, left, right))
    if errors:
        print('USB-C orientation check failed:')
        for error in errors:
            print(f'  {error}')
        return 1
    print('USB-C receptacles face outward at the board edges')
    return 0


if __name__ == '__main__':
    sys.exit(main())
