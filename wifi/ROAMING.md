# Broadcom firmware roaming policy

## Scope

The reference BCM43602 uses `brcmfmac` with **`roamoff=1`**. This disables the
firmware's internal roaming engine without a BSSID/access-point pin. Initial
connection and reconnection can still select an AP. This does not guarantee
that NetworkManager/supplicant will never change APs, nor prevent weak-signal
link loss, full WPA reconnects or same-AP reconnects. It is not a proven fix for
all of the reference machine's reported disruptions.

## Verified state — 2026-12-18

- A privileged read of `/sys/module/brcmfmac/parameters/roamoff` returned **1**
  before any attempted restoration. No driver reload was necessary.
- `rpm-ostree kargs` already contained **`brcmfmac.roamoff=1`** in the staged
  next-boot deployment; no new kernel-argument transaction was necessary.
- The active NetworkManager profile had no BSSID pin.
- Reconnection completed and a later check reported full internet connectivity.
- The rebuild-kit `/etc/modprobe.d` fallback was installed on the host after
  administrator approval. Its contents match the kit, SELinux labeling was
  restored, and `modprobe -c` reports `options brcmfmac roamoff=1`.
- Final verification confirmed live `roamoff=1` and the staged boot argument.
  A reboot into the staged deployment remains pending.

**Correction to the earlier diagnosis:** `/proc/cmdline` did not contain the
option, but that only described the running boot. It did not prove the live
module had roaming enabled: it already had `roamoff=1` from a module load.
The staged boot option had not been lost either.

AP-side reports distinguish earlier AP changes with full WPA handshakes from a
later same-AP reconnect. Later status-icon fades had no recorded NetworkManager
state change, and immediate internet checks succeeded. Do not equate every icon
fade with a dropped link or every reconnect with firmware roaming.

## Preserve across updates and reloads

There are two complementary settings:

1. `rebuild-kit/files/etc/modprobe.d/90-macbook-wifi-roaming.conf` installs as
   `/etc/modprobe.d/90-macbook-wifi-roaming.conf`. It supplies the module default
   for subsequent loads, including loads outside the boot initramfs.
2. The OSTree deployment's kernel argument `brcmfmac.roamoff=1` covers early
   loading from an initramfs that predates the `/etc` file. No initramfs rebuild
   is needed just to install the fallback on a host with this boot argument.

Normal Silverblue updates carry kernel arguments forward and merge local `/etc`
configuration. `/etc` is not overwritten by an ordinary package update. Explicit
rollback, rebase or manual configuration changes still require verification;
this is not protection against intentional removal or future driver changes.

The rebuild kit includes the fallback in its checksummed file manifest, and the
clean-install instructions include the boot argument. `tools/upgrade.sh` refuses
to stage an update if either the installed fallback differs from the kit or the
boot argument is missing. Its existing post-stage audit checks the target boot
argument and fallback file; the audit also reads the live module parameter.
GNOME Software/plain rpm-ostree updates inherit the settings but do not execute
these repository-specific audit checks.

To install on an existing reference machine, from the repository root:

```sh
pkexec install -o root -g root -m 644 \
  rebuild-kit/files/etc/modprobe.d/90-macbook-wifi-roaming.conf \
  /etc/modprobe.d/90-macbook-wifi-roaming.conf
pkexec restorecon /etc/modprobe.d/90-macbook-wifi-roaming.conf
# Only if absent from `rpm-ostree kargs`; stages a deployment, never reboots:
pkexec rpm-ostree kargs --append-if-missing=brcmfmac.roamoff=1
```

Installing a config file or staging a boot argument does not change an already
loaded module. If the live parameter is not 1, use an attended driver reload or
reboot; either interrupts Wi-Fi. Do not reload blindly over the only remote link.

## Verify after updates

```sh
rpm-ostree kargs | tr ' ' '\n' | grep -Fx brcmfmac.roamoff=1
modprobe -c | grep '^options brcmfmac '
pkexec cat /sys/module/brcmfmac/parameters/roamoff
# Supply the active profile name shown by `nmcli connection show --active`:
nmcli -g 802-11-wireless.bssid connection show PROFILE
```

Expect the boot argument, an effective `roamoff=1` modprobe option, live value
`1`, and a blank BSSID field. After booting the staged deployment, also verify
`brcmfmac.roamoff=1` in `/proc/cmdline`. Inspect any conflicting modprobe options
rather than assuming the presence of one correct line proves the effective value.

## Undo

Remove `/etc/modprobe.d/90-macbook-wifi-roaming.conf` and run, with admin approval:

```sh
rpm-ostree kargs --delete-if-present=brcmfmac.roamoff=1
```

Then reboot into the new deployment. The live module value does not change just
because the file/boot argument was removed. The reference upgrade/audit guards
will flag this deliberate policy change until they are adjusted too.
