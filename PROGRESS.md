# Current status

Last verified **2026-11-10**. This describes the reference machine, not a support
guarantee for other MacBooks. Start with the [project overview](README.md) or
[installation guide](docs/CLEAN-INSTALL.md).

## Installed and verified

| Component | Reference state |
|---|---|
| OS / kernel | Fedora Silverblue 44.20261031.0 / 7.2.13-200.fc44 |
| Booted deployment | `1257270345a8` |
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

1. In Power Saver: attended S3 (`tools/run-s3-test.sh`) and right/left USB-C
   hotplug with Thunderbolt L1 enabled; watch for AER/PCIe errors.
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
