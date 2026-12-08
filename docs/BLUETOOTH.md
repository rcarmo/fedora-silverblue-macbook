# Bluetooth

[Documentation index](README.md) · [Known issues](KNOWN-ISSUES.md)

**Bluetooth LE mice pair and work since 2026-12-07** (Logitech M720 validated) after one
Wi-Fi firmware setting: the Wi-Fi/Bluetooth coexistence mode `btc_mode=3`.

## Symptom and cause

With Wi-Fi on 2.4 GHz, LE devices appear in Settings but never pair, or pair and then stop moving.
`btmon` showed `LE Create Connection` succeeding, then `Connection Failed to be Established (0x3e)`.
Paired devices dropped with `Connection Timeout (0x08)`, meaning more than 2 s without a single
Bluetooth packet. With Wi-Fi off the M720 paired and delivered 2,567 reports. With the Wi-Fi
firmware's default `btc_mode=5`, the BCM43602 starved the BCM20703A2 Bluetooth radio.

| `btc_mode` | Result (M720, Wi-Fi on 2.4 GHz, −73 dBm) |
|---|---|
| 5 (firmware default; Windows `BTCoexist=Auto` keeps it) | Never pairs |
| 1 | Pairs; frequent disconnects |
| 2 | Disconnects almost at once |
| **3** | **Pairs and works well**; Wi-Fi 10.3 vs 10.6 Mbit/s |

Avoiding Wi-Fi's frequencies (LE host channel classification) did not help.

## Fix (installed by the kit)

`/usr/local/sbin/macbook-wifi-btcoex` sets `btc_mode` through brcmfmac's vendor command
(`iw … vendor recv 0x001018 1`). The firmware forgets it whenever brcmfmac reloads (boot,
every resume), so `/etc/NetworkManager/dispatcher.d/50-macbook-wifi-btcoex` starts
`macbook-wifi-btcoex.service` on every Wi-Fi "up".

```bash
sudo /usr/local/sbin/macbook-wifi-btcoex status   # wlp2s0: btc_mode=3 (wanted 3)
journalctl -t macbook-wifi-btcoex                 # one "btc_mode 5 -> 3" per Wi-Fi start
```

## Things that are not the problem

- **Firmware patch:** the chip runs its ROM (`BCM20703A2 … build 0229`; the kernel looks for
  `brcm/BCM.hcd`). Apple's Boot Camp package for this model (041-88734) contains no patch for
  it: Broadcom's Windows UART driver maps `ACPI\BCM2E7C` to no `.hcd` either.
- **"Failed to set baudrate (-16)":** harmless. ACPI `baud` is 3,000,000 and the link already
  runs at 3 Mbaud, as on Windows.
- **Sleep mode / host wake:** without a host-wake IRQ the driver never enables chip sleep.
