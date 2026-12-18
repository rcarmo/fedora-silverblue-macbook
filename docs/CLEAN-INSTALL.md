# Installation guide

[Documentation index](README.md) · [Safety and known issues](KNOWN-ISSUES.md)

Reproduce the working **MacBookPro13,2** setup on **Fedora Silverblue 45**
(reference, hardware-validated 2026-12-05 on kernel 7.3.6-300.fc45) or **Fedora
Silverblue 44**. Read the whole guide before starting: the audio driver only
builds for reviewed kernel series (**7.2.x and 7.3.x**). See the
[support matrix](../README.md#supported-fedora-and-kernel-versions).

## 1. Check compatibility and prepare recovery

```bash
cat /sys/class/dmi/id/product_name      # must be MacBookPro13,2
rpm -E %fedora                          # 44 or 45
uname -r                                # 7.2.x or 7.3.x
rpm-ostree status
```

- **Model:** this recipe is validated on `MacBookPro13,2`, the four-port 2016
  13-inch Touch Bar model. Do not treat T2 Macs or other models as equivalent.
- **Kernel gate:** audio 0.1.20261205 accepts **7.2.x and 7.3.x** and fails the
  deployment composition on anything else. A **7.4+** kernel is not supported yet:
  [hold the kernel](KERNEL-HOLD.md) on the newest supported series instead.
  See [packaging](../packaging/README.md).
- **Release → package set:** Fedora 45 uses `rebuild-kit/rpms-fc45/`, Fedora 44
  uses `rebuild-kit/rpms/`. Do not mix dist tags.
- Do not blindly run an OS upgrade before checking the target kernel. RPM
  composition rebuilds the modules; prebuilt package names do not bypass the gate.
- Back up data and this repository before wiping an existing install. Keep a
  known-good deployment available; inspect deployment order before pinning one.
- Connect the charger. Disconnect external drives and USB-C data devices.
  Have alternate networking available; stock Wi-Fi may be limited to 2.4 GHz.

Install Silverblue itself using Fedora's normal procedure. The remaining steps
assume a compatible installed deployment and a checkout of this repository.

## 2. Get the repository and verify the kit

```bash
git clone https://github.com/rcarmo/fedora-silverblue-macbook.git
cd fedora-silverblue-macbook
REPO="$PWD"
(cd "$REPO/rebuild-kit" && sha256sum -c SHA256SUMS)
```

Run the following commands from this shell. If you already have the checkout,
set `REPO` to its absolute path instead. Contents: [rebuild-kit README](../rebuild-kit/README.md).

## 3. Install configuration first

```bash
pkexec /usr/bin/bash "$REPO/rebuild-kit/install-files.sh"
```

This installs Wi-Fi NVRAM/firmware lookup configuration, the USB-C hotplug
workaround, NVMe D3cold guard, deep-sleep configuration, suspend hooks,
critical-battery power-off policy, the Mac-specific Power Saver profile (with
Power-Saver-only Thunderbolt L1 and Touch Bar timeout services) and the SMC fan
floor. It labels files for SELinux and enables the USB-C runtime and fan-floor
services. The L1 and Touch Bar services are started only by the Power Saver
profile. Backups and a receipt go under `/var/lib/macbook-rebuild-kit-*`.

**Order matters:** the Wi-Fi dracut configuration must exist before driver
installation generates an initramfs. In particular it must include `brcmfmac-wcc`.

## 4. Layer the drivers and configure boot

```bash
case $(rpm -E %fedora) in 45) KIT=rpms-fc45 ;; 44) KIT=rpms ;; *) echo "unsupported Fedora release"; false ;; esac
rpm-ostree install akmods kernel-devel-matched "$REPO"/rebuild-kit/$KIT/*.rpm
rpm-ostree kargs --append=firmware_class.path=/etc/firmware/macbook-wifi --append-if-missing=brcmfmac.roamoff=1
rpm-ostree initramfs --enable --arg=--force
rpm-ostree status
```

These are separate transactions; let each finish. An operation that outlives a
terminal/tool timeout may still be running—check status before retrying.
The packages install the mandatory `apple_ibridge skip_acpi_power=1` guard and
the early-load/module-selection configuration. **Never change that guard to 0.**

Review the staged deployment, save work, then:

```bash
systemctl reboot
```

## 5. Verify the boot before testing sleep

From the repository root after reboot:

```bash
pkexec /usr/bin/bash "$PWD/tools/audit.sh"
iw phy | grep -E 'Band [12]'
```

On a supported setup, the audit should report **0 failures**. It reads the kernel,
driver versions and dist tag from the deployment, then compares sources, package
contents, modules, initramfs, configuration and the Power Saver state. Investigate
any mismatch on a different deployment rather than assuming a hardware failure.

Check keyboard/trackpad, Touch Bar, both Wi-Fi bands and audio. Start audio muted
or at low **PipeWire** volume; never use `hw:0,0` or `plughw:0,0`. After five
minutes with no input, the Touch Bar should blank; input should restore it.
Check its keys and Fn switching. In GNOME Power Saver the Touch Bar blanks after
60 seconds instead.

## 6. Run one attended S3 test

Save work, keep the charger connected and disconnect USB-C data devices.
Stay at the machine; this is a real suspend, not a simulation.

```bash
pkexec /usr/bin/bash "$PWD/tools/run-s3-test.sh" 120
```

Follow the [sleep guide](SLEEP.md) to check duration, wake behavior and restored
devices. If it hangs or immediately wakes, review the logs before repeating.

## Optional preferences and later experiments

Caps→Escape and disabling tap-to-click were personal settings, not driver
requirements. Automatic idle suspend is 15 minutes on battery and off on AC (the
kit's dconf default; set it in Settings if your user already chose a value), because
the SMC wakes S3 on AC.

Thunderbolt ASPM L1 is part of the installed **Power Saver** profile only, and was
validated with S3 and USB-C hotplug on Fedora 45. Balanced and Performance keep
firmware defaults. See [Power Saver & thermals](POWER-THERMALS.md). The
standalone [ASPM experiment](ASPM-EXPERIMENT.md) remains a measurement tool.

## Recovery and Wi-Fi notes

- Select a known-good previous deployment in the bootloader if the new one
  fails. Do not blindly use `rpm-ostree rollback` with pinned deployments around.
- For a Touch Bar boot hang, append **both** kernel arguments temporarily:
  `rd.driver.blacklist=apple_ibridge,apple_touchbar` and
  `modprobe.blacklist=apple_ibridge,apple_touchbar`.
- Wi-Fi NVRAM is based on kernel bug 193121 attachment 290569 plus the comment 97
  `swctrlmap_2g` fix. The public installer replaces its placeholder MAC with a
  locally administered address; another machine should not copy the reference
  machine's address or expect its NVRAM checksum to match after that change.
- The firmware-path kernel argument is needed for NVRAM reload **after resume**,
  not just early boot. WPA3-Personal is unsupported; use WPA2-AES or a compatible
  transition network.
- Historical `wifi/recover-wifi.sh` tooling is host-specific, not a general
  recovery installer. Do not copy random firmware or use broadcom-wl.
