#!/usr/bin/env python3
"""The privacy checker detects private data, and the tracked tree is clean."""
import importlib.machinery
import importlib.util
from pathlib import Path
import re
import shutil
import unittest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader('check_privacy', str(ROOT / 'tools/check-privacy.py'))
spec = importlib.util.spec_from_loader('check_privacy', loader)
privacy = importlib.util.module_from_spec(spec)
loader.exec_module(privacy)


class PrivacyTests(unittest.TestCase):
    def test_detects_addresses_and_identifiers(self):
        # Synthetic samples, assembled at runtime so this file itself stays clean.
        mac = ':'.join(['02', '00', '5e', '10', '00', '01'])
        ip4 = '.'.join(['192', '168', '0', '10'])
        ip6 = ':'.join(['2001', 'db8', '0', '0', '0', '0', '0', '1'])
        uid = '-'.join(['12345678', '1234', '1234', '1234', '123456789abc'])
        text = f'mac {mac} ip {ip4} v6 {ip6} boot {uid} root=UUID={uid}'
        kinds = {k for k, _ in privacy.findings('notes.md', text)}
        self.assertEqual(kinds, {'MAC', 'IPv4', 'IPv6', 'UUID', 'root UUID'})

    def test_allows_placeholders_and_source_code(self):
        self.assertEqual(privacy.findings('kit.txt', 'macaddr=00:90:4c:0d:f4:3e'), [])
        mac = ':'.join(['02', '00', '5e', '10', '00', '01'])
        self.assertEqual(privacy.findings('driver.c', f'static u8 mac[] = "{mac}"; ' + '.'.join(['10', '0', '0', '1'])), [])

    def test_personal_patterns_apply_everywhere(self):
        found = privacy.findings('x.c', 'connected to MyHomeNet', [re.compile('MyHomeNet')])
        self.assertEqual(found, [('personal', 'MyHomeNet')])

    @unittest.skipUnless(shutil.which('git') and (ROOT / '.git').exists(), 'needs a git checkout')
    def test_tracked_tree_is_clean(self):
        personal = privacy.local_patterns(ROOT)
        bad = []
        for name in privacy.tracked_files(ROOT):
            try:
                text = (ROOT / name).read_text(encoding='utf-8')
            except (UnicodeDecodeError, OSError):
                continue
            bad += [(name, k, v) for k, v in privacy.findings(name, text, personal)]
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
