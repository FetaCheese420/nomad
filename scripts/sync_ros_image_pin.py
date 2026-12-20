#!/usr/bin/env python3
"""Copy the ros:lyrical digest from docker/Dockerfile into workflow container pins.

Dependabot's docker ecosystem updates docker/Dockerfile. It does not edit a
workflow ``container:`` key. After a Dockerfile bump, run this script and
commit the workflow change. ``scripts/check_supply_chain.py`` fails CI while
the pins disagree.
"""

from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
FROM_RE = re.compile(r'^FROM\s+(\S+)\s*$', re.MULTILINE)
IMAGE_RE = re.compile(r'ros:lyrical@sha256:[0-9a-f]{64}')


def dockerfile_image(root: Path = ROOT) -> str:
    """Return the single FROM image reference."""
    text = (root / 'docker' / 'Dockerfile').read_text(encoding='utf-8')
    found = FROM_RE.findall(text)
    if len(found) != 1:
        raise SystemExit(f'docker/Dockerfile must contain exactly one FROM, found {len(found)}')
    image = found[0]
    if IMAGE_RE.fullmatch(image) is None:
        raise SystemExit(
            f'docker/Dockerfile must be ros:lyrical@sha256:<64 hex chars>, found {image!r}'
        )
    return image


def sync_workflows(image: str, root: Path = ROOT) -> int:
    """Rewrite every ros:lyrical digest pin under .github/workflows. Return files changed."""
    changed = 0
    workflows = sorted((root / '.github' / 'workflows').glob('*.yml'))
    workflows.extend(sorted((root / '.github' / 'workflows').glob('*.yaml')))
    for path in workflows:
        original = path.read_text(encoding='utf-8')
        updated = IMAGE_RE.sub(image, original)
        if updated != original:
            path.write_text(updated, encoding='utf-8')
            changed += 1
            print(f'updated {path.relative_to(root)}')
    return changed


def main(root: Path | None = None) -> int:
    """Sync workflow pins to the Dockerfile digest. Return 0 on success."""
    base = ROOT if root is None else root
    image = dockerfile_image(base)
    changed = sync_workflows(image, base)
    if changed == 0:
        print(f'workflow container pins already match {image}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
