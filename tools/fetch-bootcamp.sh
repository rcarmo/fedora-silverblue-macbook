#!/usr/bin/bash
# Download and unpack Apple's Boot Camp support package for this Mac (Windows drivers) into
# ~/Downloads/BootCamp-<product>/, keeping the package. No root needed. Used 2026-12-07 to check
# for a Bluetooth firmware patch (none exists for this chip) and the Windows coexistence settings.
#   bash tools/fetch-bootcamp.sh [board-id]     (default: this Mac's board id)
# Needs: python3, curl, 7z (Fedora 7zip). The Broadcom installers are RAR self-extractors that
# Fedora's 7z cannot open; extract them with unar (e.g. in a toolbox / Fedora container).
set -euo pipefail
BOARD=${1:-$(cat /sys/class/dmi/id/board_name)}
CATALOG='https://swscan.apple.com/content/catalogs/others/index-10.15-10.14-10.13-10.12-10.11-10.10-10.9-mountainlion-lion-snowleopard-leopard.merged-1.sucatalog'
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
curl -fsSL --max-time 300 -o "$W/catalog" "$CATALOG"
read -r PRODUCT URL SIZE < <(python3 - "$W/catalog" "$BOARD" <<'PY'
import plistlib, sys, urllib.request
cat = plistlib.load(open(sys.argv[1], 'rb')); board = sys.argv[2]; best = None
for pid, p in cat['Products'].items():
    pk = [x for x in p.get('Packages', []) if 'BootCampESD' in x.get('URL', '')]
    if not pk: continue
    dist = next(iter(p.get('Distributions', {}).values()), None)
    try: text = urllib.request.urlopen(dist, timeout=60).read().decode('utf-8', 'replace')
    except Exception: continue
    if board in text and (best is None or p['PostDate'] > best[0]):
        best = (p['PostDate'], pid, pk[0]['URL'].replace('http://', 'https://'), pk[0]['Size'])
if not best: sys.exit(f'no Boot Camp package lists {board}')
print(best[1], best[2], best[3])
PY
)
D=~/Downloads/BootCamp-$PRODUCT; mkdir -p "$D/parts"; echo "product $PRODUCT ($SIZE bytes) -> $D"
# Apple's CDN resets long transfers: fetch 16 ranges in parallel, each retried.
N=16; C=$(( (SIZE + N - 1) / N ))
part() { local i=$1 s=$(( $1 * C )) e=$(( ($1 + 1) * C - 1 )); (( e >= SIZE )) && e=$((SIZE - 1))
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    curl -fsS --max-time 300 -r $s-$e -o "$D/parts/$i" "$URL" 2>/dev/null && [[ $(stat -c %s "$D/parts/$i") == $(( e - s + 1 )) ]] && return 0
    sleep 2; done; echo "part $i failed" >&2; return 1; }
for i in $(seq 0 $((N - 1))); do part "$i" & done; wait
cat $(for i in $(seq 0 $((N - 1))); do echo "$D/parts/$i"; done) > "$D/BootCampESD.pkg"; rm -rf "$D/parts"
[[ $(stat -c %s "$D/BootCampESD.pkg") == "$SIZE" ]] || { echo "size mismatch" >&2; exit 1; }
# The catalog "Digest" is not a SHA-1 of the file; two independent downloads gave identical files.
7z x -y -o"$W" "$D/BootCampESD.pkg" 'Payload~' >/dev/null && 7z x -y -o"$W/p" "$W/Payload~" >/dev/null
7z x -y -o"$W/dmg" "$W/p/Library/Application Support/BootCamp/WindowsSupport.dmg" 'BootCamp/Drivers/Broadcom/*' >/dev/null
cp "$W"/dmg/BootCamp/Drivers/Broadcom/*.exe "$D/"
echo "$URL" > "$D/SOURCE-URL.txt"; (cd "$D" && sha256sum BootCampESD.pkg ./*.exe > SHA256SUMS)
ls -la "$D"
