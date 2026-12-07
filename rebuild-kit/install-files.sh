#!/usr/bin/bash
# Install every /etc and /usr/local file of the current MacBookPro13,2 setup (idempotent).
#   pkexec /usr/bin/bash "$PWD/rebuild-kit/install-files.sh"   (from the repository root)
# Does NOT touch rpm-ostree, kernel arguments or GNOME settings - see README.md steps 2-6.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin
umask 022
K=$(cd "$(dirname "$0")" && pwd)
fail() { echo "ERROR: $*" >&2; exit 1; }
[[ $EUID == 0 ]] || fail "needs root (pkexec)"
[[ $(</sys/class/dmi/id/product_name) == MacBookPro13,2 ]] || fail "not a MacBookPro13,2"
[[ $(systemctl show systemd-suspend.service -p ActiveState --value) == inactive ]] || fail "suspend in progress"
cd "$K"; sha256sum -c --quiet SHA256SUMS || fail "kit hash mismatch"
R=$(mktemp -d /var/lib/macbook-rebuild-kit-XXXXXXXX)
NV=/etc/firmware/macbook-wifi/brcm/brcmfmac43602-pcie.txt
OLDMAC=$(sed -n 's/^macaddr=//p' "$NV" 2>/dev/null | head -1)   # keep an installed MAC on reinstall
cd "$K/files"
find . -type f | sort | while read -r f; do
  dst=${f#.}
  [[ -e $dst ]] && { mkdir -p "$R/backup$(dirname "$dst")"; cp -a "$dst" "$R/backup$dst"; }
  install -D -m "$(stat -c %a "$f")" "$f" "$dst"
  echo "$dst" >> "$R/installed.txt"
done
if grep -q '^macaddr=00:90:4c:0d:f4:3e$' "$NV"; then   # published placeholder
  if [[ -n $OLDMAC && $OLDMAC != 00:90:4c:0d:f4:3e ]]; then
    mac=$OLDMAC; how=kept                                    # reinstall: keep this machine's MAC
  else
    mac=$(od -An -N5 -tx1 /dev/urandom | tr -s ' ' ':' | sed 's/^:/02:/'); how="set (new random)"   # new install
  fi
  sed -i "s/^macaddr=.*/macaddr=$mac/" "$NV"; echo "Wi-Fi NVRAM macaddr $how: $mac"
fi
restorecon -RF /etc/firmware/macbook-wifi /etc/tuned/profiles/macbook-powersave $(cat "$R/installed.txt")
# SELinux type for the optional per-kernel SOCW fallback directory (akmod copy is used first)
semanage fcontext -l -C | grep -q 'macbook-t1-socw' || semanage fcontext -a -t modules_object_t "/usr/local/lib/macbook-t1-socw(/.*)?"
systemctl daemon-reload
systemctl enable macbook-usbc-runtime.service macbook-fan-floor.service
# macbook-tb-aspm.service is static: the TuneD macbook-powersave profile starts/stops it.
systemctl disable macbook-tb-aspm.service 2>/dev/null || true
systemctl stop macbook-tb-aspm.service macbook-touchbar-idle.service macbook-tb-rtd3.service 2>/dev/null || true   # TuneD must record "stopped" as baseline
udevadm control --reload
dconf update   # 50-macbook-power: no idle suspend on AC
systemctl reload systemd-logind   # 50-macbook-lid-ac.conf (reload, never restart logind)
echo "Installed $(wc -l < "$R/installed.txt") files; receipt + backups: $R"
echo "Next: README.md steps (rpm-ostree packages, kargs, initramfs, reboot), then tools/audit.sh"
