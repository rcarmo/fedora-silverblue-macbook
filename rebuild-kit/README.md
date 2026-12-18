# Rebuild kit

[Installation guide](../docs/CLEAN-INSTALL.md) · [Safety rules](../docs/KNOWN-ISSUES.md)

The installable package/configuration set for the reference **MacBookPro13,2**.
Use the installation guide for ordering, compatibility checks, reboot and
verification; this page is an inventory, not a second install procedure.

## Package set

| Driver | Version | Kernels | Verification |
|---|---|---|---|
| Touch Bar akmod + common | **0.1.20261207-2** | builds against installed headers | Touch Bar code unchanged since 0.1.20261110 (hardware-validated on 7.2.13, 7.2.15 and 7.3.6-300.fc45: keys, Fn, idle blank, S3); adds the unused `macbook_tb_rtd3`. Booted and audited on 7.3.6-300.fc45 |
| Audio akmod + common | **0.1.20261205-2** | **7.2.x and 7.3.x** only | Hardware-validated on 7.3.6-300.fc45. On 7.2 its compiled code is identical to 0.1.20261101, validated on 7.2.13/7.2.15 |

Pick the directory for your release: **Fedora 45 → `rpms-fc45/`**, **Fedora 44 → `rpms/`**.
Fedora 44 on a 7.3 kernel is build-validated only. See the
[support matrix](../README.md#supported-fedora-and-kernel-versions). Audio 0.1.20261101
(7.2-only) is kept as source and history in `packaging/`, not in the kit.

## Contents

`files/etc/...` maps to `/etc/...`; `files/usr/local/...` maps to `/usr/local/...`.
`SHA256SUMS` covers the kit contents, including this README and installer.

| Item | Purpose |
|---|---|
| `rpms/` | **Fedora 44** pairs (`.fc44`): audio 0.1.20261205 (7.2 + 7.3 trees), Touch Bar 0.1.20261207 |
| `rpms-fc45/` | **Fedora 45** pairs (`.fc45`): the same versions; also used by `tools/rebase-fedora45.sh` |
| `files/etc/firmware/macbook-wifi/` | BCM43602 board NVRAM for dual-band Wi-Fi |
| Wi-Fi modprobe/dracut configuration | Include NVRAM and `brcmfmac-wcc` at boot; `90-macbook-wifi-roaming.conf` disables firmware roaming without an AP pin ([boot argument and verification](../wifi/ROAMING.md)) |
| USB-C udev rule + runtime service | Keep Alpine Ridge USB-C hotplug detection working |
| NVMe udev rule | Prevent Apple S3X D3cold no-wake failure |
| LG brightness command, desktop launcher + udev rule | User-controlled UltraFine USB brightness; [scope, optional standalone install](../docs/LG-BRIGHTNESS.md) |
| Sleep configuration + suspend drop-in | Select deep S3 and run the installed helper |
| `files/usr/local/sbin/macbook-sleep-hook` | Wi-Fi, Thunderbolt, wake masks and T1 sleep/wake coordination |
| `files/usr/local/sbin/macbook-thunderbolt-remove-rescan` | Remove TB upstream ports before S3; rescan after resume |
| `macbook-wifi-btcoex` + service + NetworkManager dispatcher `50-macbook-wifi-btcoex` | Wi-Fi/Bluetooth coexistence mode 3 on every Wi-Fi start; Bluetooth LE devices need it ([details](../docs/BLUETOOTH.md)) |
| UPower configuration | Critical battery action: power off, not suspend |
| TuneD `ppd.conf` + `macbook-powersave` profile | Power Saver that actually caps RAPL/CPU/iGPU on this Mac; [details](../docs/POWER-THERMALS.md) |
| `macbook-tb-aspm` + service | ASPM L1 on the six internal Alpine Ridge links; static unit started only by the Power Saver profile; re-checks every 60 s |
| `macbook-tb-rtd3` + service + `74-macbook-tb-rtd3.rules` | Experimental Alpine Ridge power-off; installed but **not started by any profile** ([why](../docs/THUNDERBOLT-POWER.md)) |
| `macbook-fan-floor` + service | Stepped SMC minimum-fan floor; never manual mode; warns if the SMC reports 0 RPM |
| `macbook-touchbar-idle` + service + udev rule | Power Saver Touch Bar 60 s idle timeout that survives T1 re-enumeration |
| `macbook-usbc-display-check` + `72-macbook-usbc-display.rules` | USB-C DisplayPort recovery: silent controller re-init ~10 s after resume, and Billboard-triggered re-init + replug notification |
| logind `50-macbook-lid-ac.conf`, dconf `50-macbook-power`, `macbook-lid-unplug` + rule | On AC a closed lid only locks and GNOME does not idle-suspend (the SMC wakes S3 on AC); unplugging with the lid closed suspends |
| `install-files.sh` | Install/label configuration, keep backups, enable USB-C and fan-floor services (TB ASPM stays TuneD-owned), `dconf update`, reload logind |

Verify before installing:

```bash
# From this directory
sha256sum -c SHA256SUMS
```

The installer checks hashes too. It does **not** layer packages, set kernel
arguments or reboot: continue through the [installation guide](../docs/CLEAN-INSTALL.md).
The optional GNOME LG brightness extension is installed separately per user via
`tools/install-lg-brightness-extension.sh`; root installation of this kit only
installs its backend, permission rule and GTK fallback. See the [LG guide](../docs/LG-BRIGHTNESS.md).
Backups/receipt are written to `/var/lib/macbook-rebuild-kit-*`.

**Not included:** TLP tuning, a Wi-Fi watchdog, ASPM on NVMe/Wi-Fi/external
ports, or personal GNOME preferences. Historical sleep phase installers are not required.
