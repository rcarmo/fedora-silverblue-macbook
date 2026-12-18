#!/usr/bin/bash
# Safe Fedora Silverblue OS upgrade for the MacBookPro13,2 reference set. Stages; never reboots.
#   pkexec /usr/bin/bash "$PWD/tools/upgrade.sh" [--check]   (from the repository root)
# 1. Preview the update and read its kernel. Refuse kernel series the driver packages have not
#    been reviewed for (their -common packages also conflict with kernel-core >= 7.4, so plain
#    GNOME Software / rpm-ostree upgrades of an unreviewed series fail to depsolve, harmlessly).
# 2. In the SAME transaction: return locally pinned kernel-devel(-matched) RPMs to the repository
#    package (a pin blocks every kernel update), and swap in newer driver pairs from the kit.
# 3. Audit the staged deployment (tools/audit.sh). Reboot when ready; rollback stays available.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin LC_ALL=C
A=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
SUPPORTED='^7\.[23]\.'          # kernel series reviewed for audio 0.1.20261205 / Touch Bar 0.1.20261207
CHECK=0; [[ ${1:-} == --check ]] && CHECK=1
fail() { echo "ERROR: $*" >&2; exit 1; }
[[ $(</sys/class/dmi/id/product_name) == MacBookPro13,2 ]] || fail "not a MacBookPro13,2"
[[ $EUID == 0 ]] || fail "run with pkexec (rpm-ostree --preview needs root)"

STATUS=$(rpm-ostree status --json)
read -r ORIGIN STAGED DIST <<<"$(python3 -c 'import json,sys
dd=json.load(sys.stdin)["deployments"]; b=[d for d in dd if d.get("booted")][0]
o=b["origin"]; print(o, int(any(d.get("staged") for d in dd)), "fc"+o.split("/")[1])' <<<"$STATUS")"
(( ! STAGED )) || fail "a deployment is already staged; inspect it or discard with: rpm-ostree cleanup -p"
KIT=$A/rebuild-kit/rpms; [[ $DIST == fc45 ]] && KIT=$A/rebuild-kit/rpms-fc45
(cd "$A/rebuild-kit" && sha256sum -c --quiet SHA256SUMS) || fail "rebuild-kit SHA256SUMS mismatch"

# /etc survives normal deployments; kargs cover early initramfs module loading.
# Refuse to stage over a missing roaming policy instead of silently losing it.
cmp -s "$A/rebuild-kit/files/etc/modprobe.d/90-macbook-wifi-roaming.conf" \
  /etc/modprobe.d/90-macbook-wifi-roaming.conf || fail "Wi-Fi roaming config missing/changed; see wifi/ROAMING.md"
rpm-ostree kargs | tr ' ' '\n' | grep -Fxq 'brcmfmac.roamoff=1' || fail "missing brcmfmac.roamoff=1 boot argument; see wifi/ROAMING.md"

echo "== Preview ($ORIGIN)"
set +e; PREVIEW=$(rpm-ostree upgrade --preview 2>&1); rc=$?; set -e
(( rc == 77 )) && { echo "No OS update available."; exit 0; }
(( rc == 0 )) || { echo "$PREVIEW" | tail -5; fail "preview failed"; }
NEWVER=$(sed -n 's/^ *Version: \(.*\) (.*/\1/p' <<<"$PREVIEW" | head -1)
KNEW=$(sed -n 's/^.* kernel-core [^ ]* -> \([^ ]*\)$/\1/p' <<<"$PREVIEW" | head -1)
KNOW=$(uname -r)
echo "  update: ${NEWVER:-?}; kernel: $KNOW -> ${KNEW:-unchanged}"
if [[ -n $KNEW && ! $KNEW =~ $SUPPORTED ]]; then
  fail "kernel $KNEW is outside the reviewed series (7.2.x/7.3.x). Hold the kernel (docs/KERNEL-HOLD.md) or build reviewed driver packages first."
fi

ARGS=()
# Locally pinned kernel-devel (docs/KERNEL-HOLD.md): back to the repository package.
mapfile -t PINS < <(python3 -c 'import json,sys
dd=json.load(sys.stdin)["deployments"]; b=[d for d in dd if d.get("booted")][0]
for p in b.get("requested-local-packages",[]):
    if p.startswith(("kernel-devel-matched-","kernel-devel-")): print(p)' <<<"$STATUS")
for p in "${PINS[@]}"; do ARGS+=("--uninstall=$p"); echo "  unpin: $p"; done
(( ${#PINS[@]} )) && ARGS+=("--install=kernel-devel-matched")
# Driver pairs: swap in the kit's build if it differs from the layered one.
LOCAL=$(python3 -c 'import json,sys
dd=json.load(sys.stdin)["deployments"]; b=[d for d in dd if d.get("booted")][0]
print(" ".join(b.get("requested-local-packages",[])))' <<<"$STATUS")
for f in "$KIT"/*.rpm; do
  nevra=$(basename "$f" .rpm); name=$(rpm -qp --qf '%{NAME}' "$f" 2>/dev/null)
  [[ " $LOCAL " == *" $nevra "* ]] && continue
  old=$(tr ' ' '\n' <<<"$LOCAL" | grep -E "^$name-[0-9]" || true)
  [[ -n $old ]] && ARGS+=("--uninstall=$old")
  ARGS+=("--install=$f"); echo "  driver: ${old:-<none>} -> $nevra"
done

echo "== Plan: rpm-ostree upgrade ${ARGS[*]}"
(( CHECK )) && { echo "(--check: nothing changed)"; exit 0; }
rpm-ostree upgrade "${ARGS[@]}"
echo "== Staged audit"
bash "$A/tools/audit.sh" || fail "staged audit failed: do not reboot; discard with: rpm-ostree cleanup -p"
echo "Staged and audited. Reboot when ready; the previous deployment remains the rollback."
