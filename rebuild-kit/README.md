# Rebuild kit

[Installation guide](../docs/CLEAN-INSTALL.md) · [Safety rules](../docs/KNOWN-ISSUES.md)

The installable package/configuration set for the reference **MacBookPro13,2**.
Use the installation guide for ordering, compatibility checks, reboot and
verification; this page is an inventory, not a second install procedure.

## Package set

| Driver | Version | Verification |
|---|---|---|
| Touch Bar akmod + common | **0.1.20261110-1** | Idle blank/wake, keys, Fn and attended deep S3 passed |
| Audio akmod + common | **0.1.20261101-1** | Speakers and resume checked; builds only for kernel 7.2.x |

Reference kernel: **7.2.13-200.fc44** (original validation); **7.2.15** staged via
[kernel hold](../docs/KERNEL-HOLD.md). Post-boot consistency audit: **0 failures**.
Other deployments need their own compatibility and hardware checks.

## Contents

`files/etc/...` maps to `/etc/...`; `files/usr/local/...` maps to `/usr/local/...`.
`SHA256SUMS` covers the kit contents, including this README and installer.

| Item | Purpose |
|---|---|
| `rpms/` | Fedora 44 driver akmod/common pairs (installed set); embedded SRPMs provide rebuild inputs |
| `rpms-fc44-audio-7.3/` | Fedora 44 audio 0.1.20261205 pair, for leaving the [kernel hold](../docs/KERNEL-HOLD.md#leaving-the-hold) on F44 |
| `rpms-fc45/` | Fedora 45 pairs: audio 0.1.20261205 (7.2 + 7.3 trees), Touch Bar 0.1.20261110; used by `tools/rebase-fedora45.sh` |
| `files/etc/firmware/macbook-wifi/` | BCM43602 board NVRAM for dual-band Wi-Fi |
| Wi-Fi modprobe/dracut configuration | Include NVRAM and `brcmfmac-wcc` at boot |
| USB-C udev rule + runtime service | Keep Alpine Ridge USB-C hotplug detection working |
| NVMe udev rule | Prevent Apple S3X D3cold no-wake failure |
| LG brightness command, desktop launcher + udev rule | User-controlled UltraFine USB brightness; [scope, optional standalone install](../docs/LG-BRIGHTNESS.md) |
| Sleep configuration + suspend drop-in | Select deep S3 and run the installed helper |
| `files/usr/local/sbin/macbook-sleep-hook` | Wi-Fi, Thunderbolt, wake masks and T1 sleep/wake coordination |
| `files/usr/local/sbin/macbook-thunderbolt-remove-rescan` | Remove TB upstream ports before S3; rescan after resume |
| UPower configuration | Critical battery action: power off, not suspend |
| TuneD `ppd.conf` + `macbook-powersave` profile | Power Saver that actually caps RAPL/CPU/iGPU on this Mac; [details](../docs/POWER-THERMALS.md) |
| `macbook-tb-aspm` + service | ASPM L1 on the six internal Alpine Ridge links; static unit started only by the Power Saver profile (+ post-resume while active) |
| `macbook-fan-floor` + service | Stepped SMC minimum-fan floor; never manual mode; warns if the SMC reports 0 RPM |
| `macbook-touchbar-idle` + service + udev rule | Power Saver Touch Bar 60 s idle timeout that survives T1 re-enumeration |
| `install-files.sh` | Install/label configuration, keep backups, enable USB-C and fan-floor services (TB ASPM stays TuneD-owned) |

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
