# Sleep and resume

[Documentation index](README.md) · [Safety rules](KNOWN-ISSUES.md)

**Deep S3 can work on the reference MacBookPro13,2, but unattended lid-close
sleep is not reliable.** Successful tests restored Wi-Fi, NVMe,
Thunderbolt/USB-C, Touch Bar and speakers with the included hooks and drivers.
Last attended check: **2026-12-05 on Fedora 45 /
kernel 7.3.6**, on battery in Power Saver. Thunderbolt returned on the first
rescan, L1 was cleared before sleep and re-applied after, and audio, Touch Bar
and Wi-Fi all worked afterward. Earlier checks: 2026-11-10 (F44, 7.2.13).

In GNOME Power Saver the sleep hook clears Thunderbolt ASPM L1 before suspend and
re-applies it after the rescan ([Power Saver & thermals](POWER-THERMALS.md)).
Very short sleeps (under one minute) often leave the Alpine Ridge controllers
and external video absent; USB 2.0 and charging may still work
([known issue](KNOWN-ISSUES.md#usb-cthunderbolt-after-a-short-sleep)).

## Everyday behavior

- Prefer an attended suspend with the lid open while investigating the wake loop.
- If the lid is **open at entry**, the hook temporarily disables lid wake to
  prevent an immediate wake. Use keyboard/trackpad or the power button to resume.
- Leave USB-C data devices disconnected for the validated test configuration;
  chargers are fine. Docks and general external-device suspend behavior remain
  unvalidated.
- Closed-lid early wakes can lead to hours of repeated suspend/resume. Shut
  down before transport instead of relying on unattended lid-close sleep.
- A lit Touch Bar alone is not evidence that the host is awake.

## Run an attended check

Save work, connect the charger and unplug USB-C data devices. From the repository
root, stay at the machine and run:

```bash
pkexec /usr/bin/bash "$PWD/tools/run-s3-test.sh" 120
```

The helper records a test under `sleep/tests/`. Allow the RTC wake to occur;
do not deliberately interrupt the first few seconds. Afterward:

1. Confirm the kernel logged `PM: suspend entry (deep)` and `PM: suspend exit`.
2. Check the duration: a 3–5-second return is an early wake, not a held 120-second sleep.
3. Check keyboard/trackpad, Touch Bar keys/Fn, Wi-Fi (including 5 GHz), audio and
   the previously working USB-C port.
4. If it hangs or immediately wakes, review the logs before repeating. Avoid
   live T1 or HDA rebind/reload recovery; see the [safety rules](KNOWN-ISSUES.md).

Useful logs:

```bash
journalctl -b -k --grep='PM: suspend entry|PM: suspend exit|Timekeeping suspended'
journalctl -b -t macbook-sleep -t thunderbolt-remove-rescan
```

## How the installed fix works

The `systemd-suspend.service` drop-in calls `/usr/local/sbin/macbook-sleep-hook`.

| Before sleep | After resume |
|---|---|
| Select `deep`; enforce Apple NVMe `d3cold_allowed=0` (abort if it fails) | Send T1 `SOCW(1)` first |
| Unbind BCM43602 Wi-Fi | Rescan the removed Thunderbolt ports, retrying if necessary |
| Remove the two Thunderbolt upstream ports | Rebind Wi-Fi; reload NVRAM through the firmware-path argument |
| Disable XHC1 wake; disable LID0 wake only if the lid is open | Restore saved wake settings |
| Send T1 `SOCW(0)` last | Re-send the Touch Bar mode using its saved idle timeout |

The Touch Bar driver invalidates stale mode state on reset-resume. Its newer
idle-blanking fix does not change this suspend policy. The CS8409 driver re-runs
Apple codec/amplifier setup on the first codec resume after system sleep.
The iBridge guard remains **`skip_acpi_power=1`**: no SOCW call at driver probe.

The kit also includes the NVMe rule, USB-C runtime hotplug workaround and
critical-battery power-off policy. See [kit contents](../rebuild-kit/README.md).

## Evidence and remaining limits

- **2026-11-10:** deep-S3 entry 18:40:53, exit 18:42:34 (~101 seconds between
  logged entry/exit). Thunderbolt returned on attempt 1; Wi-Fi rebound; both
  SOCW calls succeeded; user confirmed all devices working. Local raw record:
  `tools/logs/s3-post-update-20261110.log` (not published).
- **2026-11-01→02:** about 17 h 49 min in S3, with estimated draw **~0.45 W**
  (~1.2%/h on that worn battery), **assuming** unplugging at lid close. The estimate
  is conditional; an earlier short sample was too coarse to use as a standby figure.
- Lid-open instant wakes were traced to the shared lid/EC GPE 0x6F and fixed by
  masking LID0 only for lid-open entry. Closed-lid early wakes are not fully resolved.

### Dec 5–6, 2026: closed-lid wake loop and display loss

On Fedora 45 / kernel 7.3.6, the affected boot logged **1,054** matched
kernel S3 entry/exit pairs. **1,051** returned in under 10 seconds with the
lid still closed. Each ended with the rescan helper exhausting all six
attempts (`xhci=1 pci=18`). The three longer cycles (~93 seconds, 33 minutes,
and 80 minutes between entry and exit) all restored both controllers on the
first attempt (`xhci=3 pci=32`). These counts pair the kernel entry/exit with
that cycle's terminal rescan result; they are not a general failure rate.

Logind recorded lid closes at Dec 5 16:16 and Dec 6 00:14 and 12:05 local time,
followed by attempts roughly every 35 seconds during bursts. The overnight
burst persisted until the lid was opened. The hook logged clearing Thunderbolt
L1 before every S3 entry, so an omitted pre-sleep clear does not explain this
incident. The wake IRQ field was blank: the physical wake source remains
unknown. The previously observed shared LID0/EC GPE 0x6F is a lead, not a confirmed
cause of this closed-lid loop.

After the last burst, the LG UltraFine's USB hub/controls and charging worked,
but both Thunderbolt hosts were absent and neither DisplayPort connector had
EDID. Setting LG brightness to 50% succeeded over USB without restoring video.
After a reboot, both hosts and USB controllers returned, `DP-1` connected, and
the user confirmed a working image. That identifies a post-S3 controller
recovery failure, not a GNOME brightness extension failure.

Until a fix is validated, use an attended lid-open suspend or shut down rather
than leaving the machine in unattended lid-close sleep. If video is gone and
both Thunderbolt hosts are missing, save work and reboot rather than changing
brightness or repeating short sleeps. For the next controlled investigation,
capture ACPI GPE counter deltas across a single S3 cycle (including `gpe6F`), the
lid state, wake IRQ and rescan result. Do not disable lid wake globally or change
PCI power policy on the basis of this incident alone.

### Changes after the incident (2026-12-06)

Investigation on the reference machine (Fedora 45, kernel 7.3.6) separated three faults:

| Fault | Evidence | Change | Validation |
|---|---|---|---|
| **DisplayPort alt mode not entered after resume.** Thunderbolt trees present, USB works, but the display enumerates a USB **Billboard** device (`043e:9a4a` TPS65983) and no DP output connects | Reproduced after 2 of 3 resumes on 2026-12-06. Re-initialising the Alpine Ridge controllers (remove upstream ports, rescan) and replugging restored the picture | **Prevention:** `macbook-sleep-hook` schedules `macbook-usbc-display-check resume` about 10 s after every resume. If both trees are back, no DP output is connected and nothing is attached to the Thunderbolt-side xHCIs, it re-initialises once, silently. **Recovery:** a udev rule on any Billboard device runs the same helper, which re-initialises live trees (60 s cooldown; storage-backed sides skipped) and asks for a replug via a desktop notification | Recovery: worked automatically at 12:59 (notification, then replug gave a picture). Prevention: two lid-close/resume cycles, picture on the first plug both times, no Billboard |
| **Trees dead after a short sleep** | One side died after a 6 s RTC sleep; a 61 s lid-closed sleep revived it on the first rescan | None automatic; the Billboard helper's notification tells the user to close the lid for about a minute | 12:54: dead side restored by a 61 s sleep |
| **Closed-lid wake loop** | Not reproduced on 2026-12-06: every lid-closed sleep (26–76 s) woke only on lid open (`gpe6F`). GPEs `32`/`33` fire on every resume and are not the loop's source | Every sleep now logs `post: evidence: slept~Ns lid=… ac=… xhci_before=… gpe: …`, and a warning after 3 consecutive closed-lid sleeps under 20 s. **Precaution:** with the lid closed, SPIT (keyboard/trackpad) wake is disabled for that sleep and restored after; the lid and power button still wake it | Evidence and SPIT handling confirmed on 4 sleeps. Whether the precaution prevents the loop is **unverified** |

The guidance above still stands until the loop's trigger is identified. If it
recurs, `journalctl -t macbook-sleep -g evidence` shows which GPE ended each short sleep.

For the detailed earlier test sequence, see the [original test record](archive/SLEEP-test-record-2026-11-01.md),
[historical research](SLEEP-RESUME-RESEARCH.md) and [phase-directory guide](../sleep/README.md).
Use the rebuild kit for installation, not the historical phase installers.
