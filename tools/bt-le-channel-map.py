#!/usr/bin/python3
"""Mark Bluetooth LE data channels that overlap a 2.4 GHz Wi-Fi channel as bad (or reset).

  pkexec /usr/bin/python3 tools/bt-le-channel-map.py 2437     # avoid Wi-Fi channel 6 (+-11 MHz)
  pkexec /usr/bin/python3 tools/bt-le-channel-map.py 0        # all 37 data channels usable again

Sends HCI "LE Set Host Channel Classification" (OGF 0x08, OCF 0x0014) to hci0. Tested
2026-12-07 on MacBookPro13,2: it did NOT fix LE disconnects (coexistence btc_mode=3 did);
kept for experiments. Resets when the controller is reset (boot, resume).
"""
import socket, struct, sys


def data_channel_mhz(k):
    return 2404 + 2 * k if k <= 10 else 2428 + 2 * (k - 11)   # data channels skip 2426 (adv ch 38)


def channel_map(wifi_mhz):
    bad = [] if wifi_mhz == 0 else [k for k in range(37) if abs(data_channel_mhz(k) - wifi_mhz) <= 11]
    return bad, sum(1 << k for k in range(37) if k not in bad)


def main(argv):
    if len(argv) != 2 or not argv[1].isdigit():
        print(__doc__); return 2
    bad, mask = channel_map(int(argv[1]))
    s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_RAW, socket.BTPROTO_HCI)
    s.bind((0,))
    # struct hci_filter {u32 type_mask; u32 event_mask[2]; u16 opcode;} (+2 bytes padding): Command Complete only
    s.setsockopt(socket.SOL_HCI, socket.HCI_FILTER, struct.pack('<IIIHxx', 1 << 4, 1 << 0x0e, 0, 0))
    s.send(struct.pack('<BHB', 1, (0x08 << 10) | 0x0014, 5) + mask.to_bytes(5, 'little'))
    s.settimeout(2)
    event = s.recv(64)
    status = event[6] if len(event) > 6 else -1
    print(f'bad LE data channels: {bad or "none"}; map=0x{mask:010x}; status=0x{status:02x}')
    return 0 if status == 0 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
