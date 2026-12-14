# Copyright 2026 FetaCheese420
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
# THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.

"""Run ament_pep257 on this package."""

import os
from pathlib import Path

import pytest


@pytest.mark.linter
@pytest.mark.pep257
def test_pep257():
    """Fail when ament_pep257 reports a docstring error."""
    pytest.importorskip('ament_pep257')
    from ament_pep257.main import main

    root = Path(__file__).resolve().parents[4]
    package = Path(__file__).resolve().parents[1]
    previous = Path.cwd()
    os.chdir(root)
    try:
        rc = main(argv=[str(package.relative_to(root))])
    finally:
        os.chdir(previous)
    assert rc == 0, 'Found docstring style errors / warnings'
