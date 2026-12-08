#!/usr/bin/bash
# Bluetooth HCI trace for pairing/connection problems (diagnostic; docs/BLUETOOTH.md).
#   pkexec /usr/bin/bash "$PWD/tools/bt-trace.sh" start          # btmon in the background
#   ... reproduce (pair, move the device, toggle Wi-Fi) ...
#   pkexec /usr/bin/bash "$PWD/tools/bt-trace.sh" stop           # stop + summary
#   bash tools/bt-trace.sh summary tools/logs/bt-trace-*.btsnoop # summarise an existing capture
# Captures go to tools/logs/ (gitignored; they contain device addresses).
set -u
export PATH=/usr/sbin:/usr/bin
DIR=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)/tools/logs
UNIT=macbook-btmon
summary() {
  local f=$1 txt
  txt=$(btmon -r "$f" 2>/dev/null) || { echo "cannot read $f"; return 1; }
  echo "== $f"
  echo "  LE connections:     $(grep -cE 'LE (Enhanced )?Connection Complete' <<<"$txt")"
  echo "  pairing (SMP):      $(grep -c 'SMP: Pairing Request' <<<"$txt")   encryption changes: $(grep -c 'Encryption Change' <<<"$txt")"
  echo "  input reports (ATT notifications): $(grep -c 'ATT: Handle Value Notification' <<<"$txt")"
  echo "  disconnect reasons:"
  awk '/Disconnect Complete/ {d=1; next} d && /Reason/ {sub(/^ +/, ""); print "    " $0; d=0}' <<<"$txt" | sort | uniq -c
  echo "  peer connection parameters (last):"
  grep -E 'Connection interval:|Supervision timeout:' <<<"$txt" | tail -2 | sed 's/^ */    /'
}
case ${1:-} in
start)
  [[ $EUID == 0 ]] || { echo "run with pkexec" >&2; exit 1; }
  mkdir -p "$DIR"; F=$DIR/bt-trace-$(date +%Y%m%d-%H%M%S).btsnoop
  systemctl stop $UNIT 2>/dev/null; systemctl reset-failed $UNIT 2>/dev/null
  systemd-run --unit=$UNIT --quiet /usr/bin/btmon -w "$F" && echo "$F" > "$DIR/.bt-trace-current" && echo "tracing to $F" ;;
stop)
  [[ $EUID == 0 ]] || { echo "run with pkexec" >&2; exit 1; }
  systemctl stop $UNIT 2>/dev/null; F=$(cat "$DIR/.bt-trace-current" 2>/dev/null) || { echo "no trace running"; exit 1; }
  chmod 644 "$F"; rm -f "$DIR/.bt-trace-current"; summary "$F" ;;
summary) summary "${2:?capture file}" ;;
*) sed -n '2,8p' "$0"; exit 2 ;;
esac
