# Wi-Fi power saving follows charger state

Installed on the reference MacBookPro13,2 on 2026-12-18. This is a targeted
workaround, not a confirmed fix for the reported charging-related disruption.

## Policy

- External power online (`Mains` or a `USB*` power-supply type): Wi-Fi power saving **off**.
- Otherwise: Wi-Fi power saving **on**, preserving the previous battery behavior.
- Apply to all wireless interfaces at boot, on power-supply add/change events,
  and after NetworkManager connection activation or reapply.
- No access-point pin, connection-profile change, roaming change, firmware
  replacement, or initramfs rebuild is involved.

The helper reads current sysfs state each time. The udev rule and NetworkManager
dispatcher request a non-blocking restart of a short systemd oneshot; neither
waits for the service to complete. The service deliberately does not use
`RemainAfterExit`, so later events can run it again.

## Evidence and limits

The user reports a Wi-Fi disconnect/faded status icon when charging directly,
without a dock. Earlier logs showed stuck scans and Broadcom command failures.
A stationary charger test stayed on the same access point and received all
42 sampled router ping replies while charging. Mean signal changed from about
−61 dBm on battery to −64.6 dBm charging. The TuneD profile did not change and
Wi-Fi power saving stayed on. The user nevertheless saw the icon change.

That low-rate capture did not continuously monitor NetworkManager state or
external internet connectivity and could miss brief events. It does **not**
establish charger interference or prove that no disruption occurred.

After installing this policy, the host reported external power online, the
service completed successfully, and `iw` reported `Power save: off`. The user
subsequently still reported Wi-Fi on/off or signal-icon fluctuations with AC
online and power saving confirmed off; supplicant again reported a scan already
pending. Thus disabling power saving has **not resolved the reported symptom**.
A continuous NetworkManager state monitor was started to distinguish link drops
from signal/connectivity indication changes. Physical unplug/replug,
suspend/resume, reboot and long-term stability acceptance remain pending. Other power-management tools can override the setting later; inspect
live state if symptoms return. A reset/reconnect reapplies the policy, but this
is not a continuous watchdog.

A previous `brcmfmac.roamoff=1` boot change was staged on 2026-12-11 but was absent
from the running boot arguments at this investigation. A subsequent privileged
check confirmed that the **live module already had `roamoff=1`**, and the staged
next-boot arguments also retained it. Absence from `/proc/cmdline` alone did not
mean roaming was enabled: module-load options can differ from boot arguments.
This power-saving workaround neither restores nor removes that separate setting.
See [firmware roaming policy](../ROAMING.md) for its persistence and checks.

## Install

Review the four files first. From the repository root, run these commands as
root (or prefix each privileged command with `sudo` or `pkexec`):

```sh
install -o root -g root -m 755 wifi/ac-powersave/macbook-wifi-ac-powersave /usr/local/sbin/
install -o root -g root -m 644 wifi/ac-powersave/macbook-wifi-ac-powersave.service /etc/systemd/system/
install -o root -g root -m 644 wifi/ac-powersave/75-macbook-wifi-ac-powersave.rules /etc/udev/rules.d/
install -o root -g root -m 755 wifi/ac-powersave/60-macbook-wifi-ac-powersave /etc/NetworkManager/dispatcher.d/
restorecon /usr/local/sbin/macbook-wifi-ac-powersave \
  /etc/systemd/system/macbook-wifi-ac-powersave.service \
  /etc/udev/rules.d/75-macbook-wifi-ac-powersave.rules \
  /etc/NetworkManager/dispatcher.d/60-macbook-wifi-ac-powersave
systemctl daemon-reload
udevadm control --reload-rules
systemctl enable --now macbook-wifi-ac-powersave.service
```

These paths are writable on Silverblue; no deployment composition is needed.
Back up any existing files at these paths before replacing them.

## Verify

```sh
systemctl show macbook-wifi-ac-powersave.service -p Result -p ExecMainStatus -p UnitFileState
iw dev
# Substitute the wireless interface shown above:
iw dev INTERFACE get power_save
```

A successful oneshot normally becomes inactive after completion. Check that the
result is `success`, not that it stays running. Verify `off` while plugged in
and `on` after unplugging; repeat after reconnecting and rebooting.

## Remove

As root:

```sh
systemctl disable --now macbook-wifi-ac-powersave.service
rm /etc/udev/rules.d/75-macbook-wifi-ac-powersave.rules
rm /etc/NetworkManager/dispatcher.d/60-macbook-wifi-ac-powersave
rm /etc/systemd/system/macbook-wifi-ac-powersave.service
rm /usr/local/sbin/macbook-wifi-ac-powersave
udevadm control --reload-rules
systemctl daemon-reload
# Restore the former runtime state; substitute your wireless interface:
iw dev INTERFACE set power_save on
```

Removing the policy alone does not reset the adapter's last runtime setting.
