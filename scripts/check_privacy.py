#!/usr/bin/env python3
"""Enforce privacy hygiene on tracked files and new git commits.

Checks two gates:
1. Tracked-file scan: rejects personal email addresses (allowing only GitHub
   noreply addresses, RFC 2606 example domains, and ``nomad@nomad.local``),
   private key headers, common secret tokens, non-placeholder passwords or
   PSKs in YAML/netplan/config files, concrete RFC 1918 LAN addresses,
   Tailscale CGNAT addresses, concrete ``*.ts.net`` tailnet names,
   non-placeholder Wi-Fi SSIDs, and street-address or postal-code patterns.
2. Commit check: requires every checked commit's author and committer email
   to match a GitHub noreply or GitHub bot noreply address, and scans author
   names, committer names, and commit messages with the tracked-file rules.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess  # nosec B404
import sys

ZERO_SHA = '0' * 40

BINARY_EXTENSIONS = frozenset(
    {
        '.eot',
        '.fcstd',
        '.gif',
        '.glb',
        '.gltf',
        '.gz',
        '.ico',
        '.jpeg',
        '.jpg',
        '.mcap',
        '.pdf',
        '.png',
        '.pyc',
        '.step',
        '.stl',
        '.tar',
        '.ttf',
        '.webp',
        '.woff',
        '.woff2',
        '.zip',
    }
)

# Require an alphabetic TLD so version pins like pkg@1.2.3 do not match.
EMAIL_RE = re.compile(
    r'(?<![A-Za-z0-9._%+-])'
    r'([A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,63})'
    r'(?![A-Za-z0-9._%+-])'
)

ALLOWED_EXAMPLE_DOMAINS = frozenset({'example.com', 'example.org', 'example.net'})
ALLOWED_EXAMPLE_SUFFIXES = (
    '.example.com',
    '.example.org',
    '.example.net',
    '.example',
    '.invalid',
)
ALLOWED_TRACKED_EXACT_EMAILS = frozenset(
    {
        'nomad@nomad.local',
        'noreply@github.com',
    }
)

# Split sensitive literals across adjacent string parts so this scanner passes
# its own tracked-file scan without needing self-exclusions.
PRIVATE_KEY_RE = re.compile(r'-----' r'BEGIN\s+(?:[A-Z0-9-]+\s+)*PRIVATE KEY(?:\s+BLOCK)?-----')
PUTTY_KEY_RE = re.compile(r'PuTTY-' r'User-Key-File-[23]:')

TOKEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        'GitHub token',
        re.compile(r'(?<![A-Za-z0-9_])gh' r'[pousr]_[A-Za-z0-9]{36}(?![A-Za-z0-9_])'),
    ),
    (
        'GitHub fine-grained token',
        re.compile(r'(?<![A-Za-z0-9_])github_' r'pat_[A-Za-z0-9_]{22,}(?![A-Za-z0-9_])'),
    ),
    (
        'AWS access key ID',
        re.compile(r'(?<![A-Z0-9])AK' r'IA[0-9A-Z]{16}(?![A-Z0-9])'),
    ),
    (
        'Slack token',
        re.compile(r'(?<![A-Za-z0-9-])xox' r'[baprs]-[0-9A-Za-z-]{10,}(?![A-Za-z0-9-])'),
    ),
    (
        'Tailscale key',
        re.compile(r'(?<![A-Za-z0-9-])tskey-' r'(?:auth|api)-[A-Za-z0-9-]{10,}'),
    ),
    (
        'Google API key',
        re.compile(r'(?<![A-Za-z0-9_-])AI' r'za[0-9A-Za-z_-]{35}(?![A-Za-z0-9_-])'),
    ),
    (
        'API secret key',
        re.compile(r'(?<![A-Za-z0-9_-])sk-' r'(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{20,}'),
    ),
)

SECRET_ASSIGN_RE = re.compile(
    r'^\s*(?:-\s+)?["\']?'
    r'(?P<key>(?:wifi[_-]?|wpa[_-]?|client[_-]?|api[_-]?|access[_-]?|auth[_-]?|ssh[_-]?)?'
    r'(?:password|passphrase|passwd|psk|secret|api[_-]?key|access[_-]?token|auth[_-]?token))'
    r'["\']?\s*[:=]\s*(?P<val>.+?)\s*$',
    re.IGNORECASE,
)

QUOTED_DOUBLE_RE = re.compile(r'^"([^"]*)"(?:\s+#.*)?$')
QUOTED_SINGLE_RE = re.compile(r"^'([^']*)'(?:\s+#.*)?$")

PLACEHOLDER_EXACT = frozenset(
    {
        '',
        'true',
        'false',
        'yes',
        'no',
        'on',
        'off',
        'null',
        'none',
        '~',
        '|',
        '>',
        '|-',
        '>-',
        '{}',
        '[]',
        'password',
        'passphrase',
        'passwd',
        'psk',
        'secret',
        'token',
        'placeholder',
        'redacted',
        'dummy',
        'example',
        'fake',
        'todo',
        'tbd',
        'changeme',
        'change_me',
        'change-me',
        'replaceme',
        'replace_me',
        'replace-me',
    }
)

PLACEHOLDER_PREFIXES = (
    'your_',
    'your-',
    'change_me',
    'change-me',
    'replace_me',
    'replace-me',
    'placeholder',
    'example_',
    'example-',
    'dummy_',
    'dummy-',
    'fake_',
    'fake-',
)

PLACEHOLDER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r'^<[^<>]+>$'),
    re.compile(r'^\$\{\{[^}]+\}\}$'),
    re.compile(r'^\$\{[A-Za-z_][A-Za-z0-9_]*\}$'),
    re.compile(r'^\$[A-Za-z_][A-Za-z0-9_]*$'),
    re.compile(r'^\{\{[^}]+\}\}$'),
    re.compile(r'^SSID_[A-Za-z0-9]+[-_](?:passphrase|password|psk)$', re.IGNORECASE),
    re.compile(r'^[*xX.?-]{3,}$'),
)

ALLOWED_COMMIT_EMAIL_RE = re.compile(
    r'^(?:'
    r'[A-Za-z0-9._%+\-\[\]]+@users\.noreply\.github\.com'
    r'|noreply@github\.com'
    r'|(?:\d+\+)?[A-Za-z0-9\-]+\[bot\]@noreply\.github\.com'
    r')$',
    re.IGNORECASE,
)

# Concrete RFC 1918 addresses. Placeholders such as 192.168.x.y, 192.168.1.x,
# and <pi-ip> do not match because they are not dotted decimal quads.
RFC1918_RE = re.compile(
    r'(?<![\d.])(?:'
    r'192\.168\.\d{1,3}\.\d{1,3}'
    r'|10\.\d{1,3}\.\d{1,3}\.\d{1,3}'
    r'|172\.(?:1[6-9]|2[0-9]|3[0-1])\.\d{1,3}\.\d{1,3}'
    r')(?![\d.])'
)

# Tailscale CGNAT (RFC 6598). Placeholders such as 100.64.x.y do not match.
CGNAT_RE = re.compile(
    r'(?<![\d.])100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}(?![\d.])'
)

# Concrete MagicDNS names. Placeholders such as <tailnet-host>.ts.net are allowed.
TAILNET_RE = re.compile(
    r'(?<![A-Za-z0-9.-])'
    r'(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+ts\.net'
    r'(?![A-Za-z0-9.-])',
    re.IGNORECASE,
)
TAILNET_PLACEHOLDER_RE = re.compile(r'^<[^<>]+>\.ts\.net$', re.IGNORECASE)

STREET_ADDRESS_RE = re.compile(
    r'(?<![A-Za-z\d.])\d{1,5}\s+(?:[A-Za-z][A-Za-z0-9\'-]*\s+){1,4}'
    r'(?:Street|St\.?|Avenue|Ave\.?|Road|Rd\.?|Boulevard|Blvd\.?|'
    r'Lane|Ln\.?|Drive|Dr\.?|Court|Ct\.?|Way|Place|Pl\.?|'
    r'Strasse|Straße|Platz|Gasse|Weg)\b',
    re.IGNORECASE,
)

POSTAL_ASSIGN_RE = re.compile(
    r'^\s*(?:-\s+)?["\']?'
    r'(?:zip(?:[_-]?code)?|postal[_-]?code|postcode|post[_-]?code|plz)'
    r'["\']?\s*[:=]\s*(?P<val>.+?)\s*$',
    re.IGNORECASE,
)
US_ZIP4_RE = re.compile(r'\b\d{5}-\d{4}\b')
UK_POSTCODE_RE = re.compile(r'\b[A-Z]{1,2}\d[A-Z\d]?\s+\d[A-Z]{2}\b')

# wpa_supplicant writes the network name with no spaces around the equals sign.
# Requiring that keeps Python assignments from matching.
WPA_SSID_RE = re.compile(
    r"""(?:^|[\s;])ssid=(?:"([^"]+)"|'([^']+)'|([^\s#;]+))""",
    re.IGNORECASE,
)
ACCESS_POINTS_RE = re.compile(r'^(\s*)access-points:\s*(?:#.*)?$')
NETPLAN_KEY_RE = re.compile(r'^(\s*)(?:"([^"]+)"|\'([^\']+)\'|([^:#\s][^:]*?))\s*:\s*(?:#.*)?$')

ALLOWED_SSID_EXACT = frozenset(
    {
        'SSID_A',
        'SSID_B',
        'YOUR_SSID',
        '<ssid>',
        '<SSID>',
    }
)
ALLOWED_SSID_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r'^SSID_[A-Za-z0-9]+$'),
    re.compile(r'^YOUR_SSID$', re.IGNORECASE),
    re.compile(r'^<[^<>]+>$'),
    re.compile(r'^\$\{?[A-Za-z_][A-Za-z0-9_]*\}?$'),
)


@dataclass(frozen=True)
class FileFinding:
    """One privacy violation found in a tracked file."""

    path: str
    line: int
    reason: str


@dataclass(frozen=True)
class CommitFinding:
    """One disallowed email found in git commit metadata."""

    sha: str
    field: str
    reason: str


def is_allowed_tracked_email(address: str) -> bool:
    """Return True when an email-like token in a tracked file is permitted."""
    lowered = address.lower()
    if lowered in ALLOWED_TRACKED_EXACT_EMAILS:
        return True
    _, domain = lowered.rsplit('@', 1)
    if domain == 'users.noreply.github.com':
        return True
    if domain in ALLOWED_EXAMPLE_DOMAINS:
        return True
    return domain.endswith(ALLOWED_EXAMPLE_SUFFIXES)


def is_allowed_commit_email(email: str) -> bool:
    """Return True when a commit author/committer email is a GitHub noreply address."""
    return ALLOWED_COMMIT_EMAIL_RE.fullmatch(email.strip()) is not None


def _extract_assigned_value(raw_val: str) -> str:
    """Strip quotes and trailing inline comments from a YAML/INI/env value."""
    stripped = raw_val.strip()
    double_match = QUOTED_DOUBLE_RE.fullmatch(stripped)
    if double_match is not None:
        return double_match.group(1).strip()
    single_match = QUOTED_SINGLE_RE.fullmatch(stripped)
    if single_match is not None:
        return single_match.group(1).strip()
    unquoted = re.sub(r'\s+#.*$', '', stripped).strip()
    return unquoted


def is_placeholder_secret(raw_val: str) -> bool:
    """Return True when a password/secret assignment uses an obvious placeholder."""
    val = _extract_assigned_value(raw_val)
    lowered = val.lower()
    if lowered in PLACEHOLDER_EXACT:
        return True
    if any(lowered.startswith(prefix) for prefix in PLACEHOLDER_PREFIXES):
        return True
    return any(pattern.fullmatch(val) is not None for pattern in PLACEHOLDER_PATTERNS)


def _ipv4_octets_ok(address: str) -> bool:
    parts = address.split('.')
    if len(parts) != 4:
        return False
    try:
        return all(0 <= int(part) <= 255 for part in parts)
    except ValueError:
        return False


def is_allowed_ssid(value: str) -> bool:
    """Return True when a Wi-Fi SSID is an obvious documentation placeholder."""
    stripped = value.strip().strip('"').strip("'")
    if stripped in ALLOWED_SSID_EXACT:
        return True
    return any(pattern.fullmatch(stripped) is not None for pattern in ALLOWED_SSID_PATTERNS)


def _scan_ssids(rel_path: str, text: str) -> list[FileFinding]:
    """Flag concrete SSIDs in netplan access-points blocks and wpa_supplicant lines."""
    findings: list[FileFinding] = []
    access_indent: int | None = None
    ssid_indent: int | None = None
    for line_no, line in enumerate(text.splitlines(), start=1):
        wpa_match = WPA_SSID_RE.search(line)
        if wpa_match is not None:
            ssid = next(group for group in wpa_match.groups() if group is not None)
            if not is_allowed_ssid(ssid):
                findings.append(
                    FileFinding(
                        path=rel_path,
                        line=line_no,
                        reason=(
                            'concrete Wi-Fi SSID '
                            '(use a placeholder such as SSID_A, YOUR_SSID, or <ssid>)'
                        ),
                    )
                )

        header = ACCESS_POINTS_RE.match(line)
        if header is not None:
            access_indent = len(header.group(1))
            ssid_indent = None
            continue
        if access_indent is None:
            continue
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        indent = len(line) - len(line.lstrip(' '))
        if indent <= access_indent:
            access_indent = None
            ssid_indent = None
            header = ACCESS_POINTS_RE.match(line)
            if header is not None:
                access_indent = len(header.group(1))
            continue
        key_match = NETPLAN_KEY_RE.match(line)
        if key_match is None:
            continue
        if ssid_indent is None:
            ssid_indent = indent
        if indent != ssid_indent:
            continue
        ssid = next(group for group in key_match.groups()[1:] if group is not None).strip()
        if not is_allowed_ssid(ssid):
            findings.append(
                FileFinding(
                    path=rel_path,
                    line=line_no,
                    reason=(
                        'concrete Wi-Fi SSID '
                        '(use a placeholder such as SSID_A, YOUR_SSID, or <ssid>)'
                    ),
                )
            )
    return findings


def scan_text(rel_path: str, text: str) -> list[FileFinding]:
    """Scan decoded file text and return all privacy findings."""
    findings: list[FileFinding] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for match in EMAIL_RE.finditer(line):
            address = match.group(1)
            if not is_allowed_tracked_email(address):
                findings.append(
                    FileFinding(
                        path=rel_path,
                        line=line_no,
                        reason=(
                            'disallowed email address '
                            '(use @users.noreply.github.com or @example.com/.org)'
                        ),
                    )
                )

        if PRIVATE_KEY_RE.search(line) or PUTTY_KEY_RE.search(line):
            findings.append(
                FileFinding(
                    path=rel_path,
                    line=line_no,
                    reason='private key header found in tracked file',
                )
            )

        for label, pattern in TOKEN_PATTERNS:
            if pattern.search(line):
                findings.append(
                    FileFinding(
                        path=rel_path,
                        line=line_no,
                        reason=f'suspected secret token ({label})',
                    )
                )

        assign_match = SECRET_ASSIGN_RE.match(line)
        if assign_match is not None:
            key = assign_match.group('key')
            raw_val = assign_match.group('val')
            if not is_placeholder_secret(raw_val):
                findings.append(
                    FileFinding(
                        path=rel_path,
                        line=line_no,
                        reason=(
                            f"non-placeholder value for '{key}' "
                            '(use an obvious placeholder such as <password> or CHANGE_ME)'
                        ),
                    )
                )

        for match in RFC1918_RE.finditer(line):
            address = match.group(0)
            if _ipv4_octets_ok(address):
                findings.append(
                    FileFinding(
                        path=rel_path,
                        line=line_no,
                        reason=(
                            'concrete RFC 1918 LAN address '
                            '(use a placeholder such as 192.168.x.y or <pi-ip>)'
                        ),
                    )
                )

        for match in CGNAT_RE.finditer(line):
            address = match.group(0)
            if _ipv4_octets_ok(address):
                findings.append(
                    FileFinding(
                        path=rel_path,
                        line=line_no,
                        reason=(
                            'concrete Tailscale CGNAT address '
                            '(use a placeholder such as 100.64.x.y or <tailnet-ip>)'
                        ),
                    )
                )

        for match in TAILNET_RE.finditer(line):
            host = match.group(0)
            if TAILNET_PLACEHOLDER_RE.fullmatch(host) is None:
                findings.append(
                    FileFinding(
                        path=rel_path,
                        line=line_no,
                        reason=(
                            'concrete tailnet hostname (use a placeholder such as <tailnet-host>)'
                        ),
                    )
                )

        if STREET_ADDRESS_RE.search(line):
            findings.append(
                FileFinding(
                    path=rel_path,
                    line=line_no,
                    reason='street-address pattern found in tracked file',
                )
            )

        postal_match = POSTAL_ASSIGN_RE.match(line)
        if postal_match is not None and not is_placeholder_secret(postal_match.group('val')):
            findings.append(
                FileFinding(
                    path=rel_path,
                    line=line_no,
                    reason='concrete postal-code assignment found in tracked file',
                )
            )
        elif US_ZIP4_RE.search(line) or UK_POSTCODE_RE.search(line):
            findings.append(
                FileFinding(
                    path=rel_path,
                    line=line_no,
                    reason='postal-code pattern found in tracked file',
                )
            )

    findings.extend(_scan_ssids(rel_path, text))
    return findings


def _run_git(repo_root: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(  # nosec B603 B607
        ['git', '-C', str(repo_root), *args],
        capture_output=True,
        check=False,
    )


def _git_commit_exists(repo_root: Path, ref: str) -> bool:
    if not ref or ref == ZERO_SHA:
        return False
    proc = _run_git(repo_root, 'cat-file', '-e', f'{ref}^{{commit}}')
    return proc.returncode == 0


def _git_is_ancestor(repo_root: Path, ancestor: str, descendant: str) -> bool:
    proc = _run_git(repo_root, 'merge-base', '--is-ancestor', ancestor, descendant)
    return proc.returncode == 0


def scan_tracked_files(repo_root: Path) -> list[FileFinding]:
    """Scan all tracked non-binary files in the repository."""
    proc = _run_git(repo_root, 'ls-files', '-z')
    if proc.returncode != 0:
        err = proc.stderr.decode('utf-8', errors='replace').strip()
        raise RuntimeError(f'git ls-files failed: {err}')

    findings: list[FileFinding] = []
    entries = [
        item.decode('utf-8', errors='surrogateescape') for item in proc.stdout.split(b'\x00')
    ]
    for rel_path in entries:
        if not rel_path or rel_path.startswith('.git/'):
            continue
        full_path = repo_root / rel_path
        if full_path.is_symlink() or not full_path.is_file():
            continue
        if full_path.suffix.lower() in BINARY_EXTENSIONS:
            continue
        raw = full_path.read_bytes()
        if b'\x00' in raw:
            continue
        try:
            text = raw.decode('utf-8')
        except UnicodeDecodeError:
            continue
        findings.extend(scan_text(rel_path, text))
    return findings


def resolve_commit_revisions(
    repo_root: Path,
    *,
    base_sha: str | None = None,
    before_sha: str | None = None,
    head_sha: str | None = None,
    commit_range: str | None = None,
) -> list[str]:
    """Return the list of commit SHAs to validate for author/committer emails."""
    if commit_range:
        rev_args = ['rev-list', commit_range]
    elif base_sha is not None:
        head = head_sha or 'HEAD'
        if not _git_commit_exists(repo_root, base_sha):
            raise RuntimeError(
                f'base commit {base_sha!r} not found in local git history '
                '(ensure actions/checkout uses fetch-depth: 0)'
            )
        if not _git_commit_exists(repo_root, head):
            raise RuntimeError(f'head commit {head!r} not found in local git history')
        rev_args = ['rev-list', f'{base_sha}..{head}']
    elif before_sha is not None:
        head = head_sha or 'HEAD'
        if not _git_commit_exists(repo_root, head):
            raise RuntimeError(f'head commit {head!r} not found in local git history')
        head_resolved = _run_git(repo_root, 'rev-parse', head).stdout.decode().strip()
        if (
            before_sha in (ZERO_SHA, head_resolved)
            or not _git_commit_exists(repo_root, before_sha)
            or not _git_is_ancestor(repo_root, before_sha, head)
        ):
            rev_args = ['rev-list', '-n', '1', head]
        else:
            rev_args = ['rev-list', f'{before_sha}..{head}']
    elif head_sha is not None:
        if not _git_commit_exists(repo_root, head_sha):
            raise RuntimeError(f'head commit {head_sha!r} not found in local git history')
        rev_args = ['rev-list', '-n', '1', head_sha]
    else:
        if not _git_commit_exists(repo_root, 'HEAD'):
            return []
        origin_main = _run_git(repo_root, 'rev-parse', '--verify', '--quiet', 'origin/main')
        head_proc = _run_git(repo_root, 'rev-parse', 'HEAD')
        origin_sha = origin_main.stdout.decode().strip() if origin_main.returncode == 0 else ''
        current_sha = head_proc.stdout.decode().strip()
        if (
            origin_sha
            and origin_sha != current_sha
            and _git_is_ancestor(repo_root, origin_sha, current_sha)
        ):
            rev_args = ['rev-list', f'{origin_sha}..{current_sha}']
        else:
            rev_args = ['rev-list', '-n', '1', 'HEAD']

    proc = _run_git(repo_root, *rev_args)
    if proc.returncode != 0:
        err = proc.stderr.decode('utf-8', errors='replace').strip()
        raise RuntimeError(f'git {" ".join(rev_args)} failed: {err}')
    return [line for line in proc.stdout.decode('utf-8').splitlines() if line]


def check_commit_emails(repo_root: Path, shas: list[str]) -> list[CommitFinding]:
    """Validate author and committer emails for every commit SHA in ``shas``."""
    if not shas:
        return []
    proc = subprocess.run(  # nosec B603 B607
        [
            'git',
            '-C',
            str(repo_root),
            'log',
            '--no-walk=unsorted',
            '--stdin',
            '--format=%H%x00%ae%x00%ce%x00%an%x00%cn%x00%B%x1e',
        ],
        input=('\n'.join(shas) + '\n').encode('utf-8'),
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode('utf-8', errors='replace').strip()
        raise RuntimeError(f'git log failed: {err}')

    findings: list[CommitFinding] = []
    raw_records = proc.stdout.decode('utf-8', errors='replace').split('\x1e')
    for record in raw_records:
        cleaned = record.strip()
        if not cleaned:
            continue
        parts = cleaned.split('\x00')
        if len(parts) != 6:
            raise RuntimeError(f'unexpected git log record format: {cleaned!r}')
        sha, author_email, committer_email, author_name, committer_name, message = parts
        if not is_allowed_commit_email(author_email):
            findings.append(
                CommitFinding(
                    sha=sha,
                    field='author',
                    reason=(
                        'author email must match *@users.noreply.github.com '
                        'or a GitHub noreply bot address'
                    ),
                )
            )
        if not is_allowed_commit_email(committer_email):
            findings.append(
                CommitFinding(
                    sha=sha,
                    field='committer',
                    reason=(
                        'committer email must match *@users.noreply.github.com '
                        'or a GitHub noreply bot address'
                    ),
                )
            )
        for field, text in (
            ('author-name', author_name),
            ('committer-name', committer_name),
            ('message', message),
        ):
            for file_finding in scan_text(f'commit:{sha[:12]}:{field}', text):
                findings.append(
                    CommitFinding(
                        sha=sha,
                        field=field,
                        reason=file_finding.reason,
                    )
                )
    return findings


def _report_file_finding(finding: FileFinding) -> None:
    print(f'{finding.path}:{finding.line}: {finding.reason}', file=sys.stderr)
    print(f'::error file={finding.path},line={finding.line},title=privacy::{finding.reason}')


def _report_commit_finding(finding: CommitFinding) -> None:
    short_sha = finding.sha[:12]
    msg = f'commit {short_sha}: {finding.reason}'
    print(msg, file=sys.stderr)
    print(f'::error title=privacy::{msg}')


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description='Check tracked files and git commits for privacy leaks.'
    )
    parser.add_argument(
        '--repo-root',
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help='Repository root directory (defaults to the repo containing this script).',
    )
    parser.add_argument('--base-sha', help='PR base SHA (checks base..head).')
    parser.add_argument(
        '--before-sha',
        help='Push before SHA (checks before..head, or HEAD on single/force push).',
    )
    parser.add_argument('--head-sha', help='Head commit SHA (defaults to HEAD).')
    parser.add_argument('--commit-range', help='Explicit git rev-list range to check.')
    parser.add_argument(
        '--skip-files',
        action='store_true',
        help='Skip the tracked-file scan.',
    )
    parser.add_argument(
        '--skip-commits',
        action='store_true',
        help='Skip the commit-email check.',
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run privacy checks and return 0 on success, 1 on any violation or error."""
    args = _build_parser().parse_args(argv)
    if args.base_sha and args.before_sha:
        print('privacy: --base-sha and --before-sha are mutually exclusive', file=sys.stderr)
        return 2
    if args.commit_range and (args.base_sha or args.before_sha):
        print(
            'privacy: --commit-range cannot be combined with --base-sha or --before-sha',
            file=sys.stderr,
        )
        return 2

    repo_root = args.repo_root.resolve()
    file_findings: list[FileFinding] = []
    commit_findings: list[CommitFinding] = []

    try:
        if not args.skip_files:
            file_findings = scan_tracked_files(repo_root)
        if not args.skip_commits:
            shas = resolve_commit_revisions(
                repo_root,
                base_sha=args.base_sha,
                before_sha=args.before_sha,
                head_sha=args.head_sha,
                commit_range=args.commit_range,
            )
            commit_findings = check_commit_emails(repo_root, shas)
    except RuntimeError as exc:
        print(f'privacy: {exc}', file=sys.stderr)
        print(f'::error title=privacy::{exc}')
        return 1

    for file_finding in file_findings:
        _report_file_finding(file_finding)
    for commit_finding in commit_findings:
        _report_commit_finding(commit_finding)

    if file_findings or commit_findings:
        return 1

    checked_commits = 0 if args.skip_commits else len(shas)
    print(f'privacy: passed tracked-file scan and {checked_commits} commit(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
