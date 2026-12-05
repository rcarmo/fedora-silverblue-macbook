# Fedora 45 readiness

[Documentation index](README.md) · [Kernel hold](KERNEL-HOLD.md) · [Packaging](../packaging/README.md)

Fedora Silverblue **45.20261205.0** is available, with kernel **7.3.6-300.fc45**,
GNOME 51.1, Python 3.15, GCC 16.2 and TuneD 2.29. As of 2026-12-05 the reference
machine is still on Fedora 44 with the [7.2.15 kernel hold](KERNEL-HOLD.md).
Everything needed to rebase is prepared and tested **except on hardware**.

## What changed and what was done

| Area | F45 change | Status |
|---|---|---|
| Audio (CS8409) | Kernel 7.3 turned the HDA jack table into a linked list | **Ported.** Audio 0.1.20261205 carries both a 7.2 and a 7.3 HDA tree with identical Apple sources ([patch 0004](../packaging/patches/0004-cs8409-apple-jacktbl-linked-list-7.3.patch)). Compile- and akmods-tested on 7.3.6-200.fc44 and 7.3.6-300.fc45. **Hardware acceptance pending.** |
| Audio on 7.2 | none | Same package, 7.2 tree: compiled code identical to the validated 0.1.20261101 (only WARN line numbers shift) |
| Touch Bar / SOCW | 7.3 HID: no iBridge (`05ac:8600`) changes; Fedora does not build `hid-appletb-*` | Same source, rebuilt as fc45; compiles cleanly on 7.3.6 |
| Driver RPMs | new dist tag | `rebuild-kit/rpms-fc45/` (akmod + common for both drivers) |
| Layered packages | – | All have F45 builds: akmods, btop, ghostty (COPR has `fedora-45`), htop, kernel-devel-matched, openh264, tmux, vim |
| TuneD | 2.28 → 2.29 | Stock `ppd.conf` and `powersave` profile unchanged; the `cpu`, `audio`, `sysfs` and `service` plugin options we use are unchanged. Our `/etc` files merge cleanly |
| GNOME Shell | 50 → 51 | LG extension now declares 51. The APIs it uses were checked against the gnome-shell 51.1 sources. Live test pending |
| Python / GJS | 3.15 / 1.90 | All repository tests pass in a Fedora 45 container, with deprecation warnings treated as errors |
| Wi-Fi | – | BCM43602 firmware unchanged. The upstream FEM-pin fix for 5 GHz after battery S3 is **not** in 7.3.6 |
| `/boot` | – | 329 MB free; one new deployment needs ~250 MB |

## Rebase

1. Plug in AC and save work. Check first (no changes, no root):

   ```bash
   bash tools/rebase-fedora45.sh --check
   ```

2. Stage it (pulls F45, composes, builds both akmods for 7.3.6, regenerates the
   initramfs; ~20 minutes). It never reboots:

   ```bash
   pkexec /usr/bin/bash "$PWD/tools/rebase-fedora45.sh"
   ```

   Step 1 drops the kernel hold, the fc44 driver packages and the layered
   `akmods`/`kernel-devel-matched`. `override reset` resolves layered packages
   from rpm-ostree's cache, which only has the 7.2.x `kernel-devel-matched`; the
   first attempt on the reference machine failed (harmlessly) on exactly that.
   Step 2 rebases, re-layers both from the F45 repos (`kernel-devel-matched`
   7.3.6-300.fc45) and adds the fc45 driver RPMs. If step 2 fails, the script
   discards the intermediate, driverless pending deployment. If F45's base no longer ships `noopenh264`, the script
   resets that removal too. Kernel arguments (`firmware_class.path`), the
   `--force` initramfs setting, `/etc` and `/usr/local` carry over unchanged.

3. Audit the **staged** deployment before rebooting:

   ```bash
   pkexec /usr/bin/bash "$PWD/tools/audit.sh"
   ```

   It reads the driver versions, dist tag and kernel from the staged deployment.
   On 7.3 it reports audio as using its `hda-7.3` tree, with hardware acceptance pending.

4. Reboot when ready. The current F44 deployment stays as the rollback boot entry;
   pinned deployments are untouched. To abandon the staged rebase instead:

   ```bash
   pkexec /usr/bin/rpm-ostree cleanup -p
   ```

## Staged on the reference machine (2026-12-05)

- 45.20261205.0 staged (`6ead21d0d381`, valid Fedora 45 signature), kernel
  7.3.6-300.fc45. All four Apple modules are built under `extra/` for it.
- The staged audit reported **0 failures**: initramfs carries the audio and
  Touch Bar drivers, `skip_acpi_power=1` and the NVRAM; depmod override and
  `modules.dep` are correct; the `firmware_class.path` boot argument carries over.
- Our tools are present (F45 merges `/usr/sbin` into `/usr/bin`; the old paths still
  resolve). Kernel 18.4 MB + initramfs 246 MB fit in the 329 MB free on `/boot`.
  Removed base packages do not affect this setup; `gnome-keyring` is replaced by `oo7`.
- The audited F44 deployment (`82b8ac130bcc`, 44.20261205.0 / 7.2.15) is
  **pinned** as the known-good fallback boot entry.

## First boot (2026-12-05)

- Booted 45.20261205.0 / 7.3.6-300.fc45; booted audit **0 failures**. All four Apple
  modules load from `extra/` and match the audited builds. The Touch Bar boot guard
  is on, and audio takes the Apple path with the same autoconfig as on F44
  (speakers, headphone, internal and external mic). Thunderbolt (14 functions),
  Wi-Fi and the LG extension on GNOME 51.1 all work.
- **Fixed regression:** kernel 7.3 moved `applesmc` to the hwmon ABI. Attributes now
  live in `applesmc.768/hwmon/hwmonN/`, `fanN_output` became `fanN_target` and
  `fanN_manual` became `pwmN_enable` (1 manual, 2 automatic). The fan floor
  crash-looped until it was ported. It now supports both layouts and still never
  enables manual mode; it tracked 2950/3190 → 2350/2540 RPM correctly.

## Attended acceptance (2026-12-05) — passed

| Check | Result |
|---|---|
| Speakers (7.3 audio path) | Left and right tones heard through PipeWire at normal volume; no distortion reported. Stream reached `CS8409/CS42L83`, PCM `RUNNING` |
| Microphone | Both channels: noise floor about −60 dBFS, speech about −28 dBFS; speech never clipped. A click when capture opens clips in the first 0.5 s only |
| Touch Bar | Keys, Fn layer and 60 s Power Saver idle blank/restore confirmed |
| Deep S3 (battery, Power Saver) | `PM: suspend entry (deep)`. L1 cleared before sleep; SOCW(0)/(1) OK; Thunderbolt back on attempt 1 (both links 8.0 GT/s); L1 re-applied; Wi-Fi rebound; audio Apple re-init ran; tones heard after resume; Touch Bar resumed with its 60 s timeout. The wake at 91 s was a trackpad touch (lid open: keyboard/trackpad are wake sources) |
| USB-C hotplug (Power Saver, L1 on) | LG UltraFine on right and left ports: picture, USB devices and the GNOME 51 LG slider worked. No AER/PCIe errors; L1 stayed on all links. LG hub port-2 enumeration errors also occur on F44 |
| Wi-Fi | Connected (2.4 GHz network "<home>"); 5 GHz home network is WPA3-only (unsupported firmware) |
| Fans | Floor tracked exactly. 0 RPM at the stock floor after boot/resume is SMC idle behaviour; the service now warns only if a *raised* floor is ignored for 60 s |

Test record: `sleep/tests/test-20261205-142315/`.

## Attended acceptance on F45

The first F45 boot runs the 7.3 audio code for the first time. Check, in this order:

1. `pkexec tools/audit.sh` (booted): modules loaded from `extra/`, guard and NVRAM intact.
2. **Speakers** through PipeWire at **low volume**, never `hw:`/`plughw:`. Then the
   microphone, and the headphone jack if available.
3. Touch Bar keys, Fn, idle blank and restore; Wi-Fi 2.4/5 GHz.
4. One attended deep S3 (`tools/run-s3-test.sh`): speakers and Touch Bar after resume.
5. Power Saver: TuneD `macbook-powersave`, Thunderbolt L1, USB-C hotplug.
6. Log out and in, then check the LG Quick Settings slider on GNOME 51.

If audio fails on F45, boot the F44 rollback entry. Do not reload the codec module
or rebind the HDA controller ([safety rules](KNOWN-ISSUES.md)).

## Rebuilding

The F45 builder is a rootless container `macbook-driver-build-f45`
(`registry.fedoraproject.org/fedora:45`; gcc 16.2.1-3, kmodtool 1.2.1, akmods 0.6.2,
kernel-devel 7.3.6-300.fc45). Build as in the [packaging guide](../packaging/README.md);
`akmodsbuild` must run as an unprivileged user.
