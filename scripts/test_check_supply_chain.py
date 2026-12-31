#!/usr/bin/env python3
"""Unit tests for scripts/check_supply_chain.py."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_supply_chain  # noqa: E402


class TestCheckSupplyChain(unittest.TestCase):
    """Repo pins pass; unpinned actions and unverified downloads fail."""

    def test_repo_pins_pass(self) -> None:
        self.assertEqual(check_supply_chain.main(ROOT), 0)

    def test_unpinned_action_fails(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            workflows = root / '.github' / 'workflows'
            workflows.mkdir(parents=True)
            (workflows / 'ci.yml').write_text(
                'jobs:\n  x:\n    steps:\n      - uses: actions/checkout@v4\n',
                encoding='utf-8',
            )
            self.assertGreater(check_supply_chain.check_action_pins(root), 0)

    def test_sha_pinned_action_passes(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            workflows = root / '.github' / 'workflows'
            workflows.mkdir(parents=True)
            (workflows / 'ci.yml').write_text(
                'jobs:\n  x:\n    steps:\n'
                '      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n',
                encoding='utf-8',
            )
            self.assertEqual(check_supply_chain.check_action_pins(root), 0)

    def test_unverified_actionlint_download_fails(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            workflows = root / '.github' / 'workflows'
            workflows.mkdir(parents=True)
            (workflows / 'ci.yml').write_text(
                'run: curl -fsSL https://example.invalid/actionlint.tar.gz\n',
                encoding='utf-8',
            )
            self.assertGreater(check_supply_chain.check_actionlint_download(root), 0)

    def test_sync_script_is_idempotent_on_repo(self) -> None:
        import sync_ros_image_pin

        self.assertEqual(sync_ros_image_pin.main(ROOT), 0)
        self.assertEqual(check_supply_chain.check_image(ROOT), 0)

    def test_unpinned_kicad_image_fails(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            workflows = root / '.github' / 'workflows'
            workflows.mkdir(parents=True)
            (workflows / 'ci.yml').write_text(
                'container: kicad/kicad:10.0.9\n',
                encoding='utf-8',
            )
            self.assertGreater(check_supply_chain.check_kicad_image(root), 0)

    def test_repo_precommit_hooks_are_sha_pinned(self) -> None:
        self.assertEqual(check_supply_chain.check_precommit_pins(ROOT), 0)

    def test_mutable_precommit_tag_fails(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / '.pre-commit-config.yaml').write_text(
                'repos:\n  - repo: https://example.invalid/hooks\n    rev: v1.0.0\n',
                encoding='utf-8',
            )
            self.assertGreater(check_supply_chain.check_precommit_pins(root), 0)

    def test_deprecated_localhost_env_fails(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            workflows = root / '.github' / 'workflows'
            workflows.mkdir(parents=True)
            (root / 'scripts').mkdir()
            (root / 'docs').mkdir()
            (workflows / 'ci.yml').write_text(
                'env:\n  ROS_LOCALHOST_ONLY: "1"\n',
                encoding='utf-8',
            )
            self.assertGreater(check_supply_chain.check_discovery_env(root), 0)


if __name__ == '__main__':
    unittest.main()
