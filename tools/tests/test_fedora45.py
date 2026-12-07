#!/usr/bin/env python3
"""Hardware-free checks that the repository is ready for a Fedora 45 rebase."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / 'packaging'


def spec_release(package):
    text = (ROOT / 'packaging' / f'{package}-kmod.spec').read_text()
    return re.search(r'^Release:\s*(\d+)', text, re.M).group(1)


def spec_version(name):
    text = (PKG / f'{name}-kmod.spec').read_text()
    return re.search(r'^Version:\s*(\S+)', text, re.M).group(1)


class Fedora45ReadinessTests(unittest.TestCase):
    def test_audio_spec_gate_and_tree_selection(self):
        spec = (PKG / 'macbook-cs8409-kmod.spec').read_text()
        self.assertIn('7.2.*|7.3.*)', spec)
        self.assertIn('hda-${series}', spec)
        self.assertEqual(spec.count("cut -d. -f1-2"), 2)  # build + install use the same tree

    def test_audio_two_trees_share_identical_apple_sources(self):
        src = PKG / f'sources/macbook-cs8409-{spec_version("macbook-cs8409")}'
        for series in ('7.2', '7.3'):
            self.assertTrue((src / f'hda-{series}/codecs/cirrus/Makefile').is_file())
        a = src / 'hda-7.2/codecs/cirrus'
        b = src / 'hda-7.3/codecs/cirrus'
        self.assertEqual(sorted(p.name for p in a.iterdir()), sorted(p.name for p in b.iterdir()))
        for f in a.iterdir():
            self.assertEqual(f.read_bytes(), (b / f.name).read_bytes(), f.name)

    def test_jacktbl_port_keeps_7_2_branch(self):
        src = PKG / f'sources/macbook-cs8409-{spec_version("macbook-cs8409")}'
        text = (src / 'hda-7.2/codecs/cirrus/cirrus_apple.h').read_text()
        self.assertIn('KERNEL_VERSION(7, 3, 0)', text)
        self.assertIn('codec->jacktbl_last = jack;', text)
        self.assertIn('jack = snd_array_new(&codec->jacktbl);', text)  # 7.2 path unchanged
        # No unguarded snd_array use of jacktbl on the 7.3 path.
        self.assertNotIn('codec->jacktbl.used)', text.replace('((codec)->jacktbl.used)', ''))

    def test_fc45_kit_matches_spec_versions(self):
        names = sorted(p.name for p in (ROOT / 'rebuild-kit/rpms-fc45').glob('*.rpm'))
        av, tv = spec_version('macbook-cs8409'), spec_version('macbook-t1-touchbar')
        ar, tr = spec_release('macbook-cs8409'), spec_release('macbook-t1-touchbar')
        self.assertEqual(names, sorted([
            f'akmod-macbook-cs8409-{av}-{ar}.fc45.x86_64.rpm',
            f'macbook-cs8409-kmod-common-{av}-{ar}.fc45.x86_64.rpm',
            f'akmod-macbook-t1-touchbar-{tv}-{tr}.fc45.x86_64.rpm',
            f'macbook-t1-touchbar-kmod-common-{tv}-{tr}.fc45.x86_64.rpm',
        ]))

    def test_rebase_script_never_reboots_and_has_check_mode(self):
        text = (ROOT / 'tools/rebase-fedora45.sh').read_text()
        self.assertIn('--check', text)
        self.assertIn('fedora/45/x86_64/silverblue', text)
        self.assertIn('rebuild-kit/rpms-fc45', text)
        for line in text.splitlines():
            stripped = line.strip()
            if 'systemctl reboot' in stripped:
                self.assertTrue(stripped.startswith(('echo', '#')), stripped)
        # Refuses to stack on an existing staged deployment.
        self.assertIn('already staged', text)
        # Kernel-bound layered packages are dropped in step 1 and re-resolved on F45.
        self.assertIn('BUILDDEPS=(akmods kernel-devel-matched)', text)
        self.assertIn('"${UNINSTALL[@]}" "${RELAYER[@]}"', text)
        self.assertIn('STEP2+=("--install=$p")', text)
        # A failed step 2 must not leave the driverless pending deployment behind.
        tail = text[text.index('if ! "${STEP2[@]}"'):]
        self.assertIn('rpm-ostree cleanup -p', tail.split('fi', 1)[0])

    def test_extension_declares_gnome_51(self):
        meta = json.loads((ROOT / 'extensions/lg-brightness@macbook-fedora-audit/metadata.json').read_text())
        self.assertIn('51', meta['shell-version'])
        installer = (ROOT / 'tools/install-lg-brightness-extension.sh').read_text()
        self.assertIn("'GNOME Shell 51.'*", installer)


if __name__ == '__main__':
    unittest.main()


class UpgradeSafetyTests(unittest.TestCase):
    """tools/upgrade.sh and the driver packages' kernel-series guard."""

    def test_driver_common_packages_block_unreviewed_kernels(self):
        for spec in ('macbook-cs8409-kmod.spec', 'macbook-t1-touchbar-kmod.spec'):
            text = (ROOT / 'packaging' / spec).read_text()
            common = text[text.index('%package common'):text.index('%description common')]
            self.assertIn('Conflicts: kernel-core >= 7.4', common, spec)

    def test_upgrade_gate_and_unpinning(self):
        import re
        script = (ROOT / 'tools/upgrade.sh').read_text()
        gate = re.search(r"SUPPORTED='([^']+)'", script).group(1)
        for ok in ('7.2.15-200.fc44', '7.3.8-300.fc45'):
            self.assertRegex(ok, gate)
        for bad in ('7.4.1-300.fc45', '8.0.0-100.fc46', '7.30.1'):
            self.assertNotRegex(bad, gate)
        self.assertIn('kernel-devel-matched-', script)
        self.assertIn('--install=kernel-devel-matched', script)
        self.assertIn('tools/audit.sh', script)
        self.assertNotRegex(script, r'(?m)^[^#]*\b(systemctl reboot|reboot)\b(?!.*")')
