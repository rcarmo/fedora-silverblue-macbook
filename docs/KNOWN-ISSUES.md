# Known issues and safety

[Documentation index](README.md) · [Current status](../PROGRESS.md)

Last reviewed **2026-12-05** (Fedora 45, kernel 7.3.6). These observations come from one MacBookPro13,2.
The [front page](../README.md) summarises hardware coverage; this page explains
its limits and the rules that prevent known failures.

## Read before installing or experimenting

| Do not… | Why / safer approach |
|---|---|
| Set `apple_ibridge skip_acpi_power=0` or call `SOCW(1)` at probe | Can hard-freeze T1 Macs. Keep the guard; only the sleep hook sends SOCW messages. |
| Live-unbind/rebind the iBridge/T1 | Can wedge the Touch Bar. Use its existing `idle_timeout` mode-refresh path, not a USB reset experiment. |
| Rebind the HDA controller (`00:1f.3`) or reload `snd_hda_codec_cs8409` after sleep | S3 resets the codec subsystem ID; the Apple path can be lost until reboot. |
| Play audio directly to `hw:0,0` / `plughw:0,0` | No hardware volume protection; potentially very loud. Use PipeWire at low software volume. |
| Treat this audio package as kernel-independent | 0.1.20261101 builds only for **7.2.x**; 0.1.20261205 for **7.2.x/7.3.x** (7.3 hardware-validated on F45). Review a new tree before 7.4+, or [hold the kernel](KERNEL-HOLD.md). |
| Copy blanket PCI/D3cold hooks or force ASPM globally | Device capability alone does not establish safety. The kit's `macbook-tb-aspm` touches only six internal TB links. |

## Working, with caveats

### Sleep and battery

Deep S3 works with the included hooks; the post-update attended test passed.
See the [sleep guide](SLEEP.md) for normal behavior and testing.

- Suspending with the **lid open** disables lid wake for that sleep. Wake with
  keyboard/trackpad or the power button, not lid movement.
- **On AC the SMC wakes S3 after about 4 s**, whatever the OS wake settings. A closed
  lid on AC therefore only locks; on battery it suspends. Shutting down is still the
  safest choice before transport. See [the sleep guide](SLEEP.md#usb-c-display-and-the-closed-lid-wake-loop-dec-2026).
- A lit Touch Bar does not prove the host is awake: the T1 is a separate computer.
- Overnight standby was estimated at ~0.45 W, conditional on unplug timing.
  This supersedes an earlier coarse 35-minute drain estimate; it is not a guarantee.
- The worn reference battery's `capacity` percentage disagrees with other
  readings. Use charge/energy telemetry and UPower; allow margin for gauge jumps.

### Input, audio and camera

- Trackpad phantom clicks / libinput “Touch jump” reports remain unresolved.
  Tap-to-click was disabled for isolation, not established as a fix.
- Internal microphone works. On F45 at 100% capture: speech about −28 dBFS over a
  −60 dBFS floor, with a click as capture opens. Headphone output is untested.
- Camera works in Firefox; GNOME Camera crashes on this installation.
- Touch Bar idle blanking, input restore, keys, Fn switching and post-S3 operation
  are verified with 0.1.20261110 (0.1.20261207 only adds the unused `macbook_tb_rtd3`
  module). [Patch details](T1-IDLE-AND-ASPM.md).
- Thunderbolt L1 on the root ports was once lost overnight (cause unknown, ~2.5 W).
  Power Saver now restores it within 60 s ([details](POWER-THERMALS.md#l1-lost-overnight-2026-12-07)).
- Do not unbind the Alpine Ridge NHI (`05:00.0`/`7b:00.0`) on a cold-booted system:
  the host router stays inaccessible until a reboot ([details](THUNDERBOLT-POWER.md)).

### Networking and external devices

- BCM43602 Wi-Fi works on both bands with NVRAM, but firmware lacks the SAE
  support needed for WPA3-Personal. Do not force capabilities or disable PMF
  as a supposed WPA3 fix.
- Bluetooth LE devices only pair and stay connected with the Wi-Fi coexistence fix
  (`btc_mode=3`, re-applied on every Wi-Fi start). Apple ships no firmware patch for this chip,
  so the missing `BCM.hcd` message is expected ([details](BLUETOOTH.md)).
- After resume, i915 logs a `skl_dpll0_update` / `intel_cdclk.c:982` warning; it has had no visible effect.
- Right/front USB-C has been tested. Left-side ports, docks and general
  Thunderbolt/external-display behavior are not generally validated. A Nov 14
  LG UltraFine image/USB-brightness check succeeded after writing brightness;
  the Kuycon P20 remains unresolved. See [LG brightness](LG-BRIGHTNESS.md) for
  exact scope; this is not a general display support claim.
- Touch ID is unsupported.

## Installation and maintenance traps

- Wi-Fi initramfs generation must include **`brcmfmac-wcc`**. Omitting it caused
  Wi-Fi to disappear in the first trial.
- Keep `firmware_class.path=/etc/firmware/macbook-wifi` so runtime firmware/NVRAM
  requests after Wi-Fi rebind can find the same data used at boot.
- Inspect `rpm-ostree status` and deployment order before changing defaults.
  With pinned deployments, do not blindly toggle `rpm-ostree rollback`;
  use an explicitly reviewed bootloader choice or deployment index.
- Wait for long rpm-ostree transactions; a client timeout does not prove failure.
- Packages layered from a **local RPM** (`LocalPackages`) are pinned at that version;
  `rpm-ostree upgrade` never updates them from a repo. To make one repo-tracked:
  `rpm-ostree uninstall NAME --install NAME`. The project's own driver RPMs are
  deliberately local.
- **`/boot` is 2 GB, and each deployment with its own kernel+initramfs uses about
  250–265 MB.** New boot files are written before old deployments are pruned, so
  keep at least ~300 MB free. Pinned deployments are never pruned; check with
  `df -h /boot` and unpin obsolete ones with `sudo ostree admin pin --unpin <index>`.
- `/run` sleep overrides were blocked by SELinux in an earlier test, silently
  leaving s2idle selected. Use the installed `/etc` configuration and verify
  **`PM: suspend entry (deep)`** in the kernel journal.
- Optional modules under `/usr/local` need SELinux `modules_object_t` labels.
  The current SOCW module comes from the akmod instead.
- Build with the **canonical spec filename**: kmodtool can otherwise embed an
  older SRPM. See [packaging](../packaging/README.md).
- A composefs `systemd-remount-fs` failure can be expected on this Silverblue
  installation; do not make `/usr` writable to “fix” driver installation.

### USB-C/Thunderbolt after a short sleep

After a deep sleep of **a few seconds to a few minutes**, the two Thunderbolt
trees often do not come back. The rescan helper logs `tree NOT back after 6
attempts`; in some cases the root links report 2.5 GT/s with no devices.
External video and the Alpine Ridge USB controllers can be absent even while
USB 2.0 and charging work. A sleep of about a minute usually restores it. On
Fedora 45 a lost DisplayPort picture after resume is now prevented and recovered
automatically ([details](SLEEP.md#usb-c-display-and-the-closed-lid-wake-loop-dec-2026)).
The journal shows this
repeatedly from late November, before Thunderbolt L1 existed. Before L1, the
journal shows 49/66 failures for sleeps under one minute, 0/29 for 1–60 minutes
and 3/60 for over an hour. Burst cycles of short sleeps (an early wake followed by
logind re-suspending) trigger it most. One 19.5-minute failure with L1 enabled
led the sleep hook to clear L1 before suspend
([details](POWER-THERMALS.md#audit-findings-2026-12-05)).

## Thunderbolt ASPM L1 in Power Saver

Since 2026-12-04 the `macbook-powersave` TuneD profile starts `macbook-tb-aspm.service`.
That sets L1 on the six internal Alpine Ridge links **only while GNOME Power
Saver is selected**; leaving Power Saver stops the service and turns L1 off again.
The sleep hook re-applies L1 after resume only while the service is active. If
the tree only returns on a later rescan retry, the retry re-applies it too.
Validated on 2026-12-05: a 9-hour S3 (F44), an attended S3 on F45 with L1 cleared
before sleep and re-applied after, and USB-C hotplug of an LG UltraFine on both
sides (F45). Docks are untested. If resume or hotplug regresses in Power Saver, switch to Balanced, or run
`systemctl mask --now macbook-tb-aspm`. Do not start the unit by hand, and do not
use `pcie_aspm=force`. See [Power Saver & thermals](POWER-THERMALS.md).

The `macbook-fan-floor` service only raises SMC minimum RPM and never takes manual
fan control. Stop it to return to stock fan behavior.
