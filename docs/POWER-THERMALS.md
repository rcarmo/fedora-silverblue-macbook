# Power Saver, Thunderbolt ASPM L1 and fan floor

[Documentation index](README.md) · [ASPM results](ASPM-RESULTS.md) · [Known issues](KNOWN-ISSUES.md)

Installed on the reference machine on **2026-12-04**. This addresses a machine that
stayed warm in GNOME **Power Saver**. Its bottom case reached about 40 °C in a 22 °C room.

## Why stock Power Saver was not enough

GNOME Power Saver → `tuned-ppd` → TuneD `powersave`. On MacBookPro13,2 most of
that profile has no effect:

| Stock setting | Effect on this Mac |
|---|---|
| `platform_profile=low-power` | No-op: Apple firmware has no ACPI platform profile |
| `panel_power_savings=3` | No-op: AMD-only (`amdgpu` ABM), not `i915` |
| thermald | Idle: no DPTF tables, no `thermal-conf.xml`, unset passive trips |
| RAPL limits | Left at firmware **100 W PL1 / 125 W PL2** on a 28 W SKU |
| `boost=0`, EPP `power` | Applied, but only trims 3.3 → 2.9 GHz |

Other contributors on the reference machine:

- Both Alpine Ridge chips ran around 50 °C with nothing plugged in. Their six
  internal links had L1 disabled by firmware (FADT), and the USB-C hotplug
  workaround keeps both TB xHCIs in D0.
- The SMC held both fans at their hardware minimum (1250/1350 RPM) up to ~58 °C
  CPU. The aluminium bottom case therefore acted as the heatsink.
- Workload: an idle Flatpak (CutWire Drift) held an active PipeWire stream. That
  stream pinned the HDA controller in D0. Firefox WebRender used ~0.5–0.8 of a core.
  These are user workload, not configuration. Close idle audio apps; the HDA
  controller then reaches D3hot within the profile's 5-second timeout.

## What is installed

| File | Purpose |
|---|---|
| `/etc/tuned/ppd.conf` | Maps PPD `power-saver` → `macbook-powersave` (Balanced/Performance unchanged) |
| `/etc/tuned/profiles/macbook-powersave/tuned.conf` | Includes `powersave`; adds `max_perf_pct=55`, RAPL **PL1 10 W / PL2 15 W**, iGPU max **650 MHz**, HDA timeout 5 s, Touch Bar idle 60 s |
| `/usr/local/sbin/macbook-tb-aspm` + `macbook-tb-aspm.service` | Sets LnkCtl L1 on the **six internal** Alpine Ridge links only; masked RMW with readback |
| `macbook-sleep-hook` (post) | Re-applies TB L1 after the S3 Thunderbolt rescan when the service is active |
| `/usr/local/sbin/macbook-fan-floor` + `macbook-fan-floor.service` | Raises SMC `fan*_min` in steps from skin/fin/CPU sensors |

The TuneD overrides all use built-in plugins (`[cpu]`, `[audio]`, `[sysfs]`).
Switching to Balanced or Performance restores the previous values automatically.

### Thunderbolt L1 scope

`macbook-tb-aspm` walks only root ports `00:1c.4` (`8086:9d14`) and `00:1d.0`
(`8086:9d18`). It touches root → DSL6540 upstream bridge, and JHL6540 internal
downstream ports `00.0` → NHI and `02.0` → xHCI. External hotplug ports `01.0`/`04.0`
and anything behind them are never written, including docks that reuse Alpine Ridge
IDs. NVMe and Wi-Fi are not changed (already L1 from firmware). `ExecStop` disables
L1 again in reverse order. This is narrower than
[mikeypdev's id-list helper](https://github.com/mikeypdev/macbook-t1-suspend/blob/main/hooks/macbook-pcie-aspm-l1),
which reported −2.2 W on the same model.

### Fan floor safety

- `fan*_manual` is **never** written. The SMC keeps full automatic control and can
  always ramp above the floor up to hardware max.
- Floors are clamped between stock minimum and `fan*_max`. A fan someone set to manual is skipped.
- Steps (fan1/fan2 RPM): 1250/1350 → 1850/2000 → 2350/2540 → 2950/3190 → 3600/3900.
- Entry thresholds are skin 36.5/38/39.5/41 °C, fin 46.5/49/52.5/56 °C and CPU
  56/62/68/75 °C. Downward hysteresis is 1.5–4 °C.
- Stock minimums are restored on stop (`ExecStopPost=… reset`).

## Install

```bash
pkexec /usr/bin/bash "$PWD/tools/install-power-thermals.sh"
```

The installer verifies kit hashes, backs up existing files to
`/var/lib/macbook-power-thermals-*` and enables both services. It also restarts
TuneD/tuned-ppd and re-selects Power Saver if it was active. A fresh
`rebuild-kit/install-files.sh` run installs and enables the same files.

Check:

```bash
tuned-adm active                       # macbook-powersave while Power Saver is selected
pkexec /usr/local/sbin/macbook-tb-aspm status
/usr/local/sbin/macbook-fan-floor status
```

Undo: `systemctl disable --now macbook-tb-aspm macbook-fan-floor`. Then restore
`/etc/tuned/ppd.conf` from the receipt backup and restart `tuned tuned-ppd`.

## Measured on the reference machine (2026-12-04, battery, same workload)

| Sensor | Before | ~1 min after |
|---|---:|---:|
| CPU die `TC0F` | 57.8 °C | 51.5 °C |
| PCH `TPCD` | 52.0 °C | 45.0 °C |
| Thunderbolt `TTLD` / `TTRD` | 51.5 / 49.2 °C | 45.8 / 45.0 °C |
| Bottom case `Ts0S` / `Ts1S` | 40.2 / 40.8 °C | 38.2 / 38.8 °C |
| Fans | 1244 / 1359 RPM | 2946 / 3188 RPM |

Battery draw stayed ~15 W during this sample because Firefox was busy (~0.8 core).
This is a temperature result, not an idle-power benchmark. For L1 alone, see
[ASPM results](ASPM-RESULTS.md).

## Thunderbolt in Balanced and Performance

The two halves of this setup are independent:

| Part | Active when |
|---|---|
| `macbook-powersave` caps (CPU 55%, RAPL 10/15 W, iGPU 650 MHz, HDA 5 s, Touch Bar 60 s) | **Only** while GNOME Power Saver is selected; TuneD restores defaults on switch |
| Internal TB ASPM L1 (`macbook-tb-aspm.service`) | **All** power modes, from boot and after resume |
| Fan floor (`macbook-fan-floor.service`) | All power modes |
| USB-C root-hub hotplug workaround | All power modes (unchanged) |

Thunderbolt and USB-C work the same way in every mode. Power Saver does not block
them. Sustained heavy Thunderbolt work (high-resolution external displays, fast
storage) can be slower in Power Saver, because the package and iGPU are capped.

L1 is set only on the internal links; external ports and attached devices are
never written. Links leave L1 automatically on traffic, so bandwidth is
unaffected; wake-up adds at most microseconds of latency. Hotplug and S3 with
L1 are still pending attended validation (below). If USB-C detection or resume
misbehaves, restore firmware defaults in every mode with:

```bash
sudo systemctl disable --now macbook-tb-aspm
```

## Not yet validated

- **S3 with L1 enabled** and USB-C hotplug with L1 enabled. The resume hook
  re-applies L1, but no attended S3 cycle has run yet. Run
  `tools/run-s3-test.sh` and a plug/unplug of the right and left ports before relying on it.
- Longer-term AER/PCIe error monitoring:
  `journalctl -k --grep='AER:|PCIe Bus Error|thunderbolt|xhci'`.
- The 10 W PL1 cap noticeably slows sustained CPU+GPU work in Power Saver.
  Use Balanced for builds and video calls.
