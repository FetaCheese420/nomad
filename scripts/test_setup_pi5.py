#!/usr/bin/env python3
"""Unit tests for read_os_prefix() in scripts/setup-pi5.sh."""

from __future__ import annotations

from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parent
SETUP_SCRIPT = SCRIPTS_DIR / 'setup-pi5.sh'

UBUNTU_2604_CONFIG = """\
[all]
os_prefix=current/

[tryboot]
os_prefix=new/

[all]
arm_64bit=1
"""


def _extract_read_os_prefix() -> str:
    lines = SETUP_SCRIPT.read_text(encoding='utf-8').splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if line.startswith('read_os_prefix()'))
    end = next(i for i in range(start + 1, len(lines)) if lines[i] in {'}\n', '}'})
    return ''.join(lines[start : end + 1])


def _read_os_prefix(config: Path) -> str:
    helper = _extract_read_os_prefix()
    proc = subprocess.run(
        ['bash', '-c', helper + '\nread_os_prefix "$1"\n', 'bash', str(config)],
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout


def _write_config(directory: Path, text: str) -> Path:
    path = directory / 'config.txt'
    path.write_text(text, encoding='utf-8')
    return path


class TestReadOsPrefix(unittest.TestCase):
    """Active Pi 5 sections win; [tryboot] and other filters are ignored."""

    def test_ubuntu_2604_all_and_tryboot_returns_current(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _write_config(Path(raw), UBUNTU_2604_CONFIG)
            self.assertEqual(_read_os_prefix(config), 'current/')

    def test_unset_os_prefix_returns_empty(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _write_config(
                Path(raw),
                '[all]\narm_64bit=1\n\n[tryboot]\narm_64bit=1\n',
            )
            self.assertEqual(_read_os_prefix(config), '')

    def test_pi5_override_returns_pi5_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _write_config(
                Path(raw),
                '[all]\nos_prefix=current/\n\n[pi5]\nos_prefix=pi5slot/\n',
            )
            self.assertEqual(_read_os_prefix(config), 'pi5slot/')

    def test_inline_comments_and_whitespace(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _write_config(
                Path(raw),
                '  [ ALL ]  # applies everywhere\n'
                '  os_prefix = current   # active slot\n'
                '\n'
                '[ TryBoot ]\n'
                'os_prefix=new/  # inactive until tryboot\n',
            )
            self.assertEqual(_read_os_prefix(config), 'current/')

    def test_prefix_before_any_section_is_active(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _write_config(Path(raw), 'os_prefix=/legacy\n[pi4]\nos_prefix=pi4/\n')
            self.assertEqual(_read_os_prefix(config), 'legacy/')

    def test_other_sections_are_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            config = _write_config(
                Path(raw),
                '[all]\nos_prefix=current/\n\n[pi4]\nos_prefix=pi4/\n\n[none]\nos_prefix=none/\n',
            )
            self.assertEqual(_read_os_prefix(config), 'current/')

    def test_missing_config_returns_empty(self) -> None:
        missing = Path('/no/such/nomad-config.txt')
        self.assertEqual(_read_os_prefix(missing), '')


if __name__ == '__main__':
    unittest.main()
