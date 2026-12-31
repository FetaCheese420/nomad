#!/usr/bin/env python3
"""Write a JLCPCB BOM from a costing bom.csv. The costing file keeps its TOTAL row."""

from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path
import sys

JLC_FIELDS = ('Comment', 'Designator', 'Footprint', 'LCSC Part #')


def render_jlc_bom(source: Path) -> tuple[str, int]:
    """Render JLCPCB BOM CSV text from a costing bom.csv. Skips TOTAL."""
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
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=JLC_FIELDS)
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
    return buf.getvalue(), len(order)


def export_jlc_bom(source: Path, dest: Path) -> int:
    """Group costing rows by value, footprint, and LCSC number. Skip TOTAL."""
    rendered, count = render_jlc_bom(source)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open('w', newline='', encoding='utf-8') as handle:
        handle.write(rendered)
    return count


def check_jlc_bom(source: Path, dest: Path) -> tuple[bool, int]:
    """Return (matches, group_count) comparing ``dest`` against rendered ``source``."""
    rendered, count = render_jlc_bom(source)
    if not dest.is_file():
        return False, count
    return dest.read_bytes() == rendered.encode('utf-8'), count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bom', type=Path, help='Costing bom.csv')
    parser.add_argument(
        '-o',
        '--output',
        type=Path,
        help='JLC BOM path (default: jlc-bom.csv beside the costing file)',
    )
    parser.add_argument(
        '--check',
        action='store_true',
        help='Fail if the committed JLC BOM differs from the generated output',
    )
    args = parser.parse_args(argv)
    dest = args.output if args.output is not None else args.bom.with_name('jlc-bom.csv')
    if args.check:
        ok, count = check_jlc_bom(args.bom, dest)
        if not ok:
            print(
                f'{dest} is out of date with {args.bom}; '
                f'regenerate with: python3 scripts/export_jlc_bom.py {args.bom}',
                file=sys.stderr,
            )
            return 1
        print(f'{dest} matches {args.bom} ({count} lines)')
        return 0
    count = export_jlc_bom(args.bom, dest)
    print(f'wrote {dest} ({count} lines)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
