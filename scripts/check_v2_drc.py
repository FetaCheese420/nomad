#!/usr/bin/env python3
"""Fail the v2 placement DRC unless the only issues are unrouted connections.

The owner routes the board. Unconnected pads are expected. Any other DRC
violation, and any schematic-parity issue, is a real failure.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys


def main() -> int:
    if len(sys.argv) != 2:
        print('usage: check_v2_drc.py REPORT.json', file=sys.stderr)
        return 2
    report = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    problems: list[str] = []
    for item in report.get('violations', []):
        kind = item.get('type', 'unknown')
        if kind == 'unconnected_items':
            continue
        problems.append(f'{kind}: {item.get("description", "")}')
    for item in report.get('schematic_parity', []):
        problems.append(
            f'schematic parity: {item.get("type", "unknown")}: {item.get("description", "")}'
        )
    unconnected = report.get('unconnected_items', [])
    if problems:
        print('\n'.join(problems), file=sys.stderr)
        return 1
    print(
        'v2 DRC passed: '
        f'{len(unconnected)} unrouted connections remain, '
        'no other violations, schematic parity clean'
    )
    return 0


if __name__ == '__main__':
    sys.exit(main())
