#!/usr/bin/env python3
"""Fail if files tracked by git contain private data, before they are committed.

Generic checks (published): MAC addresses other than known placeholders, RFC 1918
IPv4 addresses, IPv6 addresses, UUIDs in logs/notes, and root=UUID= arguments.
Personal patterns (home network and device names) are read from the untracked file
.privacy-local (one Python regex per line, '#' comments), so they are never published.
Source code (.c/.h/.patch/.diff) is exempt from the address checks.

    python3 tools/check-privacy.py            # check tracked + staged files
    python3 tools/check-privacy.py FILE...    # check specific files
"""
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ('.c', '.h', '.patch', '.diff')
NOTES = ('.log', '.txt', '.md', '.sh')
ALLOWED_MACS = {'00:90:4c:0d:f4:3e', '00:00:00:00:00:00', 'ff:ff:ff:ff:ff:ff'}
MAC = re.compile(r'\b(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\b')
IPV4 = re.compile(r'\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b')
IPV6 = re.compile(r'\b(?:fe80|2[0-9a-f]{3}):(?:[0-9a-f]{0,4}:){2,7}[0-9a-f]{1,4}\b', re.I)
UUID = re.compile(r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b', re.I)
ROOT_UUID = re.compile(r'root=UUID=[0-9a-f-]{8,}', re.I)


def local_patterns(root=ROOT):
    path = root / '.privacy-local'
    if not path.exists():
        return []
    return [re.compile(line.strip()) for line in path.read_text().splitlines()
            if line.strip() and not line.lstrip().startswith('#')]


def findings(name, text, personal=()):
    out = []
    if not name.endswith(SOURCE):
        out += [('MAC', m.group(0)) for m in MAC.finditer(text) if m.group(0).lower() not in ALLOWED_MACS]
        out += [('IPv4', m.group(0)) for m in IPV4.finditer(text)]
        out += [('IPv6', m.group(0)) for m in IPV6.finditer(text)]
        out += [('root UUID', m.group(0)) for m in ROOT_UUID.finditer(text)]
        if name.endswith(NOTES):
            out += [('UUID', m.group(0)) for m in UUID.finditer(text)]
    for rx in personal:
        out += [('personal', m.group(0)) for m in rx.finditer(text)]
    return out


def tracked_files(root=ROOT):
    names = subprocess.run(['git', 'ls-files', '--cached'], cwd=root, capture_output=True,
                           text=True, check=True).stdout.splitlines()
    return [n for n in names if (root / n).is_file()]


def main(argv):
    personal = local_patterns()
    names = argv or tracked_files()
    bad = 0
    for name in names:
        try:
            text = (ROOT / name).read_text(encoding='utf-8')
        except (UnicodeDecodeError, OSError):
            continue                      # binary or unreadable: not checked
        for kind, value in findings(name, text, personal):
            print(f'{name}: {kind}: {value}')
            bad += 1
    if bad:
        print(f'{bad} privacy finding(s); fix or replace them before committing.', file=sys.stderr)
        return 1
    print(f'privacy check: {len(names)} files clean'
          + ('' if personal else ' (no .privacy-local personal patterns on this machine)'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
