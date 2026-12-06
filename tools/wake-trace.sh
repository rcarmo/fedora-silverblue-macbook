#!/usr/bin/bash
# Record ACPI GPE/SCI counters every 0.5 s (and optionally EC/battery/AC dynamic debug)
# while you run sleep tests, to see which GPE fires around each wake. Read-only apart from
# the debug switches, which are always turned off again on exit.
#   pkexec /usr/bin/bash "$PWD/tools/wake-trace.sh" [seconds=600] [--ec-debug]   (from the repository root)
# Output: tools/logs/wake-trace-<time>.log (gitignored). Pair it with
#   journalctl -t macbook-sleep -g evidence     (per-sleep GPE deltas from the sleep hook)
set -u
export PATH=/usr/sbin:/usr/bin
[[ $EUID == 0 ]] || { echo "needs root (pkexec)" >&2; exit 1; }
secs=600; ecdbg=0
for a in "$@"; do case $a in --ec-debug) ecdbg=1 ;; [0-9]*) secs=$a ;; *) echo "usage: $0 [seconds] [--ec-debug]" >&2; exit 2 ;; esac; done
dir=$(cd "$(dirname "$0")" && pwd)/logs; mkdir -p "$dir"
out=$dir/wake-trace-$(date +%Y%m%d-%H%M%S).log
DYN=/sys/kernel/debug/dynamic_debug/control
cleanup() {
  echo 0 > /sys/power/pm_debug_messages
  if (( ecdbg )); then for f in battery ec ac sbs sbshc; do echo "file drivers/acpi/$f.c -p" > "$DYN" 2>/dev/null; done; fi
  echo "wrote $out"
}
trap cleanup EXIT
trap 'exit 130' INT TERM
echo 1 > /sys/power/pm_debug_messages
if (( ecdbg )); then for f in battery ec ac sbs sbshc; do echo "file drivers/acpi/$f.c +pt" > "$DYN" 2>/dev/null; done; fi
echo "tracing for ${secs}s (EC debug: $ecdbg); kernel debug goes to: journalctl -k"
end=$((SECONDS + secs))
while (( SECONDS < end )); do
  printf 'T %s ac=%s lid=%s\n' "$(date +%s.%N)" "$(cat /sys/class/power_supply/ADP1/online 2>/dev/null)" \
    "$(awk '{print $2}' /proc/acpi/button/lid/LID0/state 2>/dev/null)"
  for g in /sys/firmware/acpi/interrupts/gpe* /sys/firmware/acpi/interrupts/sci /sys/firmware/acpi/interrupts/ff_*; do
    read -r n _ < "$g" 2>/dev/null || continue
    [[ $n =~ ^[0-9]+$ && $n != 0 ]] && echo "${g##*/} $n"
  done
  sleep 0.5
done > "$out" 2>&1
