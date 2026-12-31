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

"""Frontend hardening: no token query, no HTML injection sinks, no inline script."""

from __future__ import annotations

from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / 'web'
SINKS = ('innerHTML', 'outerHTML', 'insertAdjacentHTML', 'document.write', 'eval(')


def test_index_has_no_inline_script_or_token_query() -> None:
    html = (WEB / 'index.html').read_text(encoding='utf-8')
    assert '<script type="module" src="/app.js">' in html
    assert 'token=' not in html
    assert '?token' not in html
    scripts = [line for line in html.splitlines() if '<script' in line]
    assert scripts == ['    <script type="module" src="/app.js"></script>']


def test_frontend_renders_untrusted_strings_without_html_sinks() -> None:
    for path in WEB.glob('*.js'):
        text = path.read_text(encoding='utf-8')
        for sink in SINKS:
            assert sink not in text, f'{path.name} uses {sink}'
        assert 'sessionStorage' not in text
        assert '?token=' not in text
        assert 'wsUrl(token)' not in text
    app = (WEB / 'app.js').read_text(encoding='utf-8')
    assert 'role === "driver" && !estopLatched' in app
    assert 'clearCredential()' in app
    assert 'if (!opened)' in app
    protocol = (WEB / 'protocol.js').read_text(encoding='utf-8')
    assert 'version !== 1' in protocol
    lidar = (WEB / 'lidar.js').read_text(encoding='utf-8')
    assert 'closestObstacle(scan, laserYaw)' in lidar
    assert 'Number.isFinite(angle)' in lidar
    teleop = (WEB / 'teleop.js').read_text(encoding='utf-8')
    assert 'HOLD_SEND_MS = 50' in teleop
    assert 'scheduleHold(cmd)' in teleop
    assert 'send({ type: "heartbeat" })' not in app
