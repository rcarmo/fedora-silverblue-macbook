#!/usr/bin/bash
# Install and activate the MacBookPro13,2 Power Saver TuneD profile,
# internal Alpine Ridge ASPM L1 service, S3 resume hook update and SMC fan floor.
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
for entry in \
    '644 /etc/tuned/ppd.conf' \
    '644 /etc/tuned/profiles/macbook-powersave/tuned.conf' \
    '755 /usr/local/sbin/macbook-tb-aspm' \
    '644 /etc/systemd/system/macbook-tb-aspm.service' \
    '755 /usr/local/sbin/macbook-fan-floor' \
    '644 /etc/systemd/system/macbook-fan-floor.service' \
    '755 /usr/local/sbin/macbook-sleep-hook'; do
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
systemctl enable --now macbook-tb-aspm.service macbook-fan-floor.service

# Reload TuneD + tuned-ppd so power-saver maps to macbook-powersave immediately.
if systemctl is-active --quiet tuned.service; then
    was_powersave=0
    if [[ $(cat /etc/tuned/active_profile 2>/dev/null) =~ ^(powersave|macbook-powersave)$ ]] || \
       [[ $(cat /etc/tuned/ppd_base_profile 2>/dev/null) == power-saver ]]; then
        was_powersave=1
    fi
    systemctl restart tuned.service
    systemctl is-enabled --quiet tuned-ppd.service && systemctl restart tuned-ppd.service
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
/usr/local/sbin/macbook-tb-aspm status
/usr/local/sbin/macbook-fan-floor status
