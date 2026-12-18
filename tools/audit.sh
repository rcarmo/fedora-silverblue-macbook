#!/usr/bin/bash
# Read-only consistency audit of the current driver set + sleep files. Run as root (initramfs, /var/lib).
# pkexec /usr/bin/bash "$PWD/tools/audit.sh"   (from the repository root)
set -u
export PATH=/usr/sbin:/usr/bin LC_ALL=C
A=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
P=$A/packaging
# Driver versions + dist tag are read from the audited deployment (below); these are fallbacks.
TV=0.1.20261110 TR=1
AV=0.1.20261101 AR=1
DIST=fc44
# Directory holding a given RPM file: local build archive first, then the release kit.
rpm_dir() { local f=$1 d
  for d in "$P/rpms/$2" "$A/rebuild-kit/rpms-$DIST" "$A/rebuild-kit/rpms"; do [[ -f $d/$f ]] && { echo "$d"; return; }; done
  echo "$A/rebuild-kit/rpms"; }
skip() { echo "  skip $* (not in this checkout)"; }
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
fails=0
ok()   { echo "  OK   $*"; }
bad()  { echo "  FAIL $*"; fails=$((fails + 1)); }
chk()  { if eval "$1" >/dev/null 2>&1; then ok "$2"; else bad "$2"; fi; }
# code fingerprint: .text + .modinfo (+ .rodata) of the (decompressed) module; build-path independent
fp() { local f=$1 k="$T/fp.$$.ko"; [[ -f $f ]] || { echo none; return; }
  case $f in *.xz) xz -dc "$f" > "$k" 2>/dev/null;; *) cp "$f" "$k";; esac
  [[ -s $k ]] && readelf -h "$k" >/dev/null 2>&1 || { rm -f "$k"; echo unreadable; return; }
  local out="" sec h
  for sec in .text .modinfo .rodata; do
    rm -f "$k.sec"; objcopy -O binary --only-section=$sec "$k" "$k.sec" 2>/dev/null
    [[ -s $k.sec ]] || { rm -f "$k" "$k.sec"; echo unreadable; return; }
    h=$(sha256sum < "$k.sec" | cut -c1-8); out+="${out:+-}$h"
  done; rm -f "$k" "$k.sec"; echo "$out"; }

# Deployment to audit: the staged one if any, else the booted one ("staged" below = that target)
STAGED=$(rpm-ostree status --json | python3 -c 'import json,sys; d=json.load(sys.stdin)["deployments"]; s=[x for x in d if x.get("staged")] or [x for x in d if x.get("booted")]; print(s[0]["checksum"])')
TARGET_KIND=$(rpm-ostree status --json | python3 -c 'import json,sys; print("staged" if any(x.get("staged") for x in json.load(sys.stdin)["deployments"]) else "booted")')
# Kernel of the audited deployment (the reference set accepts only 7.2.x for audio).
KV=$(ostree ls "$STAGED" /usr/lib/modules 2>/dev/null | awk '$NF ~ /\.fc[0-9]+\.x86_64$/ {print $NF}' | sed 's#.*/##' | sort -V | tail -1)
# Requested local driver packages of the audited deployment -> versions and dist tag.
LOCAL=$(rpm-ostree status --json | python3 -c 'import json,sys
dd=json.load(sys.stdin)["deployments"]; d=([x for x in dd if x.get("staged")] or [x for x in dd if x.get("booted")])[0]
print(" ".join(sorted(d.get("requested-local-packages",[]))))')
for n in $LOCAL; do
  case $n in
    akmod-macbook-t1-touchbar-*) v=${n#akmod-macbook-t1-touchbar-}; TV=${v%%-*}; r=${v#*-}; r=${r%.x86_64}; DIST=${r#*.}; TR=${r%%.*} ;;
    akmod-macbook-cs8409-*)      v=${n#akmod-macbook-cs8409-};      AV=${v%%-*}; r=${v#*-}; AR=${r%%.*} ;;
  esac
done
echo "Auditing $TARGET_KIND deployment ${STAGED:0:12} (kernel $KV, $DIST; touchbar $TV, audio $AV)"
case $AV in
  0.1.20261101|0.1.20261031) [[ $KV == 7.2.* ]] || echo "  WARN kernel $KV is outside audio $AV's 7.2.x gate" ;;
  *) case $KV in 7.2.*) ;; 7.3.*) echo "  info audio $AV uses its hda-7.3 tree (compile-tested; hardware acceptance pending)" ;;
       *) echo "  WARN kernel $KV is outside audio $AV's 7.2.x/7.3.x gate" ;; esac ;;
esac

echo "== A. sources / patches / tarballs / specs / SRPMs"
for pkg in macbook-t1-touchbar macbook-cs8409; do
  ver=$AV rel=$AR; [[ $pkg == macbook-t1-touchbar ]] && ver=$TV rel=$TR
  RPMDIR=$(rpm_dir "akmod-$pkg-$ver-$rel.$DIST.x86_64.rpm" "$ver")
  old=$P/sources/$pkg-0.1.20261031 new=$P/sources/$pkg-$ver
  mkdir -p "$T/tar-$pkg"; tar -xzf "$P/tarballs/$pkg-$ver.tar.gz" -C "$T/tar-$pkg"
  chk "diff -r '$new' '$T/tar-$pkg/$pkg-$ver'" "$pkg: local tarball == source dir"
  echo "       changed files vs 0.1.20261031: $(diff -rq "$old" "$new" | sed -E "s#$P/sources/##g; s#Files ([^ ]+) and [^ ]+ differ#\1#; s#Only in ([^:]+): #+\1/#" | tr '\n' ' ')"
  # SRPM embedded in the akmod RPM that rpm-ostree layered
  mkdir -p "$T/akmod-$pkg" && (cd "$T/akmod-$pkg" && rpm2cpio "$RPMDIR/akmod-$pkg-$ver-$rel.$DIST.x86_64.rpm" | cpio -idm --quiet)
  srpm=$(ls "$T/akmod-$pkg"/usr/src/akmods/*.src.rpm)
  mkdir -p "$T/srpm-$pkg" && (cd "$T/srpm-$pkg" && rpm2cpio "$srpm" | cpio -idm --quiet)
  chk "[[ \$(basename '$srpm') == $pkg-kmod-$ver-$rel.$DIST.src.rpm ]]" "$pkg: akmod embeds SRPM $(basename "$srpm")"
  chk "rpm -qp --conflicts '$RPMDIR/$pkg-kmod-common-$ver-$rel.$DIST.x86_64.rpm' | grep -q 'kernel-core >= 7.4'" "$pkg: common package blocks unreviewed 7.4 kernels"
  chk "cmp '$T/srpm-$pkg/$pkg-$ver.tar.gz' '$P/tarballs/$pkg-$ver.tar.gz'" "$pkg: SRPM tarball == local tarball"
    spec=$P/$pkg-kmod.spec; [[ -f $P/superseded/$pkg-kmod-$ver.spec ]] && spec=$P/superseded/$pkg-kmod-$ver.spec
  chk "cmp '$T/srpm-$pkg/$pkg-kmod.spec' '$spec'" "$pkg: SRPM spec == ${spec#$A/}"
done
cp -a $P/sources/macbook-t1-touchbar-0.1.20261031 "$T/p1" && (cd "$T/p1" && patch -s -p1 < $P/patches/0001-appletb-reset-resume-invalidate-cached-mode.patch)
chk "cmp '$T/p1/apple-touchbar.c' '$P/sources/macbook-t1-touchbar-0.1.20261101/apple-touchbar.c'" "patch 0001 reproduces apple-touchbar.c"
cp -a $P/sources/macbook-cs8409-0.1.20261031 "$T/p2" && (cd "$T/p2/hda/codecs/cirrus" && patch -s -p4 < $P/patches/0002-cs8409-apple-probe-op-and-resume-reinit.patch)
chk "cmp '$T/p2/hda/codecs/cirrus/cirrus_apple.h' '$P/sources/macbook-cs8409-0.1.20261101/hda/codecs/cirrus/cirrus_apple.h'" "patch 0002 reproduces cirrus_apple.h"
chk "cmp '$A/touchbar/t1-socw/macbook_t1_socw.c' '$P/sources/macbook-t1-touchbar-$TV/macbook_t1_socw.c'" "touchbar/t1-socw/macbook_t1_socw.c == packaged copy"
cp -a "$P/sources/macbook-t1-touchbar-0.1.20261101" "$T/p3" && (cd "$T/p3" && patch -s -p1 < "$P/patches/0003-appletb-t1-idle-mode-off.patch")
chk "cmp '$T/p3/apple-touchbar.c' '$P/sources/macbook-t1-touchbar-$TV/apple-touchbar.c'" "patch 0003 reproduces T1 idle fix"
RTD3=0; [[ -f $P/sources/macbook-t1-touchbar-$TV/macbook_tb_rtd3.c ]] && RTD3=1   # touchbar >= 0.1.20261207
if (( RTD3 )); then
  cp -a "$P/sources/macbook-t1-touchbar-0.1.20261110" "$T/p5" && (cd "$T/p5" && patch -s -p1 < "$P/patches/0005-macbook-tb-rtd3-module.patch")
  chk "diff -r -x PROVENANCE.md '$T/p5' '$P/sources/macbook-t1-touchbar-$TV'" "patch 0005 reproduces the macbook_tb_rtd3 addition"
  chk "cmp '$A/thunderbolt/tb-rtd3/macbook_tb_rtd3.c' '$P/sources/macbook-t1-touchbar-$TV/macbook_tb_rtd3.c'" "thunderbolt/tb-rtd3/macbook_tb_rtd3.c == packaged copy"
fi
N=$P/sources/macbook-cs8409-0.1.20261205
if [[ -d $N ]]; then  # two-tree audio package (7.2 + 7.3)
  cp -a "$P/sources/macbook-cs8409-0.1.20261101/hda/codecs/cirrus" "$T/p4" && (cd "$T/p4" && patch -s -p4 < "$P/patches/0004-cs8409-apple-jacktbl-linked-list-7.3.patch")
  chk "cmp '$T/p4/cirrus_apple.h' '$N/hda-7.2/codecs/cirrus/cirrus_apple.h'" "patch 0004 reproduces 7.3 jack-table port"
  chk "diff -rq '$N/hda-7.2/codecs/cirrus' '$N/hda-7.3/codecs/cirrus'" "audio 0.1.20261205: hda-7.2 and hda-7.3 Apple cirrus sources identical"
  chk "diff -rq -x cirrus_apple.h '$P/sources/macbook-cs8409-0.1.20261101/hda' '$N/hda-7.2'" "audio 0.1.20261205: hda-7.2 == 0.1.20261101 tree apart from cirrus_apple.h"
fi
for ver in $(printf '%s\n' "$TV" "$AV" | sort -u); do
  [[ -f $P/rpms/$ver/SHA256SUMS ]] && chk "(cd '$P/rpms/$ver' && sha256sum -c --quiet SHA256SUMS)" "packaging/rpms/$ver SHA256SUMS" || skip "packaging/rpms/$ver"
done

echo "== B. module code fingerprints (.text-.modinfo-.rodata): staged / akmods test / live-loaded / fallback"
declare -A FP
MODS="macbook-t1-touchbar/apple-touchbar macbook-t1-touchbar/apple-ibridge macbook-t1-touchbar/macbook_t1_socw macbook-cs8409/snd-hda-codec-cs8409"
(( RTD3 )) && MODS+=" macbook-t1-touchbar/macbook_tb_rtd3"
for m in $MODS; do
  n=${m#*/}
  ostree cat "$STAGED" /usr/lib/modules/$KV/extra/$m.ko.xz > "$T/$n.staged.ko.xz" 2>/dev/null
  s=$(fp "$T/$n.staged.ko.xz"); FP[$n]=$s
  ver=$AV; [[ $m == macbook-t1-touchbar/* ]] && ver=$TV
  tf=$P/akmods-tests/$ver/x/lib/modules/$KV/extra/$m.ko.xz
  [[ $s != none && $s != unreadable ]] || { bad "$n: cannot read module from deployment"; continue; }
  if [[ -f $tf ]]; then t=$(fp "$tf"); [[ $s == "$t" ]] && ok "$n deployment == akmods test ($s)" || bad "$n deployment=$s test=$t"
  else ok "$n readable in deployment ($s)"; fi
done
LEGACY_KV=7.2.13-200.fc44.x86_64   # kernel the local test .ko artifacts were built for
for f in /usr/local/lib/macbook-t1-socw/$KV/macbook_t1_socw.ko $A/touchbar/t1-socw/macbook_t1_socw.ko $A/sleep/phase1c/files/macbook_t1_socw.ko; do
  [[ -f $f ]] || { skip "$f"; continue; }
  if [[ $KV == "$LEGACY_KV" || $f == /usr/local/lib/* ]]; then
    [[ $(fp "$f") == "${FP[macbook_t1_socw]}" ]] && ok "socw == staged: $f" || bad "socw differs: $f ($(fp "$f"))"
  else  # .modinfo/.rodata embed vermagic; compare code only
    c=$(fp "$f"); [[ ${c%%-*} == "${FP[macbook_t1_socw]%%-*}" ]] && ok "socw .text == staged ($LEGACY_KV artifact): $f" || bad "socw .text differs: $f ($c)"
  fi
done
if [[ $KV != 7.2.* ]]; then echo "  info audio/resume-fix-livetest is a 7.2-tree artifact; not comparable with the $KV (hda-7.3) build"
elif [[ -f $A/audio/resume-fix-livetest/snd-hda-codec-cs8409.ko ]]; then c=$(fp $A/audio/resume-fix-livetest/snd-hda-codec-cs8409.ko)
[[ $KV == "$LEGACY_KV" ]] || { c=${c%%-*}; FPC=${FP[snd-hda-codec-cs8409]%%-*}; }
[[ $c != unreadable && ${c%-*} == "${FPC:-${FP[snd-hda-codec-cs8409]%-*}}" ]] && ok "audio/resume-fix-livetest (live-loaded) cs8409 code == staged (.text/.modinfo; rodata ${c##*-} vs ${FP[snd-hda-codec-cs8409]##*-})" || bad "audio/resume-fix-livetest cs8409 differs ($c vs ${FP[snd-hda-codec-cs8409]})"
else skip "audio/resume-fix-livetest ko"; fi
echo "  info live modules: $(for m in apple_touchbar apple_ibridge macbook_t1_socw snd_hda_codec_cs8409; do printf '%s:%s ' $m "$(grep -o '^parm.*' /dev/null; [[ -d /sys/module/$m ]] && echo loaded || echo absent)"; done)"
for m in apple_touchbar apple_ibridge macbook_t1_socw snd_hda_codec_cs8409; do
  f=$(modinfo -n $m 2>/dev/null); n=$(basename "${f%.ko.xz}")
  if [[ -d /sys/module/$m && $f == */extra/* ]]; then
    [[ $TARGET_KIND == booted ]] && { [[ $(fp "$f") == "${FP[$n]}" ]] && ok "loaded $m from booted tree == audited build" || bad "loaded $m ($f) differs"; }
  else echo "  info $m: $( [[ -d /sys/module/$m ]] && echo "loaded from $f" || echo 'not loaded')"; fi
done
echo "  info live cs8409 has resume_reinit: $([[ -e /sys/module/snd_hda_codec_cs8409/parameters/resume_reinit ]] && echo yes || echo NO)"
echo "== C. target deployment (staged, else booted)"
rpm-ostree status --json | python3 -c 'import json,sys
dd=json.load(sys.stdin)["deployments"]; d=([x for x in dd if x.get("staged")] or [x for x in dd if x.get("booted")])[0]
print("       target", d["checksum"][:12], "local:", " ".join(sorted(d.get("requested-local-packages",[]))))'
ostree cat "$STAGED" /usr/lib/modules/$KV/initramfs.img > "$T/initrd.img"
L=$(lsinitrd "$T/initrd.img" 2>/dev/null)
for f in extra/macbook-cs8409/snd-hda-codec-cs8409.ko.xz extra/macbook-t1-touchbar/apple-touchbar.ko.xz extra/macbook-t1-touchbar/apple-ibridge.ko.xz usr/lib/modprobe.d/macbook-t1-touchbar.conf usr/lib/firmware/brcm/brcmfmac43602-pcie.txt; do
  grep -q "$f\$" <<<"$L" && ok "initramfs has $f" || bad "initramfs lacks $f"
done
lsinitrd -f usr/lib/modprobe.d/macbook-t1-touchbar.conf "$T/initrd.img" 2>/dev/null | grep -qx 'options apple_ibridge skip_acpi_power=1' && ok "initramfs skip_acpi_power=1" || bad "initramfs guard missing"
lsinitrd -f usr/lib/firmware/brcm/brcmfmac43602-pcie.txt "$T/initrd.img" 2>/dev/null | cmp -s - /etc/firmware/macbook-wifi/brcm/brcmfmac43602-pcie.txt && ok "initramfs NVRAM == /etc copy" || bad "initramfs NVRAM differs"
for m in snd-hda-codec-cs8409 apple-touchbar; do
  p=$(grep -o "usr/lib/modules/.*/extra/.*/$m.ko.xz" <<<"$L" | head -1)
  lsinitrd -f "$p" "$T/initrd.img" > "$T/$m.initrd.ko.xz" 2>/dev/null
  cmp -s "$T/$m.initrd.ko.xz" "$T/$m.staged.ko.xz" && ok "initramfs $m == staged tree" || bad "initramfs $m differs"
done
chk "ostree cat '$STAGED' /usr/lib/depmod.d/macbook-cs8409.conf | grep -qx 'override snd-hda-codec-cs8409 \* extra/macbook-cs8409'" "staged depmod override"
chk "ostree cat '$STAGED' /usr/lib/modules/$KV/modules.dep | grep -q '^extra/macbook-cs8409/snd-hda-codec-cs8409.ko.xz:'" "staged modules.dep uses extra/ cs8409"
chk "ostree cat '$STAGED' /usr/lib/modules/$KV/modules.dep | grep -q '^extra/macbook-t1-touchbar/macbook_t1_socw.ko.xz:'" "staged modules.dep knows macbook_t1_socw"
(( RTD3 )) && chk "ostree cat '$STAGED' /usr/lib/modules/$KV/modules.dep | grep -q '^extra/macbook-t1-touchbar/macbook_tb_rtd3.ko.xz:'" "staged modules.dep knows macbook_tb_rtd3"
chk "rpm-ostree kargs | grep -qw 'firmware_class.path=/etc/firmware/macbook-wifi'" "karg firmware_class.path (booted+staged inherit)"

chk "rpm-ostree kargs | tr ' ' '\\n' | grep -Fxq 'brcmfmac.roamoff=1'" "target boot argument disables Broadcom firmware roaming"
if [[ -d /sys/module/brcmfmac ]]; then
  chk "[[ \$(cat /sys/module/brcmfmac/parameters/roamoff) == 1 ]]" "live Broadcom firmware roaming disabled (roamoff=1)"
fi

echo "== D. installed host files vs manifests"
declare -A M=()
while read -r f; do M[${f#$A/rebuild-kit/files}]=$f; done < <(find $A/rebuild-kit/files -type f | sort)
chk "(cd $A/rebuild-kit && sha256sum -c --quiet SHA256SUMS)" "rebuild-kit SHA256SUMS"
for r in $A/rebuild-kit/rpms/*.rpm $A/rebuild-kit/rpms-*/*.rpm; do
  [[ -f $r ]] || continue
  b=$(basename "$r"); ver=$(sed -E 's/.*-(0\.1\.[0-9]{8})-[0-9]+\..*/\1/' <<<"$b"); q=$P/rpms/$ver/$b
  [[ -f $q ]] || { skip "$q"; continue; }
  cmp -s "$r" "$q" && ok "kit rpm == packaging: ${r#$A/rebuild-kit/}" || bad "kit rpm differs: $r"
done
if [[ -f /usr/local/lib/macbook-t1-socw/$KV/macbook_t1_socw.ko ]]; then
  [[ $(fp /usr/local/lib/macbook-t1-socw/$KV/macbook_t1_socw.ko) == "${FP[macbook_t1_socw]}" ]] && ok "optional /usr/local socw fallback == akmod build" || bad "socw fallback differs"
fi
for f in $(printf '%s\n' "${!M[@]}" | sort); do
  if [[ ! -e $f ]]; then bad "missing $f"; continue; fi
  if [[ $f == */brcmfmac43602-pcie.txt ]]; then cmp -s <(grep -v '^macaddr=' "$f") <(grep -v '^macaddr=' "${M[$f]}") && ok "$f (ignoring macaddr)" || bad "$f differs from ${M[$f]}"
  else cmp -s "$f" "${M[$f]}" && ok "$f" || bad "$f differs from ${M[$f]}"; fi
  ctx=$(stat -c %C "$f"); exp=$(matchpathcon -n "$f" 2>/dev/null)
  [[ $ctx == "$exp" ]] || bad "  SELinux $f is $ctx, policy says $exp"
done
for f in /usr/local/lib/macbook-t1-socw/*/macbook_t1_socw.ko; do
  [[ -f $f ]] || continue
  [[ $(stat -c %C "$f") == *modules_object_t* ]] && ok "fallback ko labelled modules_object_t: $f" || bad "fallback ko label: $f"
done
chk "semanage fcontext -l -C | grep -q '/usr/local/lib/macbook-t1-socw(/.\*)?.*modules_object_t'" "semanage local fcontext rule present"
chk "systemctl is-enabled macbook-usbc-runtime.service" "macbook-usbc-runtime.service enabled"
chk "[[ \$(systemctl is-enabled macbook-tb-aspm.service 2>/dev/null) == static ]]" "macbook-tb-aspm.service static (TuneD-owned, not boot-enabled)"
chk "systemctl is-enabled macbook-fan-floor.service" "macbook-fan-floor.service enabled"
chk "[[ \$(systemctl is-enabled macbook-touchbar-idle.service 2>/dev/null) == static ]]" "macbook-touchbar-idle.service static (TuneD-owned)"
chk "[[ \$(systemctl is-enabled macbook-tb-rtd3.service 2>/dev/null) == static ]]" "macbook-tb-rtd3.service static (experimental; not in any profile)"
chk "! systemctl is-active macbook-tb-rtd3.service" "macbook-tb-rtd3.service inactive (cold-booted controllers lose their host router)"
chk "for d in /sys/bus/pci/devices/*; do [[ \$(cat \$d/vendor)\$(cat \$d/device) == 0x80860x15d2 && ! -e \$d/driver ]] && exit 1; done; true" "every Alpine Ridge NHI bound to thunderbolt"
TBNOW=$(cat /sys/bus/hid/drivers/apple-touchbar/*/idle_timeout 2>/dev/null | sort -u | tr '\n' ' ')
# applesmc attributes: platform dir on <= 7.2, hwmon dir on 7.3+ (pwmN_enable: 1 manual, 2 auto)
SMCD=$(ls -d /sys/devices/platform/applesmc.768 /sys/devices/platform/applesmc.768/hwmon/hwmon* 2>/dev/null | while read -r d; do [[ -e $d/fan1_input ]] && echo "$d"; done | head -1)
FANS=$(cat "$SMCD/fan1_input" "$SMCD/fan2_input" 2>/dev/null | tr '\n' ' ')
FMIN=$(cat "$SMCD/fan1_min" "$SMCD/fan2_min" 2>/dev/null | tr '\n' ' ')
if [[ $FANS == "0 0 " && $FMIN != "1250 1350 " ]]; then echo "  WARN SMC reports 0 RPM on both fans despite a raised floor ($FMIN) - see docs/POWER-THERMALS.md"
else echo "  info fans: $FANS RPM (floor $FMIN; 0 RPM at the stock floor is normal SMC idle)"; fi
if [[ $(tuned-adm active 2>/dev/null) == *macbook-powersave* ]]; then
  chk "systemctl is-active macbook-touchbar-idle.service" "Power Saver: macbook-touchbar-idle.service active"
  [[ $TBNOW == "60 " ]] && ok "Power Saver: Touch Bar idle_timeout 60" || echo "  info Touch Bar idle_timeout now: $TBNOW(60 expected unless user-set)"
  chk "systemctl is-active macbook-tb-aspm.service" "Power Saver: macbook-tb-aspm.service (L1 + 60 s watch) active"
  if [[ $TARGET_KIND == staged ]]; then echo "  info Power Saver L1 is checked live after booting the staged deployment"
  else
    case $(/usr/local/sbin/macbook-tb-aspm status --json | python3 -c 'import json,sys; r=json.load(sys.stdin); print("links" if r["links"] else "asleep" if r.get("asleep") else "absent")') in
      links) chk "/usr/local/sbin/macbook-tb-aspm status" "Power Saver: internal Thunderbolt links of powered controllers have ASPM L1 enabled" ;;
      asleep) echo "  info both Thunderbolt controllers powered off (macbook-tb-rtd3); L1 is restored with their saved state" ;;
      *) echo "  info Thunderbolt tree absent (short-S3 limitation); L1 is re-applied when it returns" ;;
    esac
  fi
else
  chk "! systemctl is-active macbook-tb-aspm.service" "not Power Saver: macbook-tb-aspm.service inactive"
  chk "! systemctl is-active macbook-touchbar-idle.service" "not Power Saver: macbook-touchbar-idle.service inactive"
  if [[ -d /sys/module/macbook_tb_rtd3 ]]; then
    chk "[[ \$(cat /sys/module/macbook_tb_rtd3/parameters/rp05)/\$(cat /sys/module/macbook_tb_rtd3/parameters/rp09) == 'RTBT=1 RUSB=1/RTBT=1 RUSB=1' ]]" "not Power Saver: both Thunderbolt controllers allowed to stay powered (RTPC 1)"
  fi
  [[ $TBNOW != *"60 "* ]] && ok "not Power Saver: Touch Bar idle_timeout not left at 60 ($TBNOW)" || bad "not Power Saver: Touch Bar idle_timeout still 60"
  chk "/usr/local/sbin/macbook-tb-aspm status --json | python3 -c 'import json,sys; sys.exit(json.load(sys.stdin)[\"any_enabled\"])'" "not Power Saver: internal Thunderbolt L1 (links + root ports) at firmware default (off)"
fi
if [[ -e $SMCD/fan1_manual ]]; then
  chk "[[ \$(cat '$SMCD/fan1_manual') == 0 && \$(cat '$SMCD/fan2_manual') == 0 ]]" "applesmc fans remain in automatic SMC mode"
else
  chk "[[ \$(cat '$SMCD/pwm1_enable') == 2 && \$(cat '$SMCD/pwm2_enable') == 2 ]]" "applesmc fans remain in automatic SMC mode (pwm*_enable=2)"
fi
chk "systemctl is-active macbook-fan-floor.service" "macbook-fan-floor.service running"
chk "systemctl cat systemd-suspend.service | grep -q 'macbook-sleep-hook pre'" "suspend drop-in active"
chk "[[ \$(cat /sys/module/apple_ibridge/parameters/skip_acpi_power) == 1 ]]" "live skip_acpi_power=1"
chk "[[ \$(timedatectl show -p NTP --value) == yes ]]" "network time sync enabled (chronyd)"
if [[ -e /sys/class/net/wlp2s0/operstate && $(cat /sys/class/net/wlp2s0/operstate) == up ]]; then
  chk "/usr/local/sbin/macbook-wifi-btcoex status | grep -q 'btc_mode=3 '" "Wi-Fi/Bluetooth coexistence btc_mode=3 (Bluetooth LE devices)"
fi
chk "[[ \$(busctl get-property org.freedesktop.login1 /org/freedesktop/login1 org.freedesktop.login1.Manager HandleLidSwitchExternalPower) == 's \"lock\"' ]]" "logind: closed lid on AC only locks (SMC wakes S3 on AC)"
for f in /etc/systemd/sleep.conf.d/* /etc/systemd/system/systemd-suspend.service.d/* /etc/udev/rules.d/* /usr/local/sbin/* /etc/modprobe.d/* /etc/dracut.conf.d/*; do
  [[ -n ${M[$f]+x} ]] || echo "  info unmanaged: $f"
done
for r in /var/lib/macbook-sleep-phase1*; do echo "  info receipt $r"; done

echo "== RESULT: $fails failure(s)"
(( fails == 0 ))
