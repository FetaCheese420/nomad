#!/usr/bin/env python3
"""Fail if the ROS image pin or the pip hash locks drift."""

from __future__ import annotations

import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
IMAGE_RE = re.compile(r'ros:lyrical@sha256:[0-9a-f]{64}')
FROM_RE = re.compile(r'^FROM\s+(\S+)\s*$', re.MULTILINE)
# ros, urdf, launch, and sil each pin the image.
MIN_WORKFLOW_PINS = 4


def fail(message: str) -> None:
    """Print one reason and remember that the check failed."""
    print(f'supply chain: {message}', file=sys.stderr)


def check_image() -> int:
    """Require one index digest, shared by the Dockerfile and ci.yml."""
    dockerfile = (ROOT / 'docker' / 'Dockerfile').read_text(encoding='utf-8')
    found = FROM_RE.findall(dockerfile)
    if len(found) != 1:
        fail(f'docker/Dockerfile must contain exactly one FROM, found {len(found)}')
        return 1
    image = found[0]
    if IMAGE_RE.fullmatch(image) is None:
        fail(f'docker/Dockerfile must be ros:lyrical@sha256:<64 hex chars>, found {image!r}')
        return 1
    workflow = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    pins = IMAGE_RE.findall(workflow)
    if len(pins) < MIN_WORKFLOW_PINS:
        fail(
            f'ci.yml has {len(pins)} ros:lyrical digest pins, '
            f'expected at least {MIN_WORKFLOW_PINS}'
        )
        return 1
    drifted = sorted({pin for pin in pins if pin != image})
    if drifted:
        fail(
            'ci.yml container pin does not match docker/Dockerfile. '
            f'Dependabot updates the Dockerfile. Set every container image to {image}. '
            f'Found {drifted}.'
        )
        return 1
    return 0


def check_lock(stem: str) -> int:
    """Require a hashed txt lock, an upper-bound .in, and a .lock symlink."""
    errors = 0
    lock = ROOT / f'{stem}.lock'
    compiled = ROOT / f'{stem}.txt'
    source = ROOT / f'{stem}.in'
    if not source.is_file() or '<' not in source.read_text(encoding='utf-8'):
        fail(f'{source.name} must keep an upper bound (<)')
        errors += 1
    if not compiled.is_file():
        fail(f'{compiled.name} is missing')
        return errors + 1
    text = compiled.read_text(encoding='utf-8')
    if '--hash=sha256:' not in text:
        fail(f'{compiled.name} has no sha256 hashes')
        errors += 1
    if f'{stem}.in' not in text:
        fail(f'{compiled.name} header must name {stem}.in')
        errors += 1
    if not lock.is_symlink() or os.readlink(lock) != compiled.name:
        fail(f'{lock.name} must be a symlink to {compiled.name}')
        errors += 1
    return errors


def main() -> int:
    """Return 0 when the image pin and both pip locks agree."""
    errors = check_image()
    errors += check_lock('requirements-docs')
    errors += check_lock('requirements-ci')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
