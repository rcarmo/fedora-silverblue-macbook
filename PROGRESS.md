# Current status

Last updated **2026-12-05**: Fedora 45 (45.20261205.0 / 7.3.6-300.fc45) booted and accepted on hardware. This describes the reference machine, not a support
guarantee for other MacBooks. Start with the [project overview](README.md) or
[installation guide](docs/CLEAN-INSTALL.md).

## Installed and verified

| Component | Reference state |
|---|---|
| OS / kernel | **44.20261205.0 / 7.2.15** (kernel override; [hold](docs/KERNEL-HOLD.md)); previous 44.20261031.0 / 7.2.13 kept as rollback |
| Booted deployment | `82b8ac130bcc` (staged and post-boot audits: 0 failures) |
| Touch Bar packages | **0.1.20261110-1** |
| Audio packages | **0.1.20261101-1**; build restricted to 7.2.x |
| Configuration | [Rebuild kit](rebuild-kit/README.md); current working S3 hooks unchanged |
| Wi-Fi firmware lookup | `firmware_class.path=/etc/firmware/macbook-wifi` |
| ASPM | Internal TB L1 **only in Power Saver** (TuneD starts/stops `macbook-tb-aspm.service`); firmware default otherwise |

- Post-boot consistency audit: **0 failures**, including loaded-module fingerprints.
- User-confirmed Touch Bar idle blanking, input restore, keys and Fn switching.
- Attended deep S3 passed at 18:40:53–18:42:34; all devices reported working
  afterward. Thunderbolt returned on its first rescan; Wi-Fi and T1 recovery succeeded.
- A short awake-power trial measured **12.18 → 10.48 → 11.90 W**
  (baseline → L1 → restored). Preliminary saving: **~1.6 W / 13%**.
  This did **not** test hotplug or S3 with L1 enabled. See [ASPM results](docs/ASPM-RESULTS.md).

Local evidence: `tools/logs/audit-post-reboot-20261110.log`,
`tools/logs/s3-post-update-20261110.log`, `tools/logs/aspm-short-trial-20261110/`.
These raw logs are excluded from the public export; the guides reproduce the findings.

## Display follow-up — 2026-11-14

- LG UltraFine 22-inch (4096×2304; USB Controls `043e:9a40`) was detected and
  enabled but blank. Writing 50% brightness over USB HID, with confirmed readback,
  was followed by user-confirmed working image. Previous readback was ~78%, not
  zero; the precise blank-panel cause is not established.
- Added a narrowly scoped, user-accessible brightness CLI/GTK4 slider and launcher
  to the rebuild kit; no automatic brightness reset, sleep changes or keybindings.
  Unprivileged get/set-50 readback and slider startup passed; only the brightness
  interface received the active-seat ACL.
  [Installation, protocol and limitations](docs/LG-BRIGHTNESS.md).
- Added a GNOME Shell 50 Quick Settings LG slider using the same backend. Installed
  and queued for the desktop user without changing other enabled extensions;
  first load needs logout/login on Wayland. GJS controller/process and packaging
  tests pass; live panel/gesture, disable/re-enable and hotplug acceptance remain
  pending. The LG was no longer connected at the final backend check.
- Kuycon P20 charged the laptop but was not detected during the captured checks;
  its failure remains unresolved. This does not validate general display support.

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

1. Attended on 44.20261205.0 / 7.2.15: speakers at low PipeWire volume, Touch Bar,
   Wi-Fi 2.4/5 GHz, one deep S3.
2. In Power Saver: right/left USB-C hotplug with Thunderbolt L1 enabled; watch
   for AER/PCIe errors, the next resumes' `thunderbolt-remove-rescan` outcomes,
   and any `macbook-fan-floor` 0 RPM warning.
3. Rebase to Fedora 45 (`tools/rebase-fedora45.sh`), then attended acceptance,
   speakers first. [Checklist](docs/FEDORA-45.md#attended-acceptance-on-f45).
2. Validate headphone output, Bluetooth pairing, left-side USB-C and docks.
3. Monitor occasional early S3 wakes and trackpad phantom clicks.
4. **Before a kernel 7.3+ update:** port/test the audio package or remove it;
   do not assume the existing source will build.

## Recent changes

- Touch Bar 0.1.20261110 adds T1 idle blanking via MODE_OFF. The default timeout
  remains **300 seconds**; sleep/wake policy and the ACPI freeze guard are unchanged.
- Composition also refreshed Ghostty, erlang-srpm-macros, redhat-rpm-config and
  kernel-headers. The running kernel and kernel-devel remain 7.2.13; audio was
  unchanged. Published delta: [package diff](packaging/logs/touchbar-0.1.20261110-package-diff.log).

History is in the [timeline](docs/TIMELINE.md) and
[archived progress snapshot](docs/archive/PROGRESS-snapshot-2026-11-10.md).
