#!/usr/bin/env python3
"""Write jlc-cpl.csv from KiCad's native position export.

KiCad PCB Y increases downward. The native ``kicad-cli pcb export pos`` file
already negates Y, so Mid Y matches the Gerber origin. Rotation starts from
that native angle and adds the offset that lines KiCad pin 1 up with the
EasyEDA footprint JLCPCB places:

* SOIC, SSOP, TSSOP, WSON-6, and WDFN-8: +270 deg. Those EasyEDA footprints
  put pin 1 at the bottom-left. The matching KiCad footprints put pin 1 at
  the top-left.
* SOT-23-3: +180 deg. EasyEDA pin 1 is bottom-right. KiCad pin 1 is top-left.
* HSOP-8: +0 deg. EasyEDA LMR33630 and KiCad both put pin 1 at the top-left.
* Other parts keep the native rotation.

J3 and J4 use the pad centroid. KiCad places those origins on pin 1.
JLCPCB's 3D assembly preview is the check at order time.
"""

from __future__ import annotations

import csv
from pathlib import Path
import subprocess
import tempfile

import pcbnew

HERE = Path(__file__).resolve().parent
BOARD = HERE / 'nomad-power-board-v4.kicad_pcb'
OUTPUT = HERE / 'jlc-cpl.csv'

ROTATION_OFFSET = {
    'SOIC-8_3.9x4.9mm_P1.27mm': 270.0,
    'SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm': 270.0,
    'TSSOP-10_3x3mm_P0.5mm': 270.0,
    'WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm': 270.0,
    'WDFN-8_3.3x3.3mm_P0.65mm': 270.0,
    'SOT-23': 180.0,
}

CENTROID_REFS = {'J3', 'J4'}


def native_rows() -> list[dict[str, str]]:
    with tempfile.TemporaryDirectory() as tmp:
        pos = Path(tmp) / 'native.csv'
        subprocess.run(
            [
                'kicad-cli',
                'pcb',
                'export',
                'pos',
                '--format',
                'csv',
                '--units',
                'mm',
                '--side',
                'front',
                '-o',
                str(pos),
                str(BOARD),
            ],
            check=True,
        )
        with pos.open(newline='', encoding='utf-8') as handle:
            return list(csv.DictReader(handle))


def centroids() -> dict[str, tuple[float, float]]:
    board = pcbnew.LoadBoard(str(BOARD))
    found: dict[str, tuple[float, float]] = {}
    for ref in CENTROID_REFS:
        footprint = board.FindFootprintByReference(ref)
        if footprint is None:
            raise SystemExit(f'{ref} is missing from the PCB')
        pads = list(footprint.Pads())
        x = sum(pcbnew.ToMM(pad.GetPosition().x) for pad in pads) / len(pads)
        y = sum(pcbnew.ToMM(pad.GetPosition().y) for pad in pads) / len(pads)
        found[ref] = (x, -y)
    return found


def normalize(rotation: float) -> float:
    return rotation % 360.0


def main() -> None:
    centers = centroids()
    rows = []
    for row in native_rows():
        ref = row['Ref']
        package = row['Package']
        rotation = float(row['Rot']) + ROTATION_OFFSET.get(package, 0.0)
        if ref in centers:
            mid_x, mid_y = centers[ref]
        else:
            mid_x = float(row['PosX'])
            mid_y = float(row['PosY'])
        rows.append(
            {
                'Designator': ref,
                'Mid X': f'{mid_x:.4f}',
                'Mid Y': f'{mid_y:.4f}',
                'Layer': 'Top' if row['Side'] == 'top' else 'Bottom',
                'Rotation': f'{normalize(rotation):.1f}',
            }
        )
    rows.sort(key=lambda item: item['Designator'])
    with OUTPUT.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'],
        )
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    main()
