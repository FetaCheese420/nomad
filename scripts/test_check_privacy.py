"""Unit tests for scripts/check_privacy.py."""

from __future__ import annotations

import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_privacy  # noqa: E402


def _git(repo: Path, *args: str, env: dict[str, str] | None = None) -> str:
    proc = subprocess.run(
        ['git', '-C', str(repo), *args],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    return proc.stdout.strip()


def _commit(
    repo: Path,
    filename: str,
    content: str,
    *,
    author_name: str = 'FetaCheese420',
    author_email: str = 'FetaCheese420@users.noreply.github.com',
    committer_name: str | None = None,
    committer_email: str | None = None,
    message: str = 'test commit',
) -> str:
    (repo / filename).write_text(content, encoding='utf-8')
    _git(repo, 'add', filename)
    env = {
        'GIT_AUTHOR_NAME': author_name,
        'GIT_AUTHOR_EMAIL': author_email,
        'GIT_COMMITTER_NAME': committer_name or author_name,
        'GIT_COMMITTER_EMAIL': committer_email or author_email,
        'PATH': '/usr/bin:/bin',
    }
    _git(repo, 'commit', '-m', message, env=env)
    return _git(repo, 'rev-parse', 'HEAD')


def _run_main(argv: list[str]) -> tuple[int, str, str]:
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        rc = check_privacy.main(argv)
    return rc, stdout.getvalue(), stderr.getvalue()


class TrackedFileScanTests(unittest.TestCase):
    """Tests for tracked-file privacy scanning."""

    def test_allowed_emails_and_non_emails_pass(self) -> None:
        sample = '\n'.join(
            [
                'maintainer_email="FetaCheese420@users.noreply.github.com"',
                'coauthor="216075676+FetaCheese420@users.noreply.github.com"',
                'docs_example="alice@example.com" and "bob@example.org" and "ci@sub.example.net"',
                'ssh nomad@nomad.local',
                'FROM ros:lyrical@sha256:' + 'a' * 64,
                'uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1',
                'pwm@98000 and pkg@1.2.3',
            ]
        )
        self.assertEqual(check_privacy.scan_text('sample.md', sample), [])

    def test_personal_emails_are_rejected(self) -> None:
        bad_addresses = [
            'person' + '@' + 'gmail.com',
            'owner' + '@' + 'proton.me',
            'agent' + '@' + 'cursor.com',
            'spoof' + '@' + 'users.noreply.github.com.evil.com',
        ]
        for addr in bad_addresses:
            with self.subTest(addr=addr):
                findings = check_privacy.scan_text('doc.md', f'Contact: {addr}\n')
                self.assertEqual(len(findings), 1)
                self.assertEqual(findings[0].line, 1)
                self.assertIn('disallowed email', findings[0].reason)

    def test_private_key_headers_are_rejected(self) -> None:
        headers = [
            '-----' + 'BEGIN PRIVATE KEY-----',
            '-----' + 'BEGIN RSA PRIVATE KEY-----',
            '-----' + 'BEGIN OPENSSH PRIVATE KEY-----',
            '-----' + 'BEGIN ENCRYPTED PRIVATE KEY-----',
            '-----' + 'BEGIN PGP PRIVATE KEY BLOCK-----',
            'PuTTY-' + 'User-Key-File-3: ssh-ed25519',
        ]
        for header in headers:
            with self.subTest(header=header):
                findings = check_privacy.scan_text('key.txt', header + '\n')
                self.assertEqual(len(findings), 1)
                self.assertIn('private key header', findings[0].reason)

    def test_secret_tokens_are_rejected(self) -> None:
        tokens = [
            'gh' + 'p_' + 'A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8',
            'github_' + 'pat_' + '11ABCDEFG_0123456789abcdef',
            'AK' + 'IAIOSFODNN7EXAMPLE',
            'xox' + 'b-1234567890-1234567890-abcdef',
            'tskey-' + 'auth-k12345CNTRL-abcdef123456',
            'AI' + 'zaSyD-0123456789abcdefghijklmnopqrstu',
            'sk-' + 'proj-0123456789abcdefghijkl',
        ]
        for token in tokens:
            with self.subTest(token=token[:6]):
                findings = check_privacy.scan_text('cfg.env', f'VALUE={token}\n')
                self.assertEqual(len(findings), 1)
                self.assertIn('suspected secret token', findings[0].reason)

    def test_placeholder_passwords_are_allowed(self) -> None:
        yaml_text = '\n'.join(
            [
                '      access-points:',
                '        "SSID_A":',
                '          password: "SSID_A-passphrase"',
                '        "SSID_B":',
                '          password: "SSID_B-passphrase"',
                '          passphrase: "<password>"',
                '          secret: CHANGE_ME',
                '          api_key: "YOUR_API_KEY"',
                '          access_token: ${{ github.token }}',
                '          wifi_password: $WIFI_PASS',
                '          psk: ""',
                '          password: false',
            ]
        )
        self.assertEqual(check_privacy.scan_text('netplan.yaml', yaml_text), [])

    def test_real_passwords_and_psks_are_rejected(self) -> None:
        samples = [
            '          ' + 'password' + ': "SuperSecretWifi2026!"',
            '          ' + 'password' + ': "' + 'a' * 64 + '"',
            'p' + 'sk=' + 'b' * 64,
            'wifi_' + 'password=myhousepass',
            'api_' + 'key: real-production-key-998877',
        ]
        for line in samples:
            with self.subTest(line=line[:20]):
                findings = check_privacy.scan_text('netplan.yaml', line + '\n')
                self.assertEqual(len(findings), 1)
                self.assertIn('non-placeholder value', findings[0].reason)

    def test_binary_files_are_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _git(repo, 'init', '-b', 'main')
            (repo / 'asset.bin').write_bytes(
                b'\x00\x01' + ('person' + '@' + 'gmail.com').encode('utf-8')
            )
            _git(repo, 'add', 'asset.bin')
            self.assertEqual(check_privacy.scan_tracked_files(repo), [])

    def test_placeholder_lan_addresses_are_allowed(self) -> None:
        sample = '\n'.join(
            [
                'ssh nomad@<pi-ip>',
                'lease on 192.168.x.y',
                'docs use 192.168.1.x',
                'loopback 127.0.0.1',
                'ping 192.168.x.$_',
            ]
        )
        self.assertEqual(check_privacy.scan_text('doc.md', sample), [])

    def test_concrete_rfc1918_addresses_are_rejected(self) -> None:
        samples = [
            '192.168.' + '1.20',
            '10.' + '0.0.8',
            '172.' + '16.4.9',
            '172.' + '31.0.1',
        ]
        for address in samples:
            with self.subTest(address=address):
                findings = check_privacy.scan_text('hosts.txt', f'pi is at {address}\n')
                self.assertEqual(len(findings), 1)
                self.assertIn('RFC 1918', findings[0].reason)

    def test_placeholder_ssids_are_allowed(self) -> None:
        yaml_text = '\n'.join(
            [
                'network:',
                '  wifis:',
                '    wlan0:',
                '      access-points:',
                '        "SSID_A":',
                '          password: "SSID_A-passphrase"',
                '        "SSID_B":',
                '          password: "SSID_B-passphrase"',
                '        YOUR_SSID:',
                '          password: "<password>"',
                '        "<ssid>":',
                '          password: CHANGE_ME',
                'ssid="SSID_A"',
                "ssid='YOUR_SSID'",
            ]
        )
        self.assertEqual(check_privacy.scan_text('netplan.yaml', yaml_text), [])

    def test_concrete_ssids_are_rejected(self) -> None:
        concrete = 'Cafe' + 'Wifi'
        yaml_text = '\n'.join(
            [
                '      access-points:',
                f'        "{concrete}":',
                '          password: "<password>"',
            ]
        )
        findings = check_privacy.scan_text('netplan.yaml', yaml_text)
        self.assertTrue(any('SSID' in finding.reason for finding in findings))
        wpa = 'ssid="' + concrete + '"\n'
        findings = check_privacy.scan_text('wpa.conf', wpa)
        self.assertTrue(any('SSID' in finding.reason for finding in findings))

    def test_street_and_postal_patterns_are_rejected(self) -> None:
        street = '100 ' + 'Example ' + 'Street'
        findings = check_privacy.scan_text('site.md', f'Ship to {street}\n')
        self.assertTrue(any('street-address' in finding.reason for finding in findings))
        zip4 = '12345' + '-6789'
        findings = check_privacy.scan_text('site.md', f'postal {zip4}\n')
        self.assertTrue(any('postal-code' in finding.reason for finding in findings))
        findings = check_privacy.scan_text('cfg.yaml', 'postal_code: ' + '10115' + '\n')
        self.assertTrue(any('postal-code' in finding.reason for finding in findings))
        uk = 'SW1A' + ' 1AA'
        findings = check_privacy.scan_text('site.md', f'office {uk}\n')
        self.assertTrue(any('postal-code' in finding.reason for finding in findings))

    def test_placeholder_tailnet_and_cgnat_are_allowed(self) -> None:
        sample = '\n'.join(
            [
                'open http://<tailnet-host>:8787/',
                'peer at 100.64.x.y',
                'docs use <tailnet-host> as a name placeholder',
            ]
        )
        self.assertEqual(check_privacy.scan_text('doc.md', sample), [])

    def test_concrete_tailnet_and_cgnat_are_rejected(self) -> None:
        host = 'nomad.tail12345' + '.ts.net'
        findings = check_privacy.scan_text('doc.md', f'open http://{host}:8787/\n')
        self.assertTrue(any('tailnet hostname' in finding.reason for finding in findings))
        address = '100.' + '64.1.20'
        findings = check_privacy.scan_text('hosts.txt', f'pi is at {address}\n')
        self.assertTrue(any('CGNAT' in finding.reason for finding in findings))

    def test_street_regex_does_not_span_sentence_boundaries(self) -> None:
        self.assertEqual(
            check_privacy.scan_text('board.md', '6 V rail. Drive the motor from the buck.\n'),
            [],
        )
        self.assertEqual(
            check_privacy.scan_text('board.md', 'GPIO17 drive stays low until enable.\n'),
            [],
        )

    def test_placeholder_postal_assignment_is_allowed(self) -> None:
        self.assertEqual(
            check_privacy.scan_text('cfg.yaml', 'postal_code: CHANGE_ME\n'),
            [],
        )

    def test_scanner_and_tests_pass_self_scan(self) -> None:
        for script in ('check_privacy.py', 'test_check_privacy.py'):
            path = SCRIPTS_DIR / script
            text = path.read_text(encoding='utf-8')
            self.assertEqual(check_privacy.scan_text(f'scripts/{script}', text), [])


class CommitEmailTests(unittest.TestCase):
    """Tests for commit author/committer email validation and git range logic."""

    def test_allowed_and_disallowed_commit_emails(self) -> None:
        allowed = [
            'FetaCheese420@users.noreply.github.com',
            '216075676+FetaCheese420@users.noreply.github.com',
            '49699333+dependabot[bot]@users.noreply.github.com',
            'dependabot[bot]@users.noreply.github.com',
            '41898282+github-actions[bot]@users.noreply.github.com',
            'noreply@github.com',
        ]
        for email in allowed:
            with self.subTest(allowed=email):
                self.assertTrue(check_privacy.is_allowed_commit_email(email))

        disallowed = [
            '',
            'person' + '@' + 'gmail.com',
            'owner' + '@' + 'proton.me',
            'user@example.com',
            'agent' + '@' + 'cursor.com',
            'spoof' + '@' + 'users.noreply.github.com.evil.com',
        ]
        for email in disallowed:
            with self.subTest(disallowed=email):
                self.assertFalse(check_privacy.is_allowed_commit_email(email))

    def test_pr_range_ignores_historical_commits_and_catches_new_ones(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _git(repo, 'init', '-b', 'main')
            # Pre-existing historical commit with personal email on main.
            base = _commit(
                repo,
                'README.md',
                'initial\n',
                author_email='legacy' + '@' + 'proton.me',
                committer_email='noreply@github.com',
                message='historical main commit',
            )
            _git(repo, 'checkout', '-b', 'feature')
            good_pr_head = _commit(
                repo,
                'doc.md',
                'clean change\n',
                author_email='FetaCheese420@users.noreply.github.com',
                message='clean pr commit',
            )

            # PR check base..good_pr_head must pass even though base had a legacy email.
            rc, _, _ = _run_main(
                ['--repo-root', str(repo), '--base-sha', base, '--head-sha', good_pr_head]
            )
            self.assertEqual(rc, 0)

            # Adding a leaky commit on the PR branch must fail.
            bad_pr_head = _commit(
                repo,
                'doc2.md',
                'second change\n',
                author_email='leak' + '@' + 'gmail.com',
                message='leaky pr commit',
            )
            rc, _, stderr = _run_main(
                ['--repo-root', str(repo), '--base-sha', base, '--head-sha', bad_pr_head]
            )
            self.assertEqual(rc, 1)
            self.assertIn('author email must match', stderr)

    def test_commit_message_and_author_name_are_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _git(repo, 'init', '-b', 'main')
            base = _commit(repo, 'README.md', 'initial\n', message='base')
            leak_host = 'nomad.tail99999' + '.ts.net'
            head = _commit(
                repo,
                'doc.md',
                'clean file\n',
                author_name='Owner ' + leak_host,
                message='see ' + leak_host,
            )
            rc, _, stderr = _run_main(
                ['--repo-root', str(repo), '--base-sha', base, '--head-sha', head]
            )
            self.assertEqual(rc, 1)
            self.assertIn('tailnet hostname', stderr)

    def test_push_before_sha_handles_normal_zero_and_force_push(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _git(repo, 'init', '-b', 'main')
            legacy = _commit(
                repo,
                'a.txt',
                'legacy\n',
                author_email='legacy' + '@' + 'proton.me',
            )
            clean1 = _commit(
                repo,
                'b.txt',
                'clean1\n',
                author_email='216075676+FetaCheese420@users.noreply.github.com',
                committer_email='noreply@github.com',
            )

            # Normal push from legacy -> clean1 checks only clean1.
            rc, _, _ = _run_main(
                ['--repo-root', str(repo), '--before-sha', legacy, '--head-sha', clean1]
            )
            self.assertEqual(rc, 0)

            # Zero before-sha (new branch) falls back to checking HEAD only.
            rc, _, _ = _run_main(
                [
                    '--repo-root',
                    str(repo),
                    '--before-sha',
                    check_privacy.ZERO_SHA,
                    '--head-sha',
                    clean1,
                ]
            )
            self.assertEqual(rc, 0)

            # Non-existent before-sha (force-push) falls back to checking HEAD only.
            rc, _, _ = _run_main(
                [
                    '--repo-root',
                    str(repo),
                    '--before-sha',
                    'f' * 40,
                    '--head-sha',
                    clean1,
                ]
            )
            self.assertEqual(rc, 0)

    def test_missing_base_sha_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _git(repo, 'init', '-b', 'main')
            head = _commit(repo, 'a.txt', 'hello\n')
            rc, _, stderr = _run_main(
                ['--repo-root', str(repo), '--base-sha', '1' * 40, '--head-sha', head]
            )
            self.assertEqual(rc, 1)
            self.assertIn('fetch-depth: 0', stderr)


if __name__ == '__main__':
    unittest.main()
