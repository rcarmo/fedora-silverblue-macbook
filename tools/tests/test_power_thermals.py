#!/usr/bin/env python3
"""Hardware-free tests for TuneD profile, internal TB ASPM L1 and SMC fan floor."""
import configparser
import os
import subprocess
import importlib.machinery
import importlib.util
from pathlib import Path
import sys
import struct
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
KIT_FILES = ROOT / 'rebuild-kit/files'


def load_script(name, rel_path):
    # Never write __pycache__ into rebuild-kit/files (breaks SHA256SUMS / installs stray files).
    sys.dont_write_bytecode = True
    path = ROOT / rel_path
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


tb_aspm = load_script('macbook_tb_aspm', 'rebuild-kit/files/usr/local/sbin/macbook-tb-aspm')
fan_floor = load_script('macbook_fan_floor', 'rebuild-kit/files/usr/local/sbin/macbook-fan-floor')


class TbAspmTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.pci = base / 'pci'
        self.pci.mkdir()
        self.dmi = base / 'product_name'
        self.dmi.write_text('MacBookPro13,2\n')
        self.registers = {}
        self.writes = []

        for p in (
            patch.object(tb_aspm, 'PCI', self.pci),
            patch.object(tb_aspm, 'DMI_PRODUCT', self.dmi),
            patch.object(tb_aspm, 'run', side_effect=self.fake_setpci),
            patch.object(tb_aspm.os, 'geteuid', return_value=0),
            patch.object(tb_aspm, 'log', lambda *a, **k: None),
        ):
            p.start()
            self.addCleanup(p.stop)

        # Build realistic dual Alpine Ridge topology (6 internal links, 4 external ports).
        for idx, (root_bdf, root_id) in enumerate(sorted(tb_aspm.ROOTS.items())):
            up_bus = 0x03 if idx == 0 else 0x79
            sw_bus = up_bus + 1
            nhi_bus = sw_bus + 1
            xhci_bus = 0x2c if idx == 0 else 0xa2
            root = self.make_dev(base / f'tree{idx}' / root_bdf, root_id, 4)
            up = self.make_dev(root / f'0000:{up_bus:02x}:00.0', '8086:1578', 5)
            d0 = self.make_dev(up / f'0000:{sw_bus:02x}:00.0', '8086:15d3', 6)
            self.make_dev(d0 / f'0000:{nhi_bus:02x}:00.0', '8086:15d2', 0)
            self.ext1 = self.make_dev(up / f'0000:{sw_bus:02x}:01.0', '8086:15d3', 6)
            d2 = self.make_dev(up / f'0000:{sw_bus:02x}:02.0', '8086:15d3', 6)
            self.make_dev(d2 / f'0000:{xhci_bus:02x}:00.0', '8086:15d4', 0)
            self.make_dev(up / f'0000:{sw_bus:02x}:04.0', '8086:15d3', 6)

    def make_dev(self, real_path, dev_id, pcie_type, ctl=0x0140):
        real_path.mkdir(parents=True)
        vid, did = dev_id.split(':')
        (real_path / 'vendor').write_text(f'0x{vid}\n')
        (real_path / 'device').write_text(f'0x{did}\n')
        (self.pci / real_path.name).symlink_to(real_path)
        self.registers[real_path.name] = {
            'CAP_EXP+02.w': pcie_type << 4,
            'CAP_EXP+0c.L': 0x00000800,
            'CAP_EXP+10.w': ctl,
        }
        return real_path

    def fake_setpci(self, cmd, _flag, bdf, reg):
        self.assertEqual(cmd, '/usr/sbin/setpci')
        if '=' in reg:
            key, rhs = reg.split('=')
            val, mask = (int(x, 16) for x in rhs.split(':'))
            self.assertEqual(key, 'CAP_EXP+10.w')
            self.assertEqual(mask, 0x0002)
            self.writes.append((bdf, val))
            self.registers[bdf][key] = (self.registers[bdf][key] & ~mask) | (val & mask)
            return ''
        width = 4 if reg.endswith('.w') else 8
        return f'{self.registers[bdf][reg]:0{width}x}'

    def test_discovers_six_internal_links_and_preserves_other_bits(self):
        self.assertEqual(tb_aspm.status_report()['all_enabled'], False)
        summary = tb_aspm.apply_links(enable=True)
        self.assertEqual(summary['links'], 6)
        self.assertEqual(summary['functions'], 12)
        self.assertEqual(summary['changed'], 12)
        self.assertTrue(tb_aspm.status_report()['all_enabled'])
        # Unrelated LnkCtl bits (0x0140) are preserved.
        self.assertEqual(self.registers['0000:00:1c.4']['CAP_EXP+10.w'], 0x0142)

        off = tb_aspm.apply_links(enable=False)
        self.assertEqual(off['changed'], 12)
        self.assertFalse(tb_aspm.status_report()['all_enabled'])
        self.assertEqual(self.registers['0000:00:1c.4']['CAP_EXP+10.w'], 0x0140)

    def test_ignores_external_alpine_ridge_dock_on_hotplug_port(self):
        # Attach an external TB3 dock with identical Alpine Ridge IDs under external slot 01.0.
        dock_up = self.make_dev(self.ext1 / '0000:80:00.0', '8086:1578', 5)
        dock_dn = self.make_dev(dock_up / '0000:81:02.0', '8086:15d3', 6)
        dock_xhci = self.make_dev(dock_dn / '0000:82:00.0', '8086:15d4', 0)

        summary = tb_aspm.apply_links(enable=True)
        self.assertEqual(summary['links'], 6)
        touched = {bdf for bdf, _ in self.writes}
        self.assertNotIn(self.ext1.name, touched)
        self.assertNotIn(dock_up.name, touched)
        self.assertNotIn(dock_dn.name, touched)
        self.assertNotIn(dock_xhci.name, touched)

    def test_readback_mismatch_raises(self):
        def broken_setpci(cmd, flag, bdf, reg):
            if '=' in reg:
                return ''
            return self.fake_setpci(cmd, flag, bdf, reg)

        with patch.object(tb_aspm, 'run', side_effect=broken_setpci):
            with self.assertRaises(RuntimeError):
                tb_aspm.apply_links(enable=True)

    def remove_trees(self):
        """Simulate the short-S3 state: TB upstream ports removed, root ports remain."""
        for entry in list(self.pci.iterdir()):
            if entry.name not in tb_aspm.ROOTS:
                entry.unlink()

    def test_absent_tree_enable_is_graceful_and_disable_clears_root_ports(self):
        tb_aspm.apply_links(enable=True)
        self.remove_trees()
        report = tb_aspm.status_report()
        self.assertEqual(report['links'], [])
        self.assertTrue(report['any_enabled'])  # root ports kept L1 (as after a real S3 restore)
        self.assertFalse(report['all_enabled'])

        summary = tb_aspm.apply_links(enable=True)  # must not raise (TuneD/sleep hook path)
        self.assertEqual(summary['links'], 0)

        off = tb_aspm.apply_links(enable=False)
        self.assertEqual(off['changed'], 2)
        self.assertFalse(tb_aspm.status_report()['any_enabled'])
        for root in tb_aspm.ROOTS:
            self.assertEqual(self.registers[root]['CAP_EXP+10.w'] & 0x2, 0)

    def test_status_any_enabled_false_after_disable(self):
        tb_aspm.apply_links(enable=True)
        self.assertTrue(tb_aspm.status_report()['any_enabled'])
        tb_aspm.apply_links(enable=False)
        self.assertFalse(tb_aspm.status_report()['any_enabled'])

    def test_non_macbook_model_is_safe_noop(self):
        self.dmi.write_text('OtherLaptop\n')
        self.assertEqual(tb_aspm.main(['enable']), 0)
        self.assertEqual(self.writes, [])

    def suspend_root(self, bdf):
        power = (self.pci / bdf).resolve() / 'power'
        power.mkdir(exist_ok=True)
        (power / 'runtime_status').write_text('suspended\n')

    def test_inaccessible_endpoint_is_skipped_not_fatal(self):
        original = self.fake_setpci

        def dead_nhi(cmd, flag, bdf, reg):
            if bdf == '0000:05:00.0' and '=' not in reg:
                raise subprocess.CalledProcessError(1, cmd)
            return original(cmd, flag, bdf, reg)

        with patch.object(tb_aspm, 'run', side_effect=dead_nhi):
            summary = tb_aspm.apply_links(enable=True)
        self.assertEqual(summary['links'], 5)
        self.assertTrue(any('0000:05:00.0: skipped' in w for w in summary['warnings']))

    def test_powered_off_tree_is_not_read_by_enable_or_status(self):
        self.suspend_root('0000:00:1c.4')
        reads = []
        original = self.fake_setpci

        def tracking(cmd, flag, bdf, reg):
            reads.append(bdf)
            return original(cmd, flag, bdf, reg)

        with patch.object(tb_aspm, 'run', side_effect=tracking):
            summary = tb_aspm.apply_links(enable=True)
            report = tb_aspm.status_report()
        self.assertEqual(summary['links'], 3)
        self.assertEqual(summary['asleep'], ['0000:00:1c.4'])
        self.assertNotIn('0000:00:1c.4', reads)
        self.assertNotIn('0000:03:00.0', reads)
        self.assertEqual(report['asleep'], ['0000:00:1c.4'])
        self.assertTrue(report['all_enabled'])   # every powered link has L1

    def test_disable_still_wakes_and_clears_a_powered_off_tree(self):
        tb_aspm.apply_links(enable=True)
        self.suspend_root('0000:00:1c.4')
        off = tb_aspm.apply_links(enable=False)
        self.assertEqual(off['changed'], 12)
        self.assertEqual(self.registers['0000:00:1c.4']['CAP_EXP+10.w'] & 0x2, 0)

    def test_watch_restores_lost_l1_and_reports_it(self):
        messages = []
        with patch.object(tb_aspm, 'log', lambda m, *a: messages.append(m)), \
                patch.object(tb_aspm, 'held', return_value=False):
            def lose(_):   # something clears the root-port L1 between checks
                self.registers['0000:00:1c.4']['CAP_EXP+10.w'] &= ~0x2
            tb_aspm.watch(interval=0, iterations=1, sleep=lose)
        self.assertEqual(self.registers['0000:00:1c.4']['CAP_EXP+10.w'] & 0x2, 0x2)
        self.assertTrue(any('cleared on 0000:00:1c.4; restored' in m for m in messages), messages)

    def test_watch_pauses_while_held(self):
        with patch.object(tb_aspm, 'held', return_value=True):
            def lose(_):
                self.registers['0000:00:1c.4']['CAP_EXP+10.w'] &= ~0x2
            tb_aspm.watch(interval=0, iterations=1, sleep=lose)
        self.assertEqual(self.registers['0000:00:1c.4']['CAP_EXP+10.w'] & 0x2, 0)

    def test_held_ignores_stale_holds(self):
        with tempfile.TemporaryDirectory() as d, patch.object(tb_aspm, 'HOLD_DIR', Path(d)):
            self.assertFalse(tb_aspm.held())
            hold = Path(d) / 'hold.sleep'
            hold.touch()
            self.assertTrue(tb_aspm.held())
            os.utime(hold, (0, 0))
            self.assertFalse(tb_aspm.held())


class TbRtd3Tests(unittest.TestCase):
    """macbook-tb-rtd3 against a fake sysfs (MACBOOK_SYSFS_ROOT)."""
    HELPER = KIT_FILES / 'usr/local/sbin/macbook-tb-rtd3'

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        r = self.root = Path(self.temp.name)
        (r / 'sys/class/dmi/id').mkdir(parents=True)
        (r / 'sys/class/dmi/id/product_name').write_text('MacBookPro13,2\n')
        self.params = r / 'sys/module/macbook_tb_rtd3/parameters'
        self.params.mkdir(parents=True)
        (self.params / 'rp05').write_text('RTBT=1 RUSB=1\n')
        (self.params / 'rp09').write_text('RTBT=1 RUSB=1\n')
        (r / 'sys/bus/pci/devices').mkdir(parents=True)
        tb = r / 'sys/bus/pci/drivers/thunderbolt'
        tb.mkdir(parents=True)
        (tb / 'bind').write_text('')
        (r / 'sys/class/drm').mkdir(parents=True)
        dev = r / 'sys/devices/pci0000:00'
        self.rp = self.dev(dev / '0000:00:1c.4', '8086:9d14')
        up = self.dev(self.rp / '0000:03:00.0', '8086:1578')
        d0 = self.dev(up / '0000:04:00.0', '8086:15d3')
        self.nhi = self.dev(d0 / '0000:05:00.0', '8086:15d2')
        (self.nhi / 'driver').mkdir()
        (self.nhi / 'driver/unbind').write_text('')
        (self.nhi / 'domain0/0-0').mkdir(parents=True)
        d2 = self.dev(up / '0000:04:02.0', '8086:15d3')
        self.xhci = self.dev(d2 / '0000:2c:00.0', '8086:15d4')
        for bus, prod in (('usb3', '0002'), ('usb4', '0003')):
            u = self.xhci / bus
            (u / 'power').mkdir(parents=True)
            (u / 'idProduct').write_text(prod + '\n')
            (u / 'power/control').write_text('on\n')
        self.dev(dev / '0000:00:1d.0', '8086:9d18')   # left tree absent (short sleep)

    def dev(self, path, dev_id):
        path.mkdir(parents=True)
        vid, did = dev_id.split(':')
        (path / 'vendor').write_text(f'0x{vid}\n')
        (path / 'device').write_text(f'0x{did}\n')
        (path / 'power').mkdir()
        (path / 'power/runtime_status').write_text('active\n')
        (path / 'power/control').write_text('auto\n')
        if path.name.startswith('0000:00:'):
            (self.root / 'sys/bus/pci/devices' / path.name).symlink_to(path)
        return path

    def fresh(self, *ports):
        run = self.root / 'run'
        run.mkdir(exist_ok=True)
        for p in ports or ('RP05',):
            (run / f'fresh.{p}').touch()

    def run_helper(self, *args):
        env = {**os.environ, 'MACBOOK_SYSFS_ROOT': str(self.root), 'MACBOOK_TB_LOG': '1',
               'MACBOOK_TB_RUN': str(self.root / 'run')}
        res = subprocess.run(['/usr/bin/bash', str(self.HELPER), *args], env=env,
                             capture_output=True, text=True, timeout=30)
        return res.returncode, res.stdout + res.stderr

    def test_status_reports_both_ports(self):
        code, out = self.run_helper('status')
        self.assertEqual(code, 0)
        self.assertIn('RP05 root=active RTBT=1 RUSB=1 nhi=bound usb=0 tb=0 hub=on', out)
        self.assertIn('RP09 tree incomplete', out)

    def test_off_refuses_while_a_usb_device_is_attached(self):
        self.fresh()
        dev = self.xhci / 'usb4/4-1'
        dev.mkdir()
        (dev / 'idVendor').write_text('0bda\n')
        code, out = self.run_helper('off', 'RP05')
        self.assertEqual(code, 1)
        self.assertIn('in use', out)
        self.assertEqual((self.params / 'rp05').read_text(), 'RTBT=1 RUSB=1\n')

    def test_off_refuses_with_a_thunderbolt_device_or_display(self):
        self.fresh()
        (self.nhi / 'domain0/0-1').mkdir()
        self.assertIn('in use', self.run_helper('off', 'RP05')[1])
        (self.nhi / 'domain0/0-1').rmdir()
        status = self.root / 'sys/class/drm/card1-DP-1'
        status.mkdir()
        (status / 'status').write_text('connected\n')
        self.assertIn('in use', self.run_helper('off', 'RP05')[1])

    def test_off_clears_rtpc_releases_hub_and_nhi(self):
        self.fresh()
        (self.rp / 'power/runtime_status').write_text('suspended\n')   # tree suspends
        code, out = self.run_helper('off', 'RP05')
        self.assertEqual(code, 0, out)
        self.assertEqual((self.params / 'rp05').read_text().strip(), '0')
        self.assertEqual((self.xhci / 'usb4/power/control').read_text().strip(), 'auto')
        self.assertEqual((self.xhci / 'usb3/power/control').read_text().strip(), 'on')   # USB2 hub untouched
        self.assertEqual((self.nhi / 'driver/unbind').read_text().strip(), '0000:05:00.0')
        self.assertEqual((self.nhi / 'power/control').read_text().strip(), 'auto')
        self.assertIn('RP05: off', out)

    def test_off_rolls_back_if_the_tree_stays_awake(self):
        self.fresh()
        code, out = self.run_helper('off', 'RP05')   # root stays "active" in the fake
        self.assertEqual(code, 1)
        self.assertIn('did not suspend', out)
        self.assertTrue((self.root / 'run/failed.RP05').exists())   # no retry loop
        self.assertIn('not retrying', self.run_helper('off', 'RP05')[1])
        self.assertEqual((self.params / 'rp05').read_text().strip(), '1')
        self.assertEqual((self.xhci / 'usb4/power/control').read_text().strip(), 'on')

    def test_hold_powers_on_and_blocks_off(self):
        import shutil
        shutil.rmtree(self.nhi / 'driver')   # unbound, as after "off"
        code, out = self.run_helper('hold', 'sleep')
        self.assertEqual(code, 0, out)
        self.assertEqual((self.params / 'rp05').read_text().strip(), '1')
        bind = self.root / 'sys/bus/pci/drivers/thunderbolt/bind'
        self.assertEqual(bind.read_text().strip(), '0000:05:00.0')
        self.assertTrue((self.root / 'run/hold.sleep').exists())
        (self.nhi / 'driver').mkdir()
        (self.rp / 'power/runtime_status').write_text('suspended\n')
        self.fresh()
        self.assertIn('hold active', self.run_helper('off', 'RP05')[1])
        self.run_helper('release', 'sleep')
        self.assertFalse((self.root / 'run/hold.sleep').exists())

    def test_hold_without_module_changes_nothing(self):
        import shutil
        shutil.rmtree(self.params.parent)
        code, _ = self.run_helper('hold', 'sleep')
        self.assertEqual(code, 0)
        self.assertEqual((self.root / 'sys/bus/pci/drivers/thunderbolt/bind').read_text(), '')

    def test_wake_is_not_blocked_by_a_long_running_holder(self):
        # Regression: the service loop kept the lock while sleeping, so "wake" waited 30 s.
        import shutil
        shutil.rmtree(self.nhi / 'driver')
        run = self.root / 'run'
        run.mkdir(exist_ok=True)
        holder = subprocess.Popen(['/usr/bin/bash', '-c', f'exec 9> {run}/lock; flock 9; sleep 20'])
        self.addCleanup(holder.kill)
        import time
        time.sleep(0.3)
        holder.kill(); holder.wait()   # a finished operation must release it
        start = time.monotonic()
        code, out = self.run_helper('wake', 'RP05')
        self.assertEqual(code, 0, out)
        self.assertLess(time.monotonic() - start, 10)
        self.assertNotIn('lock timeout', out)
        text = self.HELPER.read_text()
        loop = text[text.index('loop() {'):text.index('\n}\n', text.index('loop() {'))]
        self.assertNotIn('exec 9', loop)
        self.assertIn('locked power_off', loop)

    def test_cold_booted_tree_is_never_powered_off(self):
        (self.rp / 'power/runtime_status').write_text('suspended\n')
        code, out = self.run_helper('off', 'RP05')
        self.assertEqual(code, 1)
        self.assertIn('not re-initialised by a sleep', out)
        self.assertEqual((self.params / 'rp05').read_text(), 'RTBT=1 RUSB=1\n')
        self.assertIn('stays on', self.run_helper('status')[1])

    def test_resumed_marks_complete_trees_fresh_and_clears_failures(self):
        run = self.root / 'run'
        run.mkdir()
        (run / 'failed.RP05').touch()
        code, _ = self.run_helper('resumed')
        self.assertEqual(code, 0)
        self.assertTrue((run / 'fresh.RP05').exists())
        self.assertFalse((run / 'fresh.RP09').exists())   # incomplete tree
        self.assertFalse((run / 'failed.RP05').exists())
        hook = (KIT_FILES / 'usr/local/sbin/macbook-sleep-hook').read_text()
        post = hook[hook.index('\npost)'):]
        self.assertLess(post.index('"$TB" post suspend'), post.index('"$RTD3" resumed'))

    def test_never_reads_pci_config_space(self):
        text = self.HELPER.read_text()
        self.assertNotIn('setpci', text)
        self.assertNotIn('/config', text)
        self.assertNotIn('lspci', text)

    def test_wiring(self):
        unit = configparser.ConfigParser(strict=False)
        unit.optionxform = str
        unit.read(KIT_FILES / 'etc/systemd/system/macbook-tb-rtd3.service')
        self.assertNotIn('Install', unit.sections())
        self.assertIn('run', unit['Service']['ExecStart'])
        self.assertIn('on all', unit['Service']['ExecStopPost'])
        prof = configparser.ConfigParser(strict=False)
        prof.read(KIT_FILES / 'etc/tuned/profiles/macbook-powersave/tuned.conf')
        # Not enabled: cold-booted controllers lost their host router (2026-12-07).
        self.assertNotIn('service.macbook-tb-rtd3', prof['service'])
        rule = (KIT_FILES / 'etc/udev/rules.d/74-macbook-tb-rtd3.rules').read_text()
        self.assertIn('KERNEL=="macbook_tb_rtd3"', rule)
        self.assertIn('ENV{MACBOOK_TB_RTD3}=="wake"', rule)
        self.assertIn('macbook-tb-rtd3 wake $env{PORT}', rule)
        hook = (KIT_FILES / 'usr/local/sbin/macbook-sleep-hook').read_text()
        pre = hook[hook.index('\npre)'):hook.index('\npost)')]
        post = hook[hook.index('\npost)'):]
        self.assertLess(pre.index('"$RTD3" hold sleep'), pre.index('macbook-tb-aspm disable'))
        self.assertLess(pre.index('"$RTD3" hold sleep'), pre.index('"$TB" pre suspend'))
        self.assertLess(post.index('macbook-tb-aspm enable'), post.index('"$RTD3" release sleep'))
        display = (KIT_FILES / 'usr/local/sbin/macbook-usbc-display-check').read_text()
        reinit = display[display.index('reinit() {'):]
        self.assertLess(reinit.index('hold usbc-display'), reinit.index('echo 1 > "$up/remove"'))
        self.assertIn('release usbc-display', reinit)
        for rel in ('rebuild-kit/install-files.sh', 'tools/install-power-thermals.sh'):
            self.assertIn('macbook-tb-rtd3.service', (ROOT / rel).read_text())


class FanFloorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.platform = base / 'platform'
        self.smc = self.platform / 'applesmc.768'
        self.smc.mkdir(parents=True)
        self.dmi = base / 'product_name'
        self.dmi.write_text('MacBookPro13,2\n')

        for p in (
            patch.object(fan_floor, 'PLATFORM', self.platform),
            patch.object(fan_floor, 'DMI_PRODUCT', self.dmi),
            patch.object(fan_floor.os, 'geteuid', return_value=0),
            patch.object(fan_floor, 'log', lambda *a, **k: None),
        ):
            p.start()
            self.addCleanup(p.stop)

        sensors = {
            1: ('Ts0S', 34000),
            2: ('Ts1S', 34200),
            3: ('Th1H', 43000),
            4: ('TC0F', 50000),
            5: ('TW0P', -127000),  # unpopulated sentinel
        }
        for idx, (label, millic) in sensors.items():
            (self.smc / f'temp{idx}_label').write_text(f'{label}\n')
            (self.smc / f'temp{idx}_input').write_text(f'{millic}\n')

        for idx, (mn, mx) in ((1, (1250, 6336)), (2, (1350, 6864))):
            (self.smc / f'fan{idx}_input').write_text(f'{mn}\n')
            (self.smc / f'fan{idx}_min').write_text(f'{mn}\n')
            (self.smc / f'fan{idx}_max').write_text(f'{mx}\n')
            (self.smc / f'fan{idx}_manual').write_text('0\n')

    def test_hysteresis_and_sentinel_filtering(self):
        mapping = fan_floor.discover_sensors(self.smc)
        t = fan_floor.read_telemetry(self.smc, mapping)
        self.assertEqual(t, {'skin_c': 34.2, 'fin_c': 43.0, 'cpu_c': 50.0})
        self.assertEqual(fan_floor.choose_step(0, t), 0)

        # Warm bottom case (39.8 C) jumps straight to step 3 (2950 / 3190 RPM).
        step = fan_floor.choose_step(0, {'skin_c': 39.8, 'fin_c': 48.5, 'cpu_c': 57.0})
        self.assertEqual(step, 3)

        # Cooling to 38.4 C stays in step 3 (hysteresis exit is <= 38.0 C).
        self.assertEqual(fan_floor.choose_step(step, {'skin_c': 38.4, 'fin_c': 48.0, 'cpu_c': 55.0}), 3)

        # Cooling to 37.5 C / fin 47.5 C drops one step to step 2 (2350 / 2540 RPM).
        step = fan_floor.choose_step(step, {'skin_c': 37.5, 'fin_c': 47.5, 'cpu_c': 55.0})
        self.assertEqual(step, 2)

        # Fully cool returns to step 0 (1250 / 1350 RPM).
        self.assertEqual(fan_floor.choose_step(step, {'skin_c': 34.0, 'fin_c': 42.0, 'cpu_c': 49.0}), 0)

    def test_read_rpm_reports_measured_speeds(self):
        self.assertEqual(fan_floor.read_rpm(self.smc), [1250, 1350])
        (self.smc / 'fan1_input').write_text('0\n')
        (self.smc / 'fan2_input').write_text('0\n')
        self.assertEqual(fan_floor.read_rpm(self.smc), [0, 0])

    def test_never_modifies_manual_flag_and_respects_manual_override(self):
        (self.smc / 'fan1_manual').write_text('1\n')
        fan_floor.apply_floor(self.smc, (2350, 2540))
        self.assertEqual((self.smc / 'fan1_min').read_text().strip(), '1250')
        self.assertEqual((self.smc / 'fan2_min').read_text().strip(), '2540')
        self.assertEqual((self.smc / 'fan1_manual').read_text().strip(), '1')
        self.assertEqual((self.smc / 'fan2_manual').read_text().strip(), '0')


class FanFloorHwmonTests(unittest.TestCase):
    """Linux 7.3+ layout: attributes under applesmc.768/hwmon/hwmonN, pwmN_enable instead of fanN_manual."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.platform = base / 'platform'
        (self.platform / 'applesmc.768').mkdir(parents=True)
        (self.platform / 'applesmc.768' / 'key_count').write_text('873\n')
        self.smc = self.platform / 'applesmc.768' / 'hwmon' / 'hwmon3'
        self.smc.mkdir(parents=True)
        for p in (patch.object(fan_floor, 'PLATFORM', self.platform),
                  patch.object(fan_floor.os, 'geteuid', return_value=0),
                  patch.object(fan_floor, 'log', lambda *a, **k: None)):
            p.start()
            self.addCleanup(p.stop)
        (self.smc / 'temp7_label').write_text('TC0F\n')
        (self.smc / 'temp7_input').write_text('55000\n')
        for idx, (mn, mx) in ((1, (1250, 6336)), (2, (1350, 6864))):
            for name, val in (('input', 0), ('min', mn), ('max', mx), ('target', 0)):
                (self.smc / f'fan{idx}_{name}').write_text(f'{val}\n')
            (self.smc / f'pwm{idx}_enable').write_text('2\n')

    def test_finds_hwmon_dir_and_maps_pwm_enable(self):
        self.assertEqual(fan_floor.find_smc(), self.smc)
        self.assertEqual(fan_floor.fan_manual(self.smc, 1), 0)
        (self.smc / 'pwm1_enable').write_text('1\n')
        self.assertEqual(fan_floor.fan_manual(self.smc, 1), 1)
        fan_floor.apply_floor(self.smc, (2350, 2540))
        self.assertEqual((self.smc / 'fan1_min').read_text().strip(), '1250')   # manual fan untouched
        self.assertEqual((self.smc / 'fan2_min').read_text().strip(), '2540')
        self.assertEqual((self.smc / 'pwm1_enable').read_text().strip(), '1')   # never written
        self.assertEqual((self.smc / 'pwm2_enable').read_text().strip(), '2')
        fans = fan_floor.read_fans(self.smc)
        self.assertEqual([f['target'] for f in fans], [0, 0])
        self.assertTrue(fan_floor.discover_sensors(self.smc))


class FanFloorCliTests(FanFloorTests):
    def test_daemon_command_dispatches_to_loop(self):
        with patch.object(fan_floor, 'daemon_loop') as loop:
            self.assertEqual(fan_floor.main(['daemon', '--interval', '7']), 0)
        loop.assert_called_once_with(7.0)

    def test_status_and_reset_commands(self):
        self.assertEqual(fan_floor.main(['status']), 0)
        (self.smc / 'fan1_min').write_text('2350\n')
        self.assertEqual(fan_floor.main(['reset']), 0)
        self.assertEqual((self.smc / 'fan1_min').read_text().strip(), '1250')


class TouchbarIdleTests(unittest.TestCase):
    HELPER = KIT_FILES / 'usr/local/sbin/macbook-touchbar-idle'

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.root = root
        (root / 'sys/class/dmi/id').mkdir(parents=True)
        (root / 'sys/class/dmi/id/product_name').write_text('MacBookPro13,2\n')
        (root / 'sys/module/apple_touchbar/parameters').mkdir(parents=True)
        (root / 'sys/module/apple_touchbar/parameters/idle_timeout').write_text('300\n')
        drv = root / 'sys/bus/hid/drivers/apple-touchbar'
        self.keys = drv / '0003:1D6B:0301.0014'
        self.user = drv / '0003:1D6B:0301.0099'
        self.disp = drv / '0003:1D6B:0301.0017'   # display interface: no idle_timeout attr
        for d in (self.keys, self.user, self.disp):
            d.mkdir(parents=True)
        (self.keys / 'idle_timeout').write_text('300\n')
        (self.user / 'idle_timeout').write_text('-2\n')   # user turned blanking off
        self.bin = root / 'bin'
        self.bin.mkdir()
        (self.bin / 'logger').write_text('#!/bin/sh\nexit 0\n')
        self.active = root / 'active'
        (self.bin / 'systemctl').write_text(f'#!/bin/sh\n[ -e {self.active} ]\n')
        for f in self.bin.iterdir():
            f.chmod(0o755)

    def run_helper(self, *args):
        env = dict(os.environ, MACBOOK_SYSFS_ROOT=str(self.root),
                   PATH=f'{self.bin}:/usr/bin:/bin')
        return subprocess.run(['/usr/bin/bash', str(self.HELPER), *args], env=env,
                              capture_output=True, text=True, check=True)

    def value(self, d):
        return (d / 'idle_timeout').read_text().strip()

    def test_apply_restore_only_touch_our_value(self):
        self.run_helper('apply')
        self.assertEqual(self.value(self.keys), '60')
        self.assertEqual(self.value(self.user), '-2')
        self.run_helper('restore')
        self.assertEqual(self.value(self.keys), '300')
        self.assertEqual(self.value(self.user), '-2')

    def test_sync_after_reenumeration_respects_service_state(self):
        self.run_helper('sync')                  # not in Power Saver
        self.assertEqual(self.value(self.keys), '300')
        self.active.write_text('')               # Power Saver: service active
        self.run_helper('sync')                  # new device appeared at driver default
        self.assertEqual(self.value(self.keys), '60')

    def test_profile_unit_and_udev_rule(self):
        prof = configparser.ConfigParser()
        prof.optionxform = str
        prof.read(KIT_FILES / 'etc/tuned/profiles/macbook-powersave/tuned.conf')
        self.assertEqual(prof['service']['service.macbook-touchbar-idle'], 'start')
        self.assertFalse(any('apple-touchbar' in k for k in prof['sysfs']),
                         'per-device sysfs path goes stale after T1 re-enumeration')
        unit = configparser.ConfigParser(strict=False)
        unit.optionxform = str
        unit.read(KIT_FILES / 'etc/systemd/system/macbook-touchbar-idle.service')
        self.assertNotIn('Install', unit.sections())
        self.assertNotIn('After', unit['Unit'])
        self.assertIn('restore', unit['Service']['ExecStop'])
        rule = (KIT_FILES / 'etc/udev/rules.d/71-macbook-touchbar-idle.rules').read_text()
        self.assertIn('ACTION=="bind"', rule)
        self.assertIn('DRIVER=="apple-touchbar"', rule)
        self.assertIn('macbook-touchbar-idle sync', rule)


class UsbcDisplayCheckTests(unittest.TestCase):
    HELPER = KIT_FILES / 'usr/local/sbin/macbook-usbc-display-check'

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        r = Path(self.temp.name)
        self.root, self.run = r / 'root', r / 'run'
        (self.root / 'sys/class/dmi/id').mkdir(parents=True)
        (self.root / 'sys/class/dmi/id/product_name').write_text('MacBookPro13,2\n')
        (self.root / 'sys/class/drm/card1-DP-1').mkdir(parents=True)
        (self.root / 'sys/class/drm/card1-DP-1/status').write_text('disconnected\n')
        (self.root / 'sys/bus/pci').mkdir(parents=True)
        (self.root / 'sys/bus/pci/rescan').write_text('')
        (self.root / 'sys/block').mkdir(parents=True)
        self.xhci = self.root / 'sys/bus/pci/drivers/xhci_hcd'; self.xhci.mkdir(parents=True)
        self.tbdrv = self.root / 'sys/bus/pci/drivers/thunderbolt'; self.tbdrv.mkdir(parents=True)
        self.ups = []
        for i, (rp, up) in enumerate((('0000:00:1c.4', '0000:03:00.0'), ('0000:00:1d.0', '0000:79:00.0'))):
            nhi = self.root / f'sys/devices/pci0000:00/{rp}/{up}/0000:0{4+i}:00.0/0000:0{5+i}:00.0'
            nhi.mkdir(parents=True)
            (nhi.parent.parent / 'remove').write_text('')
            (self.tbdrv / nhi.name).symlink_to(nhi)
            self.ups.append(nhi.parent.parent)
        self.bin = r / 'bin'; self.bin.mkdir()
        self.notes = r / 'notes'
        stubs = {'logger': 'exit 0', 'loginctl': 'echo "2 1000 me seat0 3352 user tty2 no -"',
                 'runuser': f'echo "$@" >> {self.notes}', 'id': 'echo me'}
        for name, body in stubs.items():
            (self.bin / name).write_text(f'#!/bin/sh\n{body}\n'); (self.bin / name).chmod(0o755)

    def set_xhci(self, n):
        for f in self.xhci.iterdir(): f.unlink()
        for i in range(n): (self.xhci / f'0000:0{i}:00.0').write_text('')

    def run_helper(self, *args):
        env = dict(os.environ, MACBOOK_SYSFS_ROOT=str(self.root), MACBOOK_RUN_DIR=str(self.run),
                   MACBOOK_SETTLE='0', PATH=f'{self.bin}:/usr/bin:/bin')
        subprocess.run(['/usr/bin/bash', str(self.HELPER), *args], env=env, check=True, capture_output=True, timeout=30)
        return self.notes.read_text() if self.notes.exists() else ''

    def test_connected_display_is_left_alone(self):
        (self.root / 'sys/class/drm/card1-DP-1/status').write_text('connected\n')
        self.set_xhci(3)
        self.assertEqual(self.run_helper(), '')
        self.assertEqual([(u / 'remove').read_text() for u in self.ups], ['', ''])

    def test_dead_tree_asks_for_a_one_minute_sleep_without_touching_pci(self):
        self.set_xhci(1)
        self.assertIn('Close the lid for about a minute', self.run_helper())
        self.assertEqual([(u / 'remove').read_text() for u in self.ups], ['', ''])

    def test_live_trees_are_reinitialised_once_then_replug_only(self):
        self.set_xhci(3)
        self.assertIn('Unplug the display and plug it in again', self.run_helper())
        self.assertEqual([(u / 'remove').read_text().strip() for u in self.ups], ['1', '1'])
        self.assertEqual((self.root / 'sys/bus/pci/rescan').read_text().strip(), '1')
        for u in self.ups: (u / 'remove').write_text('')
        self.notes.unlink()
        self.assertIn('Unplug the display', self.run_helper())     # within 60 s: no second re-init
        self.assertEqual([(u / 'remove').read_text() for u in self.ups], ['', ''])

    def test_resume_mode_reinitialises_silently_only_when_idle(self):
        self.set_xhci(3)
        self.assertEqual(self.run_helper('resume'), '')                 # no notification
        self.assertEqual([(u / 'remove').read_text().strip() for u in self.ups], ['1', '1'])
        for u in self.ups: (u / 'remove').write_text('')
        self.set_xhci(1)                                                # dead tree: nothing to do
        self.run_helper('resume')
        self.assertEqual([(u / 'remove').read_text() for u in self.ups], ['', ''])
        self.set_xhci(3)                                                # display already connected
        (self.root / 'sys/class/drm/card1-DP-1/status').write_text('connected\n')
        self.run_helper('resume')
        self.assertEqual([(u / 'remove').read_text() for u in self.ups], ['', ''])

    def test_sleep_hook_schedules_resume_reinit(self):
        hook = (KIT_FILES / 'usr/local/sbin/macbook-sleep-hook').read_text()
        post = hook[hook.index('\npost)'):]
        self.assertIn('--on-active=10', post)
        self.assertIn('macbook-usbc-display-check resume', post)
        pre = hook[hook.index('\npre)'):hook.index('\npost)')]
        self.assertLess(pre.index('XHCI_BEFORE='), pre.index('"$TB" pre suspend'))

    def test_udev_rule_matches_billboard_class(self):
        rule = (KIT_FILES / 'etc/udev/rules.d/72-macbook-usbc-display.rules').read_text()
        self.assertIn('ATTR{bDeviceClass}=="11"', rule)
        self.assertIn('systemd-run --no-block', rule)
        self.assertIn('macbook-usbc-display-check', rule)


class SleepHookTests(unittest.TestCase):
    def test_lid_closed_spit_wake_is_disabled_and_restored_with_evidence(self):
        hook = (KIT_FILES / 'usr/local/sbin/macbook-sleep-hook').read_text()
        pre = hook[hook.index('\npre)'):hook.index('\npost)')]
        post = hook[hook.index('\npost)'):]
        self.assertIn('grep -q closed /proc/acpi/button/lid/LID0/state', pre)
        self.assertIn('echo SPIT > /proc/acpi/wakeup', pre)
        self.assertIn('evidence > "$STATE/evidence-pre"', pre)
        self.assertLess(post.index('evidence > "$STATE/evidence-post"'), post.index('socw 1 post'))
        self.assertIn('SPIT wake restored', post)
        self.assertIn('report_sleep', post)

    def test_l1_cleared_before_thunderbolt_removal_and_reapplied_after(self):
        hook = (KIT_FILES / 'usr/local/sbin/macbook-sleep-hook').read_text()
        pre = hook[hook.index('\npre)'):hook.index('\npost)')]
        post = hook[hook.index('\npost)'):]
        self.assertLess(pre.index('macbook-tb-aspm disable'), pre.index('"$TB" pre suspend'))
        self.assertLess(post.index('"$TB" post suspend'), post.index('macbook-tb-aspm enable'))


wifi_btcoex = load_script('macbook_wifi_btcoex', 'rebuild-kit/files/usr/local/sbin/macbook-wifi-btcoex')


class WifiBtcoexTests(unittest.TestCase):
    """btc_mode 3 keeps Bluetooth LE devices usable next to 2.4 GHz Wi-Fi."""

    def test_reads_the_value_after_the_netlink_attribute_header(self):
        sample = ('vendor response: 44 00 02 00 05 00 00 00 6d 6f 64 65 00 00 00 00 \n'
                  'vendor response: 00 00 00 00 00 00 00 00 00 00 00 00 0\n')
        with patch.object(wifi_btcoex, 'dcmd', return_value=sample) as d:
            self.assertEqual(wifi_btcoex.get_int('wlp2s0', 'btc_mode'), 5)
        cmd, payload, retlen, setflag = d.call_args.args[1:]
        self.assertEqual((cmd, payload, setflag), (262, b'btc_mode\0', 0))

    def test_set_payload_is_name_nul_and_le32(self):
        with patch.object(wifi_btcoex, 'dcmd', return_value='') as d:
            wifi_btcoex.set_int('wlp2s0', 'btc_mode', 3)
        cmd, payload, retlen, setflag = d.call_args.args[1:]
        self.assertEqual((cmd, setflag), (263, 1))
        self.assertEqual(payload, b'btc_mode\0' + struct.pack('<i', 3))
        self.assertEqual(retlen, len(payload))
        self.assertEqual(wifi_btcoex.MODE, 3)

    def test_le_channel_map_avoids_wifi_channel_6(self):
        chmap = load_script('bt_le_channel_map', 'tools/bt-le-channel-map.py')
        bad, mask = chmap.channel_map(2437)
        self.assertEqual(bad, list(range(11, 22)))
        self.assertEqual(mask, 0x1fffc007ff)
        self.assertEqual(chmap.channel_map(0), ([], (1 << 37) - 1))
        self.assertEqual(chmap.data_channel_mhz(10), 2424)
        self.assertEqual(chmap.data_channel_mhz(11), 2428)   # 2426 MHz is advertising channel 38

    def test_diagnostic_tools_use_the_installed_helper_and_keep_captures_local(self):
        iovar = (ROOT / 'tools/brcmfmac-iovar.py').read_text()
        self.assertIn('rebuild-kit/files/usr/local/sbin/macbook-wifi-btcoex', iovar)
        trace = (ROOT / 'tools/bt-trace.sh').read_text()
        self.assertIn('tools/logs', trace)
        self.assertIn('Disconnect Complete', trace)
        fetch = (ROOT / 'tools/fetch-bootcamp.sh').read_text()
        self.assertIn('~/Downloads/BootCamp-', fetch)
        self.assertNotIn('rm -rf "$D"', fetch)   # the download is kept

    def test_dispatcher_and_unit_wiring(self):
        hook = (KIT_FILES / 'etc/NetworkManager/dispatcher.d/50-macbook-wifi-btcoex').read_text()
        self.assertIn('${2:-} == up', hook)
        self.assertIn('/wireless', hook)
        self.assertIn('systemctl start --no-block macbook-wifi-btcoex.service', hook)
        self.assertTrue(os.access(KIT_FILES / 'etc/NetworkManager/dispatcher.d/50-macbook-wifi-btcoex', os.X_OK))
        unit = configparser.ConfigParser(strict=False)
        unit.optionxform = str
        unit.read(KIT_FILES / 'etc/systemd/system/macbook-wifi-btcoex.service')
        self.assertNotIn('Install', unit.sections())   # only the dispatcher starts it
        self.assertEqual(unit['Service']['Type'], 'oneshot')
        self.assertIn('macbook-wifi-btcoex apply', unit['Service']['ExecStart'])


class LidAcPolicyTests(unittest.TestCase):
    """On AC the SMC wakes S3 within seconds: a closed lid only locks; unplugging suspends."""

    def test_logind_locks_on_ac_and_keeps_battery_suspend(self):
        conf = configparser.ConfigParser()
        conf.read(KIT_FILES / 'etc/systemd/logind.conf.d/50-macbook-lid-ac.conf')
        self.assertEqual(conf['Login']['HandleLidSwitchExternalPower'], 'lock')
        self.assertNotIn('HandleLidSwitch', conf['Login'])   # battery: logind default (suspend)

    def test_no_idle_suspend_on_ac_default(self):
        db = (KIT_FILES / 'etc/dconf/db/local.d/50-macbook-power').read_text()
        self.assertIn('[org/gnome/settings-daemon/plugins/power]', db)
        self.assertIn("sleep-inactive-ac-type='nothing'", db)
        self.assertNotIn('battery', db.split(']', 1)[1])
        self.assertIn('dconf update', (ROOT / 'rebuild-kit/install-files.sh').read_text())

    def test_unplug_rule_is_delayed_and_oneshot(self):
        rule = (KIT_FILES / 'etc/udev/rules.d/73-macbook-lid-unplug.rules').read_text()
        self.assertIn('KERNEL=="ADP1"', rule)
        self.assertIn('ATTR{online}=="0"', rule)
        self.assertIn('--on-active=20', rule)
        self.assertIn('RemainAfterElapse=no', rule)
        self.assertIn('/usr/local/sbin/macbook-lid-unplug', rule)

    def run_unplug(self, lid, ac, docked='b false', suspend_state='inactive'):
        script = (KIT_FILES / 'usr/local/sbin/macbook-lid-unplug').read_text()
        script = script.replace('/proc/acpi/button/lid/LID0/state', '$FAKE/lid')
        script = script.replace('/sys/class/power_supply/ADP1/online', '$FAKE/ac')
        script = script.replace('export PATH=/usr/sbin:/usr/bin', 'export PATH=$FAKE/bin:$PATH')
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d); (fake / 'bin').mkdir()
            (fake / 'lid').write_text(f'state:      {lid}\n'); (fake / 'ac').write_text(f'{ac}\n')
            stubs = {
                'logger': 'shift 2; echo "LOG $*"',
                'busctl': f'echo "{docked}"',
                'systemctl': f'[[ $1 == show ]] && echo {suspend_state} || echo "CALL systemctl $*"',
            }
            for name, body in stubs.items():
                (fake / 'bin' / name).write_text(f'#!/usr/bin/bash\n{body}\n'); (fake / 'bin' / name).chmod(0o755)
            return subprocess.run(['/usr/bin/bash', '-c', script], env={**os.environ, 'FAKE': d},
                                  capture_output=True, text=True, check=True).stdout

    def test_unplug_suspends_only_when_closed_on_battery_undocked_and_idle(self):
        self.assertIn('CALL systemctl suspend', self.run_unplug('closed', 0))
        self.assertNotIn('CALL', self.run_unplug('open', 0))
        self.assertNotIn('CALL', self.run_unplug('closed', 1))
        self.assertNotIn('CALL', self.run_unplug('closed', 0, suspend_state='active'))
        out = self.run_unplug('closed', 0, docked='b true')
        self.assertNotIn('CALL', out)
        self.assertIn('docked', out)


class TunedProfileTests(unittest.TestCase):
    def test_ppd_and_powersave_profile_parse_cleanly(self):
        ppd = configparser.ConfigParser()
        ppd.optionxform = str
        ppd.read(KIT_FILES / 'etc/tuned/ppd.conf')
        self.assertEqual(ppd['profiles']['power-saver'], 'macbook-powersave')
        self.assertEqual(ppd['profiles']['balanced'], 'balanced')
        self.assertEqual(ppd['battery']['balanced'], 'balanced-battery')

        # Must parse identically even with Python's default ('=', ':') delimiters.
        prof = configparser.ConfigParser()
        prof.optionxform = str
        prof.read(KIT_FILES / 'etc/tuned/profiles/macbook-powersave/tuned.conf')
        self.assertEqual(prof['main']['include'], 'powersave')
        self.assertEqual(prof['cpu']['boost'], '0')
        self.assertEqual(prof['cpu']['max_perf_pct'], '55')
        self.assertEqual(prof['cpu']['energy_performance_preference'], 'power')
        sysfs_items = dict(prof['sysfs'])
        for key in sysfs_items:
            self.assertTrue(key.startswith('/sys/'), f'Invalid sysfs key: {key}')
            self.assertNotIn(':', key, f'Colon in sysfs key splits under ConfigParser: {key}')
        self.assertEqual(
            sysfs_items['/sys/class/powercap/intel-rapl?0/constraint_0_power_limit_uw'],
            '8000000',
        )
        # Thunderbolt L1 is owned by this profile only (start here, TuneD rollback stops it).
        self.assertEqual(prof['service']['service.macbook-tb-aspm'], 'start')

    def test_tb_aspm_unit_is_static_and_cannot_deadlock_tuned(self):
        unit = configparser.ConfigParser(strict=False)
        unit.optionxform = str
        unit.read(KIT_FILES / 'etc/systemd/system/macbook-tb-aspm.service')
        self.assertNotIn('Install', unit.sections(), 'must stay static; only TuneD starts it')
        after = unit['Unit'].get('After', '')
        for blocked in ('multi-user.target', 'macbook-usbc-runtime.service', 'tuned.service'):
            self.assertNotIn(blocked, after)
        self.assertIn('disable', unit['Service']['ExecStopPost'])   # after the watch loop exits
        self.assertIn('watch', unit['Service']['ExecStart'])
        self.assertEqual(unit['Service']['Type'], 'simple')

    def test_rescan_retry_reapplies_l1_only_when_service_active(self):
        helper = (KIT_FILES / 'usr/local/sbin/macbook-thunderbolt-remove-rescan').read_text()
        retry = helper[helper.index('  retry)'):]
        self.assertIn('systemctl -q is-active macbook-tb-aspm.service', retry)
        self.assertIn('/usr/local/sbin/macbook-tb-aspm enable', retry)
        installer = (ROOT / 'tools/install-power-thermals.sh').read_text()
        self.assertIn('/usr/local/sbin/macbook-thunderbolt-remove-rescan', installer)

    def test_installers_do_not_boot_enable_tb_aspm(self):
        for rel in ('rebuild-kit/install-files.sh', 'tools/install-power-thermals.sh'):
            text = (ROOT / rel).read_text()
            for line in text.splitlines():
                if 'systemctl enable' in line:
                    self.assertNotIn('macbook-tb-aspm', line, f'{rel}: {line}')
            self.assertIn('systemctl disable macbook-tb-aspm.service', text)
            # TuneD must record 'stopped' as the rollback baseline.
            self.assertIn('systemctl stop macbook-tb-aspm.service', text)
        power = (ROOT / 'tools/install-power-thermals.sh').read_text()
        # TuneD rollback on shutdown restores its recorded state, so the order must be:
        # stop TuneD -> stop macbook-tb-aspm -> start TuneD.
        stop_tuned = power.index('systemctl stop tuned-ppd.service tuned.service')
        stop_unit = power.index('systemctl stop macbook-tb-aspm.service', stop_tuned)
        start_tuned = power.index('systemctl start tuned.service')
        self.assertLess(stop_tuned, stop_unit)
        self.assertLess(stop_unit, start_tuned)
        self.assertNotIn('systemctl restart tuned.service', power)
        self.assertIn('udevadm control --reload', (ROOT / 'rebuild-kit/install-files.sh').read_text())


if __name__ == '__main__':
    unittest.main()
