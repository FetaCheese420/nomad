#!/usr/bin/env python3
"""Fail when a v4 footprint treats duplicate pad numbers as jumpers.

Separate pads that share a number and do not touch are invisible to the
ratsnest and to unconnected-item DRC when this flag is yes. Power-board v4
keeps every footprint on no, including the Q8 drain pads that overlap.
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
V4 = ROOT / 'hardware' / 'power-board-v4'
FLAG = 'duplicate_pad_numbers_are_jumpers yes'


def main() -> int:
    paths = sorted(V4.glob('lib/nomad_v4.pretty/*.kicad_mod'))
    paths.append(V4 / 'nomad-power-board-v4.kicad_pcb')
    errors: list[str] = []
    checked = 0
    for path in paths:
        if not path.is_file():
            errors.append(f'missing {path.relative_to(ROOT)}')
            continue
        checked += 1
        text = path.read_text(encoding='utf-8')
        if FLAG in text:
            errors.append(f'{path.relative_to(ROOT)} sets {FLAG}')
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'v4 footprint jumper check passed on {checked} files')
    return 0


if __name__ == '__main__':
    sys.exit(main())
