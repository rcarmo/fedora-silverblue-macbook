#!/usr/bin/bash
# Install and activate the MacBookPro13,2 Power Saver TuneD profile (which starts
# internal Alpine Ridge ASPM L1 only while Power Saver is active), the S3 resume
# hook update and the SMC fan floor.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin
umask 022
KIT=$(cd "$(dirname "$0")/../rebuild-kit" && pwd)
[[ $EUID == 0 ]] || { echo "Run with pkexec /usr/bin/bash $0" >&2; exit 1; }
[[ $(</sys/class/dmi/id/product_name) == MacBookPro13,2 ]] || { echo "ERROR: not a MacBookPro13,2" >&2; exit 1; }
[[ $(systemctl show systemd-suspend.service -p ActiveState --value) == inactive ]] || { echo "ERROR: suspend in progress" >&2; exit 1; }

cd "$KIT"
sha256sum -c --quiet SHA256SUMS
RECEIPT=$(mktemp -d /var/lib/macbook-power-thermals-XXXXXXXX)
# Earlier versions enabled macbook-tb-aspm.service at boot; it is now static and
# owned by TuneD. Remove the old enablement symlink before replacing the unit.
systemctl disable macbook-tb-aspm.service 2>/dev/null || true
for entry in \
    '644 /etc/tuned/ppd.conf' \
    '644 /etc/tuned/profiles/macbook-powersave/tuned.conf' \
    '755 /usr/local/sbin/macbook-tb-aspm' \
    '644 /etc/systemd/system/macbook-tb-aspm.service' \
    '755 /usr/local/sbin/macbook-touchbar-idle' \
    '644 /etc/systemd/system/macbook-touchbar-idle.service' \
    '644 /etc/udev/rules.d/71-macbook-touchbar-idle.rules' \
    '755 /usr/local/sbin/macbook-tb-rtd3' \
    '644 /etc/systemd/system/macbook-tb-rtd3.service' \
    '644 /etc/udev/rules.d/74-macbook-tb-rtd3.rules' \
    '755 /usr/local/sbin/macbook-usbc-display-check' \
    '755 /usr/local/sbin/macbook-fan-floor' \
    '644 /etc/systemd/system/macbook-fan-floor.service' \
    '755 /usr/local/sbin/macbook-sleep-hook' \
    '755 /usr/local/sbin/macbook-thunderbolt-remove-rescan'; do
    read -r mode dst <<< "$entry"
    if [[ -e $dst ]]; then
        mkdir -p "$RECEIPT/backup$(dirname "$dst")"
        cp -a "$dst" "$RECEIPT/backup$dst"
    fi
    install -D -m "$mode" "files$dst" "$dst"
    echo "$dst" >> "$RECEIPT/installed.txt"
done
restorecon -RF /etc/tuned/profiles/macbook-powersave $(cat "$RECEIPT/installed.txt")
systemctl daemon-reload
udevadm control --reload
systemctl enable --now macbook-fan-floor.service
# TuneD records the unit's state when it applies a profile and restores that state
# on switch. Stop it first so the recorded baseline is "stopped"; otherwise leaving
# Power Saver would *restart* it (L1 stays on) instead of stopping it.
systemctl stop macbook-tb-aspm.service 2>/dev/null || true

# Reload TuneD + tuned-ppd so power-saver maps to macbook-powersave immediately.
# Order matters: TuneD's rollback on shutdown restores the service state it recorded
# when it applied the profile. Stop TuneD first, THEN stop macbook-tb-aspm, so the
# next TuneD start records "stopped" and leaving Power Saver stops L1 again.
if systemctl is-enabled --quiet tuned.service; then
    was_powersave=0
    if [[ $(cat /etc/tuned/active_profile 2>/dev/null) =~ ^(powersave|macbook-powersave)$ ]] || \
       [[ $(cat /etc/tuned/ppd_base_profile 2>/dev/null) == power-saver ]]; then
        was_powersave=1
    fi
    systemctl stop tuned-ppd.service tuned.service
    systemctl stop macbook-tb-aspm.service macbook-touchbar-idle.service macbook-tb-rtd3.service 2>/dev/null || true
    systemctl start tuned.service
    if systemctl is-enabled --quiet tuned-ppd.service; then
        # tuned-ppd can time out on D-Bus while TuneD is still applying the profile.
        systemctl start tuned-ppd.service || { sleep 10; systemctl reset-failed tuned-ppd.service; systemctl start tuned-ppd.service; }
    fi
    if (( was_powersave )); then
        gdbus call --system --dest net.hadess.PowerProfiles \
            --object-path /net/hadess/PowerProfiles \
            --method org.freedesktop.DBus.Properties.Set \
            net.hadess.PowerProfiles ActiveProfile "<'power-saver'>" >/dev/null 2>&1 || \
            tuned-adm profile macbook-powersave
    fi
fi

printf 'Installed power and thermal controls. Receipt/backups: %s\n' "$RECEIPT"
printf 'Active TuneD profile: %s\n' "$(tuned-adm active 2>/dev/null || cat /etc/tuned/active_profile)"
printf 'macbook-tb-aspm.service: %s (%s)\n' "$(systemctl is-active macbook-tb-aspm.service)" "$(systemctl is-enabled macbook-tb-aspm.service 2>/dev/null)"
/usr/local/sbin/macbook-tb-aspm status || true
printf 'macbook-tb-rtd3.service: %s\n' "$(systemctl is-active macbook-tb-rtd3.service)"
/usr/local/sbin/macbook-tb-rtd3 status || true
/usr/local/sbin/macbook-fan-floor status
