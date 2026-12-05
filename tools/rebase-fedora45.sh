#!/usr/bin/bash
# Stage a Fedora Silverblue 45 rebase on MacBookPro13,2 that keeps this project's
# drivers and configuration. Never reboots. See docs/FEDORA-45.md.
#
#   bash tools/rebase-fedora45.sh --check            # read-only preflight + plan (no root)
#   pkexec /usr/bin/bash "$PWD/tools/rebase-fedora45.sh"   # stage it
#   pkexec /usr/bin/rpm-ostree cleanup -p             # discard the staged rebase
#
# Steps (each builds on the pending deployment; nothing is booted in between):
#   1. Drop the 7.2.x kernel hold (if any), the fc44 driver packages, the layered
#      akmods + kernel-devel-matched (override reset resolves layered packages from
#      rpm-ostree's cache, which only has the 7.2.x kernel-devel-matched) and, if
#      F45's base no longer ships it, the noopenh264 removal.
#   2. rpm-ostree rebase to fedora/45: re-layer akmods + kernel-devel-matched from
#      the F45 repos and the fc45 driver RPMs from rebuild-kit/rpms-fc45 (audio
#      0.1.20261205 uses its hda-7.3 tree on 7.3.x). If step 2 fails, the
#      intermediate (driverless) pending deployment is discarded automatically.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin LC_ALL=C
A=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
REMOTE=fedora; BRANCH=fedora/45/x86_64/silverblue; REF=$REMOTE:$BRANCH
KIT=$A/rebuild-kit/rpms-fc45
DRIVERS=(akmod-macbook-cs8409 macbook-cs8409-kmod-common akmod-macbook-t1-touchbar macbook-t1-touchbar-kmod-common)
BUILDDEPS=(akmods kernel-devel-matched)   # kernel-version bound layered packages
CHECK=0; [[ ${1:-} == --check ]] && CHECK=1
fail() { echo "ERROR: $*" >&2; exit 1; }
note() { echo "  - $*"; }

[[ $(</sys/class/dmi/id/product_name) == MacBookPro13,2 ]] || fail "not a MacBookPro13,2"
(( CHECK )) || [[ $EUID == 0 ]] || fail "run with pkexec (or use --check)"

echo "== Preflight"
STATUS=$(rpm-ostree status --json)
read -r ORIGIN STAGED <<<"$(python3 -c 'import json,sys
dd=json.load(sys.stdin)["deployments"]; b=[d for d in dd if d.get("booted")][0]
print(b["origin"], int(any(d.get("staged") for d in dd)))' <<<"$STATUS")"
[[ $ORIGIN == fedora:fedora/44/x86_64/silverblue ]] || fail "booted origin is $ORIGIN, expected Fedora 44"
(( ! STAGED )) || fail "a deployment is already staged; inspect it or discard with: rpm-ostree cleanup -p"
(cd "$A/rebuild-kit" && sha256sum -c --quiet SHA256SUMS) || fail "rebuild-kit SHA256SUMS mismatch"
mapfile -t RPMS < <(ls "$KIT"/*.fc45.x86_64.rpm 2>/dev/null)
(( ${#RPMS[@]} == 4 )) || fail "expected 4 fc45 driver RPMs in $KIT"
for r in "${RPMS[@]}"; do note "kit: $(basename "$r")"; done
boot_free=$(df -BM --output=avail /boot | tail -1 | tr -dc 0-9)
(( boot_free >= 280 )) || fail "/boot has ${boot_free} MB free; a new kernel+initramfs needs ~250 MB"
note "/boot free: ${boot_free} MB"
ac=$(cat /sys/class/power_supply/ADP1/online 2>/dev/null || echo 0)
(( ac == 1 )) || echo "  WARN: not on AC power. Composition and akmods take ~20 min; connect the charger."
read -r -a HOLD <<<"$(python3 -c 'import json,sys
b=[d for d in json.load(sys.stdin)["deployments"] if d.get("booted")][0]
print(" ".join(sorted({p.rsplit("-", 2)[0] for p in b.get("requested-base-local-replacements",[])})))' <<<"$STATUS")"
read -r -a LOCAL <<<"$(python3 -c 'import json,sys
b=[d for d in json.load(sys.stdin)["deployments"] if d.get("booted")][0]
print(" ".join(b.get("requested-local-packages",[])))' <<<"$STATUS")"
REQUESTED=$(python3 -c 'import json,sys
b=[d for d in json.load(sys.stdin)["deployments"] if d.get("booted")][0]
print(" ".join(b.get("requested-packages",[])))' <<<"$STATUS")
REMOVALS=$(python3 -c 'import json,sys
b=[d for d in json.load(sys.stdin)["deployments"] if d.get("booted")][0]
print(" ".join(b.get("requested-base-removals",[])))' <<<"$STATUS")
UNINSTALL=()
for d in "${DRIVERS[@]}"; do
  for p in "${LOCAL[@]}"; do [[ $p == "$d"-0.* ]] && UNINSTALL+=("$d"); done
done
RELAYER=()
for p in "${BUILDDEPS[@]}"; do [[ " $REQUESTED " == *" $p "* ]] && RELAYER+=("$p"); done
note "kernel hold to drop: ${HOLD[*]:-none}"
note "kernel-bound layered packages to re-resolve on F45: ${RELAYER[*]:-none}"
note "fc44 driver packages to replace: ${UNINSTALL[*]:-none}"
note "base removals kept: ${REMOVALS:-none}"

RESET_REMOVAL=()
if (( CHECK )); then
  note "noopenh264 in F45 base: checked when staging (after pulling the F45 commit)"
else
  echo "== Pulling $REF (reused by the rebase)"
  ostree pull "$REMOTE" "$BRANCH"
  for r in $REMOVALS; do
    if ! rpm-ostree db list "$BRANCH" "$r" 2>/dev/null | grep -q "^ $r-"; then
      note "F45 base no longer ships $r: its removal override will be reset"
      RESET_REMOVAL+=("$r")
    fi
  done
fi

STEP1=(rpm-ostree override reset)
STEP1+=("${HOLD[@]}" "${RESET_REMOVAL[@]}")
for u in "${UNINSTALL[@]}" "${RELAYER[@]}"; do STEP1+=("--uninstall=$u"); done
STEP2=(rpm-ostree rebase "$REF")
for p in "${RELAYER[@]}"; do STEP2+=("--install=$p"); done
for r in "${RPMS[@]}"; do STEP2+=("--install=$r"); done

echo "== Plan"
if (( ${#HOLD[@]} + ${#RESET_REMOVAL[@]} > 0 )); then echo "  1. ${STEP1[*]}"
elif (( ${#UNINSTALL[@]} + ${#RELAYER[@]} )); then echo "  1. rpm-ostree uninstall ${UNINSTALL[*]} ${RELAYER[*]}"
else echo "  1. (nothing to reset)"; fi
echo "  2. ${STEP2[*]}"
if (( CHECK )); then echo "Check only: nothing changed."; exit 0; fi

echo "== Step 1"
if (( ${#HOLD[@]} + ${#RESET_REMOVAL[@]} > 0 )); then "${STEP1[@]}"
elif (( ${#UNINSTALL[@]} + ${#RELAYER[@]} )); then rpm-ostree uninstall "${UNINSTALL[@]}" "${RELAYER[@]}"; fi
echo "== Step 2 (compose, akmods for the F45 kernel, initramfs)"
if ! "${STEP2[@]}"; then
  echo "ERROR: step 2 failed; discarding the intermediate pending deployment (it has no drivers)." >&2
  rpm-ostree cleanup -p || echo "WARNING: run 'rpm-ostree cleanup -p' before any reboot" >&2
  exit 1
fi
echo
echo "Fedora 45 is STAGED, not booted. Next:"
echo "  pkexec /usr/bin/bash $A/tools/audit.sh     # audit the staged deployment"
echo "  systemctl reboot                            # when ready; F44 stays as the rollback entry"
echo "  pkexec /usr/bin/rpm-ostree cleanup -p       # or discard the staged rebase"
