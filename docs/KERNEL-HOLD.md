# Upgrading while holding a 7.2.x kernel

[Documentation index](README.md) · [Packaging](../packaging/README.md) · [Known issues](KNOWN-ISSUES.md)

The Apple CS8409 audio package carries Linux 7.2.13 HDA source and refuses to
build outside **7.2.x**. Fedora 44 moved to kernel 7.3 in late November 2026.
Until audio is ported to 7.3, upgrade the rest of the OS and **override only the
kernel** to the newest 7.2 stable build.

## Why 7.2.15 is safe to hold

Done on the reference machine on 2026-12-05: 44.20261031.0 → **44.20261205.0**,
kernel 7.2.13 → **7.2.15** instead of 7.3.6.

- The upstream 7.2.13 → 7.2.15 incremental patches change **no** `sound/` or
  `include/sound/` files. They also leave HID, Thunderbolt, PCI, USB host, NVMe,
  brcmfmac, SPI, ACPI and power-management code untouched. The changes are
  security fixes in keys, SMB, Bluetooth, mm and tracing.
- Kernel 7.3 changes 39 HDA files, including `hda_codec.h`, `hda_local.h` and
  `generic.c`, which the Apple codec depends on. That port needs a real porting
  and hardware test (see below).
- After the upgrade, the akmods rebuilt both drivers for 7.2.15. The Apple codec
  and SOCW module code (`.text`) is byte-identical to the 7.2.13 build. The
  BCM43602 firmware in the new `linux-firmware` is byte-identical too.

## Procedure

1. Preview first and check the target kernel:

   ```bash
   rpm-ostree upgrade --preview | grep -E '^\s+kernel-core '
   ```

2. Download the newest 7.2 kernel packages from Fedora's
   [updates-archive](https://fedoraproject-updates-archive.fedoraproject.org/fedora/44/x86_64/).
   Use a Fedora container, for example the builder:

   ```bash
   dnf --repofrompath=ua,https://fedoraproject-updates-archive.fedoraproject.org/fedora/44/x86_64/ \
       --repo=ua download kernel{,-core,-modules,-modules-core,-modules-extra}-7.2.15-200.fc44.x86_64
   ```

   Verify signatures against the system Fedora key. Use a throwaway rpm database,
   because Silverblue's host rpmdb has no imported keys:

   ```bash
   T=$(mktemp -d); rpm --dbpath "$T" --initdb
   rpm --dbpath "$T" --import /etc/pki/rpm-gpg/RPM-GPG-KEY-fedora-44-x86_64
   rpm --dbpath "$T" -K kernel*.rpm      # expect "digests signatures OK"
   ```

3. Override the kernel, then upgrade. The override is kept by later upgrades:

   ```bash
   sudo rpm-ostree override replace ./kernel{,-core,-modules,-modules-core,-modules-extra}-7.2.15-200.fc44.x86_64.rpm
   sudo rpm-ostree upgrade
   ```

   `kernel-devel-matched` (layered) resolves to the matching 7.2.15 build from
   `updates-archive`, and the akmods build against it. `kernel-tools` and
   `python3-perf` stay at the base version; they do not need to match.

4. Audit the **staged** deployment before rebooting. `tools/audit.sh` reads the
   kernel from the deployment and warns outside 7.2.x:

   ```bash
   pkexec /usr/bin/bash "$PWD/tools/audit.sh"
   ```

5. Reboot, re-run the audit, then do the usual attended checks: speakers at
   low PipeWire volume, Touch Bar, Wi-Fi on both bands, one deep S3, and USB-C.

The previous deployment stays available as the rollback entry; pinned recovery
deployments are untouched. `/boot` had 329 MB free before staging; one new
kernel+initramfs takes about 250 MB.

## Leaving the hold

Audio 0.1.20261205 (fc44/fc45) supports 7.3; it is hardware-validated on Fedora 45. Moving to
Fedora 45 drops the hold automatically ([readiness](FEDORA-45.md)). To leave it on
Fedora 44 instead, swap in the fc44 0.1.20261205 audio pair and drop the override
in one transaction (not yet run on the reference machine):

```bash
K=rebuild-kit/rpms
sudo rpm-ostree override reset kernel kernel-core kernel-modules kernel-modules-core kernel-modules-extra \
  --uninstall=akmod-macbook-cs8409 --uninstall=macbook-cs8409-kmod-common \
  --install="$PWD/$K/akmod-macbook-cs8409-0.1.20261205-1.fc44.x86_64.rpm" \
  --install="$PWD/$K/macbook-cs8409-kmod-common-0.1.20261205-1.fc44.x86_64.rpm"
```

Do not reset the override while the installed audio package still accepts only 7.2.x.

## Locally pinned kernel-devel (since 2026-12-07)

Changing any layered package makes rpm-ostree re-resolve `kernel-devel-matched`. Once the
repositories drop the booted kernel's build (7.3.6 went from `updates` to 7.3.8 before reaching
`updates-archive`), that fails. On 2026-12-07 the Touch Bar update therefore layered the exact
Koji builds as local RPMs (unsigned copies with SIGMD5 identical to the installed Fedora packages;
kept locally in `packaging/rpms/kernel-7.3.6/`):

```bash
KD=packaging/rpms/kernel-7.3.6; K=rebuild-kit/rpms-fc45
sudo rpm-ostree uninstall akmod-macbook-t1-touchbar-0.1.20261110-1.fc45.x86_64 \
  macbook-t1-touchbar-kmod-common-0.1.20261110-1.fc45.x86_64 kernel-devel-matched \
  --install=$KD/kernel-devel-7.3.6-300.fc45.x86_64.rpm --install=$KD/kernel-devel-matched-7.3.6-300.fc45.x86_64.rpm \
  --install=$K/akmod-macbook-t1-touchbar-0.1.20261207-1.fc45.x86_64.rpm \
  --install=$K/macbook-t1-touchbar-kmod-common-0.1.20261207-1.fc45.x86_64.rpm
```

**Resolved 2026-12-07:** `tools/upgrade.sh` returned to the repository package while upgrading to
7.3.8 ([updating](UPDATES.md)). The equivalent manual command:

```bash
sudo rpm-ostree upgrade --uninstall=kernel-devel-7.3.6-300.fc45.x86_64 \
  --uninstall=kernel-devel-matched-7.3.6-300.fc45.x86_64 --install=kernel-devel-matched
```
