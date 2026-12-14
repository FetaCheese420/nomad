#!/usr/bin/env python3
"""Load every ROS parameter YAML file and fail with a file, line, and reason."""

from __future__ import annotations

from pathlib import Path
import sys

import yaml


def main(argv: list[str]) -> int:
    """Return 0 when every path loads as a mapping."""
    failed = 0
    for raw in argv:
        path = Path(raw)
        try:
            data = yaml.safe_load(path.read_text(encoding='utf-8'))
        except yaml.YAMLError as exc:
            failed += 1
            mark = getattr(exc, 'problem_mark', None)
            line = (mark.line + 1) if mark is not None else 1
            reason = getattr(exc, 'problem', None) or str(exc).splitlines()[0]
            _report(path, line, reason)
            continue
        if not isinstance(data, dict):
            failed += 1
            _report(path, 1, f'expected a mapping, got {type(data).__name__}')
    return 1 if failed else 0


def _report(path: Path, line: int, reason: str) -> None:
    print(f'{path}:{line}: {reason}', file=sys.stderr)
    print(f'::error file={path},line={line},title=params::{reason}')


if __name__ == '__main__':
    roots = sys.argv[1:] or ['ros2_ws/src/nomad_bringup/config']
    paths: list[str] = []
    for root in roots:
        candidate = Path(root)
        if candidate.is_dir():
            paths.extend(str(path) for path in sorted(candidate.glob('*.yaml')))
        else:
            paths.append(str(candidate))
    if not paths:
        print('::error title=params::no parameter YAML files found', file=sys.stderr)
        sys.exit(1)
    sys.exit(main(paths))
