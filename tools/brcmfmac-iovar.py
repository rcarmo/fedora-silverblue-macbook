#!/usr/bin/python3
"""Read or set an integer firmware iovar on the BCM43602 (brcmfmac) Wi-Fi interface.

  pkexec /usr/bin/python3 tools/brcmfmac-iovar.py get btc_mode [btc_flags mpc ...]
  pkexec /usr/bin/python3 tools/brcmfmac-iovar.py set btc_mode 3

Uses brcmfmac's vendor DCMD (iw dev IF vendor recv 0x001018 1 <file>) with GET_VAR (262) /
SET_VAR (263). Runtime only: brcmfmac reloads the firmware on boot and every resume.
Diagnostic tool (docs/BLUETOOTH.md); the installed fix is /usr/local/sbin/macbook-wifi-btcoex.
"""
import importlib.machinery, importlib.util, sys
from pathlib import Path

HELPER = Path(__file__).resolve().parent.parent / 'rebuild-kit/files/usr/local/sbin/macbook-wifi-btcoex'


def helper():
    sys.dont_write_bytecode = True
    loader = importlib.machinery.SourceFileLoader('macbook_wifi_btcoex', str(HELPER))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def main(argv):
    if len(argv) < 3 or argv[1] not in ('get', 'set') or (argv[1] == 'set' and len(argv) != 4):
        print(__doc__); return 2
    h = helper()
    ifname = h.interface()
    if not ifname:
        print('no BCM43602 brcmfmac interface', file=sys.stderr); return 1
    if argv[1] == 'set':
        before = h.get_int(ifname, argv[2])
        h.set_int(ifname, argv[2], int(argv[3], 0))
        print(f'{ifname}: {argv[2]} {before} -> {h.get_int(ifname, argv[2])}')
        return 0
    for name in argv[2:]:
        try:
            print(f'{ifname}: {name} = {h.get_int(ifname, name)}')
        except RuntimeError as error:
            print(f'{ifname}: {name}: {error}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
