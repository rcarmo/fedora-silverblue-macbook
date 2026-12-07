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
| `/etc/tuned/profiles/macbook-powersave/tuned.conf` | Includes `powersave`; adds `max_perf_pct=55`, RAPL **PL1 8 W / PL2 15 W** (10 W until 2026-12-07), iGPU max **650 MHz**, HDA timeout 5 s, and starts `macbook-tb-aspm.service` and `macbook-touchbar-idle.service` |
| `/usr/local/sbin/macbook-tb-aspm` + `macbook-tb-aspm.service` | Sets LnkCtl L1 on the **six internal** Alpine Ridge links only; masked RMW with readback. Static unit (not boot-enabled): **only the Power Saver profile starts it**. Since 2026-12-07 it runs `watch`: it re-checks every 60 s and restores L1 if it was cleared (logged as a warning) |
| `macbook-sleep-hook` | Pre: clears TB L1, including root ports, before the Thunderbolt trees are removed. Post: re-applies it after the rescan. Power Saver only |
| `/usr/local/sbin/macbook-touchbar-idle` + `macbook-touchbar-idle.service` + `71-macbook-touchbar-idle.rules` | 60 s Touch Bar idle timeout in Power Saver. A udev rule re-applies it when the T1 re-enumerates, which happens on every resume |
| `/usr/local/sbin/macbook-fan-floor` + `macbook-fan-floor.service` | Raises SMC `fan*_min` in steps from skin/fin/CPU sensors (all modes) |

The TuneD overrides all use built-in plugins (`[cpu]`, `[audio]`, `[sysfs]`,
`[service]`). Switching to Balanced or Performance restores the previous values
automatically and stops `macbook-tb-aspm.service`. Its `ExecStop` returns all
twelve functions to the firmware default (L1 off).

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

The installer verifies kit hashes and backs up existing files to
`/var/lib/macbook-power-thermals-*`. It enables the fan floor and leaves
`macbook-tb-aspm.service` static. It stops TuneD, then the L1 service, then
starts TuneD again. That order matters: TuneD records each service's state when
it applies a profile, and restores that state when you leave it. A recorded
"running" baseline would keep L1 on in Balanced. If Power Saver was active, the
installer re-selects it. A fresh `rebuild-kit/install-files.sh` run installs the
same files and leaves the L1 unit disabled and stopped.

Check:

```bash
tuned-adm active                                # macbook-powersave while Power Saver is selected
systemctl is-active macbook-tb-aspm             # active only in Power Saver
pkexec /usr/local/sbin/macbook-tb-aspm status   # L1 True/True only in Power Saver
/usr/local/sbin/macbook-fan-floor status
```

Undo:

- Keep Power Saver's CPU/GPU caps but never use L1: `sudo systemctl mask --now macbook-tb-aspm`.
  TuneD then logs a failed start and leaves the links at firmware default.
- Remove everything: `sudo systemctl disable --now macbook-fan-floor` and
  `sudo systemctl mask --now macbook-tb-aspm`. Then restore `/etc/tuned/ppd.conf`
  from the receipt backup and restart `tuned tuned-ppd`.

Do not start `macbook-tb-aspm` by hand in Balanced. If TuneD later applies
Power Saver while it is running, it records "running" as the baseline, and L1
would stay on after you leave Power Saver. To recover, run the installer again.

## L1 lost overnight (2026-12-07)

The machine felt warm in Power Saver. L1 had silently dropped off both **root-port** links
after a resume, while the internal links kept it. As a result, the CPU package never went deeper than
PC3: package **5.8 W**, battery ~15 W. After re-applying L1, the package used **2.6–3.2 W**
and reached PC6/PC7 16–21% of the time. The cause is unknown (not TuneD, the sleep hook, a rescan or
kernel ASPM, which is FADT-disabled), so the unit now runs a 60-second watch
that restores L1 and logs `watch: L1 had been cleared on ...`.

Remaining limits: the panel has no PSR (the display engine reaches DC5, not DC6), so
PC8+ is out of reach with the screen on. FBC is off because GNOME 51 scans out 10-bit `XR30`,
which Skylake FBC cannot compress; a `<maxbpc>8</maxbpc>` monitor setting did not change it.

**Video:** YouTube serves AV1, which Skylake cannot decode in hardware: software decode pinned
the CPU at the 10 W cap (94% busy). With `media.av1.enabled=false` and
`media.mediasource.vp9.enabled=false` in the browser's `user.js` (VA-API already enabled),
YouTube serves H.264, decoded by the GPU via `iHD`: the decoder went from 131% to ~5–10% CPU
and the package from 10.0 W to 8.4 W (windowed; fullscreen lets Mutter scan the video out directly).
Powering the idle Alpine Ridge chips off saves another ~0.4 W but is
[not safe yet](THUNDERBOLT-POWER.md).

## Are tighter CPU caps worth it? (2026-12-07)

No. Interleaved battery sweep, same 4-thread job, machine otherwise idle:

| Cap | Time | Battery energy | Max temp |
|---|---:|---:|---:|
| **55% / PL1 10 W** (profile until 2026-12-07) | 31–32 s | 428–446 J | 46–50 °C |
| 70% / PL1 10 W | 32 s | 444–479 J | 48 °C |
| 45% / PL1 10 W | 37–38 s | 498 J (+12%) | 48 °C |
| 35% / PL1 10 W | 48 s | 592 J (+35%) | 45–47 °C |
| 55% / PL1 7 W | 32 s | 443 J | 50 °C |

With EPP `power` a CPU-only load settles near 6 W, so neither 55% nor PL1 binds. Lower caps
keep the rest of the system (~8 W) on longer and cost battery for 1–3 °C. PL1 only matters for
combined CPU+GPU loads; the one seen (AV1 software decode at 10 W) was fixed at the source.
The profile's PL1 was then lowered to **8 W** by choice, for a cooler chassis during long
CPU+GPU work; it costs speed there, not battery.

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

All power savings are limited to Power Saver; only cooling runs all the time:

| Part | Active when |
|---|---|
| `macbook-powersave` caps (CPU 55%, RAPL 8/15 W, iGPU 650 MHz, HDA 5 s, Touch Bar 60 s) | **Only** in GNOME Power Saver; TuneD restores defaults on switch |
| Internal TB ASPM L1 (`macbook-tb-aspm.service`) | **Only** in Power Saver: started by the profile, stopped (L1 off) on switch, re-applied after resume only while active |
| Fan floor (`macbook-fan-floor.service`) | All power modes (cooling, not a power saving) |
| USB-C root-hub hotplug workaround | All power modes (unchanged) |

In **Balanced and Performance**, the Thunderbolt links are exactly as firmware
left them (L1 off), as before this change. Thunderbolt and USB-C behave as they
did originally.

In **Power Saver**, L1 is set only on the internal links; external ports and
attached devices are never written. Links leave L1 automatically on traffic, so
bandwidth is unaffected; wake-up adds at most microseconds of latency. Sustained
heavy Thunderbolt work (high-resolution external displays, fast storage) can be
slower because the package and iGPU are capped. S3 and USB-C hotplug with L1 were
validated on Fedora 45 (2026-12-05). If USB-C detection or resume misbehaves in
Power Saver, switch to Balanced, or block L1 permanently:

```bash
sudo systemctl mask --now macbook-tb-aspm
```

Verified on 2026-12-04: Power Saver → Balanced → Performance → Power Saver →
Balanced → Power Saver. In Power Saver, all six links were L1 and caps were
active. In the other modes, the service was inactive, L1 was off and RAPL/iGPU
were back at 100 W / 1050 MHz. The audit passed in both states; no AER/PCIe
errors were logged.

## Audit findings (2026-12-05)

- **Touch Bar timeout lost after resume (fixed).** The T1 re-enumerates on
  every resume, and TuneD's per-device `[sysfs]` write only reached the old
  device, so Power Saver ran at the 300 s default. The module parameter is
  read-only, so the 60 s value now comes from a static service (started and
  stopped by the profile) plus a udev `bind` rule. Values the user set
  (for example `-2`) are left alone.
- **One unexpected Thunderbolt failure with L1 (mitigated).** Across 166
  recorded resumes, before L1 the trees never failed to return after sleeps
  of 1–60 minutes (0/29). The first such sleep with L1 enabled (19.5 min)
  left the right-side tree absent. Sleeps under one minute fail about 74% of
  the time either way. The root ports keep their L1 bit through S3, and Linux
  restores it before the TB links retrain, so the sleep hook now clears L1
  before suspend and re-applies it after the rescan. Watch the next few
  resumes in Power Saver.
- **Fans reported 0 RPM (monitoring added).** After the 12:59 resume, the SMC
  reported 0 RPM input *and* target on both fans for about 20 minutes, even
  with the floor at 3600/3900. It then returned to normal without changes on
  our side. A manual 2500 RPM test and the floor were tracked exactly
  afterwards. The cause is unknown; whether the fans were physically stopped
  is unconfirmed. `macbook-fan-floor` now logs measured RPM and warns after
  60 s of 0 RPM with a floor set; the audit flags it too.
- **Fans at 0 RPM after boot/resume.** Seen again after the F45 attended S3
  (cool machine, stock floor). At the stock floor this looks like normal SMC
  idle; the warning now fires only when a raised floor is ignored for 60 s.
  The same pattern recurred after the F45
  cold boot: both fans at 0 RPM, SMC target 0, automatic mode, CPU at 68–70 °C,
  battery Full on AC. Fans started on their own within about 2 minutes, after
  which the floor was followed exactly. This morning's episode ended right after
  the battery switched from full to charging. The trigger is unknown; during the
  window, minimum-speed writes are not honoured.
- **Linux 7.3 `applesmc`:** attributes moved to `applesmc.768/hwmon/hwmonN/`
  (`fanN_target`, `pwmN_enable` 1 = manual, 2 = automatic). `macbook-fan-floor`
  and `tools/audit.sh` handle both layouts.
- **Stock fan curve.** With the floor stopped, the SMC held minimum RPM with
  the CPU at 77–84 °C (`coretemp` agreed). That is Apple's default curve and
  the reason for the floor.
- **TuneD on Silverblue (upstream).** Every profile switch runs
  `bootc loader-entries`, which takes 10–40 s and logs harmless `chcon` SELinux
  denials. `tuned-ppd` can then time out on D-Bus (`NoReply`); the profile
  still settles. Not caused by this setup.

## Sleep with L1

- **Long S3 (2026-12-05, ~9 h, Power Saver):** Thunderbolt returned on the first
  rescan; the sleep hook re-applied L1 (`changed=10 already=2`; Linux restores the
  root ports' saved L1 bit itself). No AER/PCIe errors.
- **19.5 min S3 (2026-12-05, Power Saver):** right-side tree not back. This led to clearing L1 before sleep (see audit findings).
- **Short S3:** the Thunderbolt trees may not return until a later, longer
  sleep. This [pre-dates L1](KNOWN-ISSUES.md#usb-cthunderbolt-after-a-short-sleep).
  With the tree absent, `macbook-tb-aspm enable` is a logged no-op. The rescan
  helper re-applies L1 if the tree returns on a retry attempt. Leaving Power
  Saver still clears L1 on the two root ports.

## Not yet validated

- **USB-C hotplug with L1 enabled** (Power Saver only). Plug/unplug the right and
  left ports in Power Saver, and run another attended `tools/run-s3-test.sh`.
- Longer-term AER/PCIe error monitoring:
  `journalctl -k --grep='AER:|PCIe Bus Error|thunderbolt|xhci'`.
- The 8 W PL1 cap noticeably slows sustained CPU+GPU work in Power Saver.
  Use Balanced for builds and video calls.
