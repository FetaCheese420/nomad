#!/usr/bin/env python3
"""Write a JLCPCB BOM from a costing bom.csv. The costing file keeps its TOTAL row."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys

JLC_FIELDS = ('Comment', 'Designator', 'Footprint', 'LCSC Part #')


def export_jlc_bom(source: Path, dest: Path) -> int:
    """Group costing rows by value, footprint, and LCSC number. Skip TOTAL."""
    groups: dict[tuple[str, str, str], list[str]] = {}
    order: list[tuple[str, str, str]] = []
    with source.open(newline='', encoding='utf-8') as handle:
        reader = csv.DictReader(handle)
        required = {'Ref', 'Value', 'Footprint', 'LCSC'}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise SystemExit(f'{source} is missing Ref, Value, Footprint, or LCSC')
        for row in reader:
            ref = (row.get('Ref') or '').strip()
            if not ref or ref == 'TOTAL':
                continue
            key = (
                (row.get('Value') or '').strip(),
                (row.get('Footprint') or '').strip(),
                (row.get('LCSC') or '').strip(),
            )
            if key not in groups:
                groups[key] = []
                order.append(key)
            groups[key].append(ref)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=JLC_FIELDS)
        writer.writeheader()
        for key in order:
            comment, footprint, lcsc = key
            writer.writerow(
                {
                    'Comment': comment,
                    'Designator': ','.join(groups[key]),
                    'Footprint': footprint,
                    'LCSC Part #': lcsc,
                }
            )
    return len(order)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bom', type=Path, help='Costing bom.csv')
    parser.add_argument(
        '-o',
        '--output',
        type=Path,
        help='JLC BOM path (default: jlc-bom.csv beside the costing file)',
    )
    args = parser.parse_args(argv)
    dest = args.output if args.output is not None else args.bom.with_name('jlc-bom.csv')
    count = export_jlc_bom(args.bom, dest)
    print(f'wrote {dest} ({count} lines)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
