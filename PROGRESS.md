# Current status

Last updated **2026-12-07**: Fedora 45 (45.20261205.0 / 7.3.6-300.fc45) booted and accepted on hardware. This describes the reference machine, not a support
guarantee for other MacBooks. Start with the [project overview](README.md) or
[installation guide](docs/CLEAN-INSTALL.md).

## Installed and verified

| Component | Reference state |
|---|---|
| OS / kernel | **Fedora Silverblue 45.20261207.0 / 7.3.8-300.fc45**, GNOME 51.1 |
| Fallback | Pinned F44 44.20261205.0 / 7.2.15 (`82b8ac130bcc`) |
| Touch Bar packages | **0.1.20261207-2.fc45** (adds the unused `macbook_tb_rtd3`; blocks kernels ≥ 7.4) |
| Audio packages | **0.1.20261205-2.fc45** (7.2.x + 7.3.x trees; 7.3 in use; blocks kernels ≥ 7.4) |
| Configuration | [Rebuild kit](rebuild-kit/README.md): sleep hooks, Wi-Fi NVRAM, USB-C, Power Saver profile, fan floor |
| Wi-Fi firmware lookup | `firmware_class.path=/etc/firmware/macbook-wifi` |
| Power Saver | `macbook-powersave`: RAPL 8/15 W, CPU 55%, iGPU 650 MHz, internal TB L1 (60 s watch), Touch Bar 60 s |
| Supported versions | [Support matrix](README.md#supported-fedora-and-kernel-versions) |

- Booted audit on F45: **0 failures**. Attended acceptance on 2026-12-05 passed
  speakers, microphone, Touch Bar, deep S3 (battery, Power Saver) and USB-C
  hotplug on both sides with L1 on.

## Wi-Fi firmware roaming — 2026-12-18

Privileged verification found `brcmfmac` **already running with `roamoff=1`**;
the staged next-boot deployment also already retained `brcmfmac.roamoff=1`.
The earlier inference from its absence in the running `/proc/cmdline` was wrong.
No BSSID pin. Added an `/etc/modprobe.d` fallback to the checksummed rebuild kit,
plus pre-upgrade and audit guards for persistence across updates and reloads.
The fallback is now installed and matches the kit; effective modprobe options,
live `roamoff=1`, and the staged boot argument were verified after approval.
Reboot verification remains pending.
This disables firmware-initiated roaming, not all reconnects/AP selection.
[Scope, verified state, update checks and rollback](wifi/ROAMING.md).

## Wi-Fi on charger power — 2026-12-18

Installed an event-driven policy: Wi-Fi power saving is **off on external power**
and **on on battery**, applied at boot, charger changes and Wi-Fi reconnects.
Verified service success and `Power save: off` with external power online.
No access-point pin or roaming change. Charging-related status-icon disruption
was reported but not explained by the low-rate capture; this is a workaround,
not a proven root-cause fix. The user still reports icon/signal fluctuations
with power saving verified off; supplicant still reports a pending scan.
Unplug/replug and reboot acceptance remain pending.
[Files, evidence, install and rollback](wifi/ac-powersave/README.md).

## Bluetooth — 2026-12-07

LE mice failed because the Wi-Fi firmware's coexistence mode starved Bluetooth on 2.4 GHz;
`btc_mode=3`, re-applied on every Wi-Fi start, fixes it (Logitech M720 validated). No Apple
firmware patch exists for this chip. [Details](docs/BLUETOOTH.md).

## Power Saver audit — 2026-12-07

Warm in Power Saver: root-port TB L1 had been lost (package 5.8 W, stuck at PC3); restored
to 2.6–3.2 W. `macbook-tb-aspm` now re-checks L1 every 60 s. Powering idle Alpine Ridge
chips off saved ~0.4 W but broke cold-booted controllers, so it is not enabled
([details](docs/THUNDERBOLT-POWER.md)). Touch Bar 0.1.20261207 booted; audit 0 failures.
Updates: `tools/upgrade.sh` staged 45.20261207.0 / 7.3.8, unpinned kernel-devel and installed Release 2
drivers whose `-common` packages block unreviewed 7.4 kernels; booted audit 0 failures
([updating](docs/UPDATES.md)). Video: H.264 via VA-API instead of AV1 in software (10.0 → 8.4 W).

## External display after sleep — 2026-12-06

DP alt-mode loss after resume fixed (validated). Closed-lid wake loop traced to the SMC
waking S3 on AC (lid, keyboard, Wi-Fi, battery ruled out); avoided by locking instead of
suspending on AC. [Details](docs/SLEEP.md#usb-c-display-and-the-closed-lid-wake-loop-dec-2026).

## Pending update — 2026-12-05

The only available update was Microsoft Edge 157 → 158. Edge had been layered
as a local RPM, which rpm-ostree never upgrades from the repo. It is now
repo-tracked (`rpm-ostree uninstall microsoft-edge-stable --install microsoft-edge-stable`),
so future Edge updates arrive with normal upgrades. Staged: base, kernel and drivers
unchanged; staged audit **0 failures**. Awaiting the user's reboot.
**`/boot`:** the four obsolete pinned recovery deployments (44.20261031.0 ×3, 44.1.7)
were unpinned and removed with `ostree admin undeploy`, raising free space from 320 MB
to 1,307 MB. Remaining: the staged Edge update, the booted F45 and the pinned F44
44.20261205.0 / 7.2.15 fallback (`82b8ac130bcc`).
([maintenance](docs/KNOWN-ISSUES.md#installation-and-maintenance-traps)).

## Fedora 45 booted — 2026-12-05

Running 45.20261205.0 / kernel 7.3.6-300.fc45, GNOME 51.1. Booted audit:
**0 failures**. Audio (Apple path, hda-7.3 tree), Touch Bar, Wi-Fi, Thunderbolt and
the LG extension all came up. The fan floor needed a port for 7.3's `applesmc`
hwmon ABI. The F44 7.2.15 deployment is pinned as fallback.
**Attended acceptance passed:** speakers, microphone, Touch Bar, deep S3 on battery
in Power Saver, and USB-C hotplug on both sides with L1 on.
[Results](docs/FEDORA-45.md#attended-acceptance-2026-12-05--passed).

## Device-preparation audit — 2026-12-05

Full root audit: **0 failures**, in both Balanced and Power Saver. Per-area results:

- **Audio:** Apple path engaged at boot; resume re-init ran at the 12:59 resume;
  controller reaches D3hot when idle. Speaker/mic sound check still needs you
  at the machine.
- **Touch Bar:** boot guard `skip_acpi_power=1`; SOCW(1) wake OK; Touch Bar mode
  re-sent after resume. The second HID device is the T1's display interface.
  **Fixed:** Power Saver's 60 s timeout was lost after each re-enumeration.
- **Power:** Power Saver and Balanced both apply and restore correctly,
  including Thunderbolt L1 and the Touch Bar timeout.
  **Mitigated:** one Thunderbolt tree missing after a 19.5-minute sleep with L1;
  L1 is now cleared before sleep.
  **Monitoring added:** the SMC reported 0 RPM for about 20 minutes after the
  12:59 resume, then recovered.
  [Findings](docs/POWER-THERMALS.md#audit-findings-2026-12-05).
- **Fedora 45 packages:** carry the boot guard, early-load and depmod files.
  The rebase `--check` passes.

## Fedora 45 preparation — 2026-12-05

- F45 (45.20261205.0) ships kernel 7.3.6-300, GNOME 51.1, Python 3.15 and TuneD 2.29.
  [Readiness](docs/FEDORA-45.md).
- Audio **0.1.20261205**: adds a Linux 7.3.6 HDA tree (kernel.org tarball;
  signed checksum verified) and ports the Apple jack-table helpers to 7.3's
  linked list. The 7.2 path compiles to identical code. Built and
  akmods-tested for 7.2.15, 7.3.6-200.fc44 and 7.3.6-300.fc45.
- Touch Bar 0.1.20261110 rebuilt as fc45; compiles on 7.3.6. fc45 RPMs are in
  `rebuild-kit/rpms-fc45/`.
- LG extension declares GNOME 51 after an API review against gnome-shell 51.1.
  TuneD 2.29 defaults are unchanged. All 59 tests pass on Python 3.15/GJS 1.90.
- `tools/rebase-fedora45.sh` (`--check` passes) stages the rebase without
  rebooting. `tools/audit.sh` now reads driver versions and dist from the deployment.
- **Pending:** stage and audit the rebase, then attended F45 acceptance; 7.3
  audio has not run on hardware.

## OS upgrade with kernel hold — 2026-12-05

- Fedora moved to kernel 7.3.6, which the audio package refuses to build for.
  Upgraded everything else to **44.20261205.0** and overrode the kernel to
  **7.2.15**. That release has no HDA/sound changes since 7.2.13, and none in
  this Mac's other drivers. [Procedure and rationale](docs/KERNEL-HOLD.md).
- akmods rebuilt both drivers for 7.2.15. The Apple codec and SOCW `.text` are
  byte-identical to the 7.2.13 builds, and the BCM43602 firmware is unchanged.
  The staged audit reported **0 failures**; `tools/audit.sh` now detects the
  deployment's kernel.
- During the upgrade a 5-second S3 left USB-C absent. This is the existing
  [short-sleep limitation](docs/KNOWN-ISSUES.md#usb-cthunderbolt-after-a-short-sleep),
  not L1. Fixed two L1 gaps it exposed: an absent tree no longer errors, and
  leaving Power Saver now clears L1 on the root ports. A rescan retry also
  re-applies L1 now.
- Rebooted: post-boot audit **0 failures**. All four Apple modules loaded from the
  7.2.15 builds and match the audited code. TuneD started the TB L1 service at
  boot (no ordering deadlock); all 6 links and both root ports have L1.
  Thunderbolt (14 functions), Wi-Fi and the LG UltraFine USB devices enumerated.
  The LG hub's port-2 enumeration errors and the Bluetooth baud-rate/ALS probe
  messages also appear in earlier boots.
- **Pending (attended):** speakers at low PipeWire volume, Touch Bar keys/Fn/idle,
  Wi-Fi 5 GHz, one deep S3, USB-C hotplug in Power Saver.

## Power Saver and thermals — 2026-12-04

- Stock Power Saver mostly did nothing here: no platform profile, RAPL left at
  100/125 W, AMD-only panel setting, thermald idle. Installed a `macbook-powersave`
  TuneD profile, internal-only Thunderbolt L1 and an SMC fan floor.
  [Details](docs/POWER-THERMALS.md).
- Audit 0 failures; 48 hardware-free tests pass. Within a minute, CPU 57.8 → 51.5 °C,
  PCH 52 → 45 °C, TB ~50 → 45 °C and bottom case 40 → 38.5 °C.
- **Pending:** attended S3 and USB-C hotplug with L1 enabled.
- Follow-up: Thunderbolt L1 is now tied to Power Saver only. The audit checks both
  states; repeated switches confirmed L1 on/off and caps applied/restored.

## Next checks

1. Validate headphone output, Bluetooth audio and docks. (Bluetooth LE mouse: working, 2026-12-07.)
2. Re-test the camera (GNOME Camera crashed on F44) and 5 GHz Wi-Fi on F45. The
   home 5 GHz network is WPA3-only, which this firmware cannot join.
3. Monitor occasional early S3 wakes, trackpad phantom clicks, short-sleep USB-C
   loss and any `macbook-fan-floor` "raised floor ignored" warning.
4. **Before a kernel 7.4+ update:** add and review an `hda-7.4` tree for audio, or
   hold the kernel. The current package refuses 7.4+.

## Recent changes

- Touch Bar 0.1.20261110 adds T1 idle blanking via MODE_OFF. The default timeout
  remains **300 seconds**; sleep/wake policy and the ACPI freeze guard are unchanged.
- Composition also refreshed Ghostty, erlang-srpm-macros, redhat-rpm-config and
  kernel-headers. The running kernel and kernel-devel remain 7.2.13; audio was
  unchanged. Published delta: [package diff](packaging/logs/touchbar-0.1.20261110-package-diff.log).

History is in the [timeline](docs/TIMELINE.md) and
[archived progress snapshot](docs/archive/PROGRESS-snapshot-2026-11-10.md).
