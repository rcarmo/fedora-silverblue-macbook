# Repository and evidence map

[Documentation index](README.md) · [Project overview](../README.md)

## Current entry points

| Path | Contents |
|---|---|
| [README](../README.md) | Public overview and reading path; also the source of the exported front page |
| [Current status](../PROGRESS.md) | Reference versions, completed checks and next work |
| [docs](README.md) | Current guides, optional experiment, timeline and historical index |
| [rebuild kit](../rebuild-kit/README.md) | Current configuration/RPMs, installer and checksums |
| [packaging](../packaging/README.md) | Canonical specs, prepared sources, patches, Source0 archives and build notes |
| [sleep](../sleep/README.md) | Historical phase installers, tests and investigation records |
| `wifi/`, `audio/`, `touchbar/` | Topic research and earlier tooling; not alternative installation paths |
| `build/` | Recorded build procedure, prepared inputs and reference build tooling |
| `misc/` | Miscellaneous hardware tests and earlier audit notes |

## Tools

Run from the checkout; read each guide's prerequisites before privileged use.

| Tool | Purpose |
|---|---|
| `tools/audit.sh` | Read-only reference-set consistency audit: source → package → deployment → live files/modules |
| `tools/bt-trace.sh` | Root diagnostic: btmon capture to `tools/logs/` + summary (LE connections, disconnect reasons, input reports); [guide](BLUETOOTH.md#diagnose) |
| `tools/brcmfmac-iovar.py` | Root diagnostic: get/set integer BCM43602 firmware iovars (e.g. `btc_mode`) via brcmfmac vendor DCMD |
| `tools/bt-le-channel-map.py` | Root diagnostic: LE host channel classification around a Wi-Fi channel (tested; did not help) |
| `tools/fetch-bootcamp.sh` | Download and unpack this model's Boot Camp package into `~/Downloads/BootCamp-<product>/` (not in git) |
| `tools/wake-trace.sh` | Root diagnostic: logs ACPI GPE counters (and optional EC/battery debug) during sleep tests to `tools/logs/`; turns debug off on exit |
| `tools/macbook-progress` | Read-only status helper (kernel, deployments, `PROGRESS.md`); copy to `~/.local/bin` |
| `tools/run-s3-test.sh` | Attended **real S3** test; writes a record under `sleep/tests/` |
| `tools/aspm-experiment.py` | Inspect/sample read-only, or explicitly opted-in reversible L1 trial/recovery |
| `packaging/tests/test-touchbar-idle.py` | Mocked worker/input regression test |
| `tools/tests/` | Hardware-free ASPM, power/thermal, LG brightness and maintained-documentation tests |
| `tools/install-lg-brightness.sh` | Install only the LG command, launcher and seat-access rule |
| `rebuild-kit/files/usr/local/sbin/macbook-usbc-display-check` | USB-C DP alt-mode recovery (`resume` mode from the sleep hook; Billboard mode from udev) |
| `rebuild-kit/files/usr/local/sbin/macbook-wifi-btcoex` | Wi-Fi/Bluetooth coexistence `btc_mode=3` via brcmfmac vendor DCMD; started by `macbook-wifi-btcoex.service` from NetworkManager dispatcher `50-macbook-wifi-btcoex` ([why](BLUETOOTH.md)) |
| `rebuild-kit/files/usr/local/sbin/macbook-tb-rtd3` | Experimental Alpine Ridge power-off helper + unit + udev rule; **not enabled** ([why](THUNDERBOLT-POWER.md)) |
| `thunderbolt/tb-rtd3/` | Canonical `macbook_tb_rtd3` module source (packaged in Touch Bar 0.1.20261207) |
| `rebuild-kit/files/usr/local/sbin/macbook-lid-unplug` | Suspends if the charger is removed with the lid closed (`73-macbook-lid-unplug.rules`); pairs with `logind.conf.d/50-macbook-lid-ac.conf` (lock on AC) |
| `rebuild-kit/files/usr/local/sbin/macbook-touchbar-idle` | Power Saver Touch Bar timeout helper (`apply`/`restore`/`sync`), driven by TuneD and udev |
| `tools/upgrade.sh` | Stage an OS update safely: kernel-series gate, kernel-devel unpinning, kit driver swap, staged audit; never reboots; [guide](UPDATES.md) |
| `tools/rebase-fedora45.sh` | Preflight (`--check`) and staged Fedora 45 rebase that swaps in the fc45 driver RPMs; never reboots; [guide](FEDORA-45.md) |
| `tools/install-power-thermals.sh` | Install Power Saver profile (with Power-Saver-only internal TB ASPM L1) and enable fan floor; [guide](POWER-THERMALS.md) |
| `rebuild-kit/files/usr/local/bin/lg-brightness` | Canonical LG brightness CLI/GTK4 fallback; [guide](LG-BRIGHTNESS.md) |
| `extensions/lg-brightness@macbook-fedora-audit/` | GNOME Shell 50 Quick Settings slider and asynchronous controller |
| `tools/install-lg-brightness-extension.sh` | Per-user extension install/enable queue; no root or session restart |
| `tools/check-privacy.py` | Fail if tracked files contain MACs, private IPs, UUIDs or personal names (also run by the tests) |

Nothing installed on the host needs this checkout to remain at its original path.
The configured hooks run from `/usr/local/sbin`, not from the source directory.

## Public vs local evidence

This repository is worked on directly; there is no separate private copy.
Recordings, full journals, raw web/ACPI dumps, kernel tarballs, the RPM build
archive (`packaging/rpms/`), akmods test builds and upstream clones are kept in
the checkout but **gitignored** (see the local-only block in `.gitignore`).
`tools/check-privacy.py` runs in the test suite and rejects MAC addresses,
private IPs, UUIDs and, via the untracked `.privacy-local` file, personal names
such as Wi-Fi networks. The published NVRAM uses a placeholder MAC;
`rebuild-kit/install-files.sh` keeps an installed MAC on reinstall and generates a
random local one on a new machine.

In particular, `tools/logs/` is **local-only**: result pages reproduce the useful
measurements rather than linking to missing raw files. Upstream clones and the
saved Podman container are also not shipped. Some older notes retain historical
paths and hypotheses; their presence does not make them current instructions.

## Reference hardware

MacBookPro13,2; board `Mac-66E35819EE2D0D05`; firmware `529.120.1.0.0`;
Intel Iris 550 graphics; BCM43602 Wi-Fi (subsystem `106b:0157`); Cirrus CS8409
audio; Apple S3X NVMe (`106b:2003`); two Alpine Ridge Thunderbolt 3 controllers.
These identify the tested configuration, not additional supported models.

## Upstream inputs

The prepared package trees record their own provenance. Local ignored clones
were checked out at these commits:

| Input | Upstream | Commit |
|---|---|---|
| T1 Touch Bar | [AJ-dev-i60/t1-touchbar](https://github.com/AJ-dev-i60/t1-touchbar) | `20d65c7b0fe6d05ea9734f869b27384a62de5109` |
| SPI/reference Touch Bar | [roadrunner2/macbook12-spi-driver](https://github.com/roadrunner2/macbook12-spi-driver) | `ddfbc7733542b8474a0e8f593aba91e06542be4f` |
| Apple audio | [davidjo/snd_hda_macbookpro](https://github.com/davidjo/snd_hda_macbookpro) | `89b22ff90b86468b186706861dd18663562defa7` |
| Audio packaging reference | [egorenar/snd-hda-codec-cs8409-akmod](https://github.com/egorenar/snd-hda-codec-cs8409-akmod) | `47cdd3011892baefd0a1cd544901264d36746a22` |

Linux 7.2.13 source archive SHA256:
`08e7b0c4f2dd1971f972da274b5e589a98989390ac56acd7a1a5af922363ea6c`.
The [Touch Bar follow-up](T1-IDLE-AND-ASPM.md) identifies the later idle-fix source.

## Host state, not installation inputs

- `/var/lib/macbook-rebuild-kit-*`: current installer receipts and backups.
- `/var/lib/macbook-sleep-phase1*-*`: historical phase receipts.
- `/var/lib/macbook-wifi-recovery/`, `/var/lib/macbook-usb-runtime-*`: older receipts.
- `/var/lib/macbook-aspm-experiment/`: root-only trial plans, CSVs and undo state.
- `/var/lib/macbook-power-thermals-*`: power/thermal installer receipts and backups.
- `/usr/local/lib/macbook-t1-socw/<kernel>/`: optional old fallback module,
  superseded by the akmod. Its SELinux label must be `modules_object_t` if used.

Do not copy another machine's receipts as recovery state. They describe the
hardware/files present when that particular operation ran.
