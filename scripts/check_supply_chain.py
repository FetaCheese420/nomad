#!/usr/bin/env python3
"""Fail if image pins, pip hash locks, Action SHAs, or actionlint drift."""

from __future__ import annotations

import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
IMAGE_RE = re.compile(r'ros:lyrical@sha256:[0-9a-f]{64}')
# Official KiCad 10 CLI image. Tag and multi-arch index digest.
KICAD_IMAGE = (
    'kicad/kicad:10.0.9@sha256:a76312572fee46b01e877c387935de542c5715d5c538ae7a6b3557663e92cc10'
)
FROM_RE = re.compile(r'^FROM\s+(\S+)\s*$', re.MULTILINE)
USES_RE = re.compile(r'^\s*-?\s*uses:\s*(\S+)', re.MULTILINE)
SHA_PIN_RE = re.compile(r'^[^@\s]+@[0-9a-f]{40}$')
# ros, urdf, launch, and sil each pin the image.
MIN_WORKFLOW_PINS = 4
ACTIONLINT_VERSION = '1.7.7'
ACTIONLINT_SHA256 = {
    'linux_amd64': '023070a287cd8cccd71515fedc843f1985bf96c436b7effaecce67290e7e0757',
    'linux_arm64': '401942f9c24ed71e4fe71b76c7d638f66d8633575c4016efd2977ce7c28317d0',
}


def fail(message: str) -> None:
    """Print one reason and remember that the check failed."""
    print(f'supply chain: {message}', file=sys.stderr)


def check_image(root: Path = ROOT) -> int:
    """Require one index digest, shared by the Dockerfile and ci.yml."""
    dockerfile = (root / 'docker' / 'Dockerfile').read_text(encoding='utf-8')
    found = FROM_RE.findall(dockerfile)
    if len(found) != 1:
        fail(f'docker/Dockerfile must contain exactly one FROM, found {len(found)}')
        return 1
    image = found[0]
    if IMAGE_RE.fullmatch(image) is None:
        fail(f'docker/Dockerfile must be ros:lyrical@sha256:<64 hex chars>, found {image!r}')
        return 1
    workflow = (root / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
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
            'Dependabot updates the Dockerfile. Run '
            '`python3 scripts/sync_ros_image_pin.py` and commit the workflow. '
            f'Set every container image to {image}. Found {drifted}.'
        )
        return 1
    return 0


def check_kicad_image(root: Path = ROOT) -> int:
    """Require the KiCad CI image to be pinned by tag and index digest."""
    workflow = (root / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    if KICAD_IMAGE not in workflow:
        fail(f'ci.yml must pin the KiCad image as {KICAD_IMAGE}')
        return 1
    refs = re.findall(r'kicad/kicad:\S+', workflow)
    bad = [ref.strip('\'"') for ref in refs if ref.strip('\'"') != KICAD_IMAGE]
    if bad:
        fail(f'ci.yml has an unpinned KiCad image: {bad}')
        return 1
    return 0


def check_lock(stem: str, root: Path = ROOT) -> int:
    """Require a hashed txt lock, an upper-bound .in, and a .lock symlink."""
    errors = 0
    lock = root / f'{stem}.lock'
    compiled = root / f'{stem}.txt'
    source = root / f'{stem}.in'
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


PRECOMMIT_REV_RE = re.compile(r'^\s*rev:\s*(\S+)', re.MULTILINE)
PRECOMMIT_SHA_RE = re.compile(r'^[0-9a-f]{40}$')


def check_precommit_pins(root: Path = ROOT) -> int:
    """Require remote pre-commit hooks to be pinned by commit SHA."""
    path = root / '.pre-commit-config.yaml'
    if not path.is_file():
        fail('.pre-commit-config.yaml is missing')
        return 1
    errors = 0
    for rev in PRECOMMIT_REV_RE.findall(path.read_text(encoding='utf-8')):
        token = rev.split('#', 1)[0].strip().strip('\'"')
        if PRECOMMIT_SHA_RE.fullmatch(token) is None:
            fail(f'.pre-commit-config.yaml rev is not a 40-char commit SHA: {token}')
            errors += 1
    return errors


def check_action_pins(root: Path = ROOT) -> int:
    """Require every third-party GitHub Action to be pinned by commit SHA."""
    errors = 0
    workflows = sorted((root / '.github' / 'workflows').glob('*.yml'))
    workflows.extend(sorted((root / '.github' / 'workflows').glob('*.yaml')))
    if not workflows:
        fail('no workflow files found under .github/workflows')
        return 1
    for path in workflows:
        text = path.read_text(encoding='utf-8')
        for uses in USES_RE.findall(text):
            action = uses.split('#', 1)[0].strip().strip('\'"')
            if action.startswith('./'):
                continue
            if SHA_PIN_RE.fullmatch(action) is None:
                fail(f'{path.relative_to(root)} action is not SHA-pinned: {action}')
                errors += 1
    return errors


def check_actionlint_download(root: Path = ROOT) -> int:
    """Require a versioned actionlint download verified by SHA-256."""
    workflow = (root / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    errors = 0
    if f'version={ACTIONLINT_VERSION}' not in workflow and (
        f'version: {ACTIONLINT_VERSION}' not in workflow
    ):
        fail(f'ci.yml must pin actionlint {ACTIONLINT_VERSION}')
        errors += 1
    expected = ACTIONLINT_SHA256['linux_amd64']
    if expected not in workflow:
        fail(f'ci.yml must verify actionlint linux_amd64 sha256 {expected}')
        errors += 1
    if 'sha256sum -c' not in workflow and 'sha256sum --check' not in workflow:
        fail('ci.yml must checksum-verify the actionlint download with sha256sum')
        errors += 1
    if re.search(r'curl[^\n]*actionlint[^\n]*\|\s*(tar|bash|sh)', workflow):
        fail('ci.yml must not pipe an unverified actionlint download into a shell')
        errors += 1
    return errors


def check_discovery_env(root: Path = ROOT) -> int:
    """Reject the deprecated ROS_LOCALHOST_ONLY discovery switch."""
    errors = 0
    skip = {
        root / 'scripts' / 'check_supply_chain.py',
        root / 'scripts' / 'test_check_supply_chain.py',
    }
    paths = [root / '.github' / 'workflows' / 'ci.yml']
    paths.extend(sorted((root / 'scripts').glob('*')))
    paths.extend(sorted((root / 'docs').rglob('*.md')))
    for path in paths:
        if not path.is_file() or path in skip:
            continue
        text = path.read_text(encoding='utf-8')
        if 'ROS_LOCALHOST_ONLY' in text:
            fail(f'{path.relative_to(root)} still sets deprecated ROS_LOCALHOST_ONLY')
            errors += 1
    workflow = (root / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    if 'ROS_AUTOMATIC_DISCOVERY_RANGE' not in workflow:
        fail('ci.yml must set ROS_AUTOMATIC_DISCOVERY_RANGE for ROS jobs')
        errors += 1
    elif 'LOCALHOST' not in workflow:
        fail('ci.yml ROS_AUTOMATIC_DISCOVERY_RANGE must be LOCALHOST')
        errors += 1
    return errors


def main(root: Path | None = None) -> int:
    """Return 0 when image pins, locks, Action SHAs, and actionlint agree."""
    base = ROOT if root is None else root
    errors = check_image(base)
    errors += check_kicad_image(base)
    errors += check_lock('requirements-docs', base)
    errors += check_lock('requirements-ci', base)
    errors += check_action_pins(base)
    errors += check_precommit_pins(base)
    errors += check_actionlint_download(base)
    errors += check_discovery_env(base)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
