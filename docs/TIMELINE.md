# Milestones

[Documentation index](README.md) · [Current status](../PROGRESS.md)

This is history, not an ordered installation procedure. Detailed hypotheses,
failed tests and deployment hashes remain in the [archive](README.md).

## 2026-10-31 — baseline drivers

Audited the stock system and moved to Silverblue 44.20261031.0 / kernel 7.2.13.
Built and packaged the T1 Touch Bar and Apple CS8409 drivers from pinned sources.
Touch Bar, speakers and backlights worked; the microphone was quiet and camera
worked in a browser. Original recovery deployments were retained.

## 2026-11-01 — Wi-Fi and suspend

- Corrected BCM43602 board NVRAM restored 5 GHz. The first attempt lost Wi-Fi
  because `brcmfmac-wcc` was missing from initramfs; the corrected build included it.
- Stock-image tests also failed suspend, ruling out the custom drivers as the
  sole cause. s2idle attempts hung or resumed with dead devices.
- NVMe D3cold prevention, Thunderbolt remove/rescan and Wi-Fi unbind/rebind
  established a working deep-S3 path.
- T1 SOCW sleep/wake messaging and Touch Bar cache invalidation restored the bar.
  CS8409 `.probe`/resume reinitialisation restored audio.
- Disabling LID0 wake only on lid-open entry fixed the reproducible ~3-second
  lid-open wake. The resulting configuration became the rebuild kit.

## 2026-11-02 — overnight observation and publication

An overnight record held roughly 17 h 49 min in S3, with estimated draw ~0.45 W
conditional on unplug timing. A closed-lid early wake recovered by re-suspending;
that minor issue remains unresolved. Idle suspend was restored to 15 minutes on
AC and battery. A sanitised public repository was published.

## 2026-11-10 — idle blanking and an ASPM trial

- Ported the T1 MODE_OFF idle fix from mikeypdev's Arch follow-up, which itself
  uses this project's earlier Fedora recipe.
- Built Touch Bar 0.1.20261110-1; staged and post-boot audits passed with 0 failures.
  User confirmed blanking/input/keys/Fn; attended normal deep S3 also passed.
- Six internal TB links supported L1 but had it disabled. Linux logged the FADT
  ASPM restriction; NVMe and Wi-Fi already had L1 enabled.
- A short reversible trial measured **12.18 → 10.48 → 11.90 W**, suggesting
  ~1.6 W less awake draw. Original settings were restored and verified.
  Hotplug, longer stability and S3 with L1 enabled remain unvalidated.

See the [Touch Bar note](T1-IDLE-AND-ASPM.md), [ASPM results](ASPM-RESULTS.md)
and [archived progress snapshot](archive/PROGRESS-snapshot-2026-11-10.md).

## 2026-12-04 — Power Saver that works on this Mac

Stock Power Saver mostly did nothing here: no platform profile, RAPL at
100/125 W, AMD-only panel setting. Added a `macbook-powersave` TuneD profile
(RAPL 10/15 W, CPU/iGPU caps), internal-only Thunderbolt L1 (Power Saver only)
and an SMC fan floor. CPU went 57.8 → 51.5 °C and the bottom case 40 → 38.5 °C.
[Details](POWER-THERMALS.md).

## 2026-12-05 — OS upgrade with kernel hold

Fedora 44 moved to kernel 7.3.6, which the audio package rejects. Upgraded to
44.20261205.0 with the kernel overridden to 7.2.15. Both drivers rebuilt with
identical code, and the staged audit passed. [Kernel hold](KERNEL-HOLD.md).

## 2026-12-05 — Fedora 45 preparation

Ported the CS8409 Apple driver to Linux 7.3: the package now ships 7.2 and 7.3
HDA trees. Built fc45 driver RPMs, reviewed GNOME 51 and TuneD 2.29, ran the tests
on Python 3.15, and added a check-first rebase script.
[Readiness](FEDORA-45.md).

## 2026-12-06 — Fedora 45, USB-C display and the AC wake loop

Rebased to Fedora 45 (kernel 7.3.6); hardware acceptance passed. USB-C display loss
after resume is now fixed. The closed-lid wake loop was traced to the SMC waking S3 on AC,
so a closed lid on AC now only locks. The project is now a single public repository.
[Sleep guide](SLEEP.md#usb-c-display-and-the-closed-lid-wake-loop-dec-2026).

## 2026-12-07 — Power Saver audit

Lost root-port Thunderbolt L1 kept the package at PC3 (~3 W extra); a 60-second L1 watch
now restores it. An Alpine Ridge power-off experiment (~0.4 W) is documented but not
enabled. [Power Saver](POWER-THERMALS.md#l1-lost-overnight-2026-12-07) ·
[Thunderbolt power-off](THUNDERBOLT-POWER.md).

## 2026-12-07 — Bluetooth

LE mice failed to pair or dropped out: the Wi-Fi firmware's default coexistence mode starved
Bluetooth on 2.4 GHz. `btc_mode=3` on every Wi-Fi start fixes it. [Bluetooth](BLUETOOTH.md).

## 2026-12-07 — Safe updates

Added `tools/upgrade.sh` and a `kernel-core >= 7.4` conflict in both driver packages (Release 2);
upgraded to 45.20261207.0 / 7.3.8 with it. [Updating](UPDATES.md). A cap sweep showed lower CPU caps
cost battery; the Power Saver PL1 was set to 8 W for a cooler chassis under heavy load.
