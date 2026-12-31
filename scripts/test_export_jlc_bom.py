#!/usr/bin/env python3
"""Unit tests for scripts/export_jlc_bom.py."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import export_jlc_bom  # noqa: E402


class TestExportJlcBom(unittest.TestCase):
    """Verify JLC BOM rendering and --check drift detection."""

    def test_repo_v3_and_v4_jlc_boms_match_generator(self) -> None:
        for board in ('power-board-v3', 'power-board-v4'):
            bom = REPO_ROOT / 'hardware' / board / 'bom.csv'
            self.assertEqual(export_jlc_bom.main(['--check', str(bom)]), 0)

    def test_check_detects_missing_and_drifted_output(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bom = root / 'bom.csv'
            dest = root / 'jlc-bom.csv'
            bom.write_text(
                'Ref,Qty,Value,MPN,LCSC,Footprint\n'
                'R1,1,10k,RC0603,C25804,Resistor_SMD:R_0603_1608Metric\n'
                'R2,1,10k,RC0603,C25804,Resistor_SMD:R_0603_1608Metric\n'
                'TOTAL,2,,,,\n',
                encoding='utf-8',
            )
            self.assertEqual(export_jlc_bom.main(['--check', str(bom)]), 1)
            self.assertEqual(export_jlc_bom.main([str(bom)]), 0)
            self.assertEqual(export_jlc_bom.main(['--check', str(bom)]), 0)
            dest.write_text(dest.read_text(encoding='utf-8') + 'stale\n', encoding='utf-8')
            self.assertEqual(export_jlc_bom.main(['--check', str(bom)]), 1)


if __name__ == '__main__':
    unittest.main()
