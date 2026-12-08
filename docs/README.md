# Documentation

This project documents one **MacBookPro13,2** installation: Fedora Silverblue **45**
(kernel 7.3.6, reference since 2026-12-05) and **44** (kernels 7.2.13/7.2.15). The
[support matrix](../README.md#supported-fedora-and-kernel-versions) lists what is validated. Start with the current guides below, not the investigation scripts.

## Install and use

1. [Known issues and safety](KNOWN-ISSUES.md) — hardware coverage, kernel limits and recovery rules.
2. [Installation guide](CLEAN-INSTALL.md) — ordered clean-install procedure.
3. [Rebuild kit](../rebuild-kit/README.md) — what the installer and packages contain.
4. [Sleep guide](SLEEP.md) — everyday behavior, attended testing and caveats.
5. [Current status](../PROGRESS.md) — installed versions and the next checks.
6. [LG UltraFine brightness](LG-BRIGHTNESS.md) — GNOME Quick Settings extension, CLI/GTK fallback, narrow device access and tested scope.

## Power and thermals

- [Power Saver & thermals](POWER-THERMALS.md) — Mac-specific TuneD profile, Power-Saver-only internal Thunderbolt L1 (with a 60 s watch), SMC fan floor and audit findings.
- [Bluetooth](BLUETOOTH.md) — LE devices need the Wi-Fi coexistence fix (`btc_mode=3`).
- [Updating the system](UPDATES.md) — `tools/upgrade.sh`, the 7.4 kernel guard and what not to do on Silverblue.
- [Architecture](ARCHITECTURE.md) — Mermaid diagrams: hardware topology, software layers, power profiles, suspend/resume, lid policy, USB-C recovery, fan floor.
- [Thunderbolt controller power-off](THUNDERBOLT-POWER.md) — ~0.4 W experiment; not enabled (cold-boot failure).
- [ASPM results](ASPM-RESULTS.md) — the original short L1 measurement and its limits.
- [ASPM procedure](ASPM-EXPERIMENT.md) — the reversible A/B/A measurement tool.

## Maintain or understand the implementation

- [Driver packaging](../packaging/README.md) — rebuild/versioning procedure and the audio kernel gate.
- [Kernel hold](KERNEL-HOLD.md) — upgrade the OS while keeping the newest 7.2.x kernel for audio.
- [Fedora 45 readiness](FEDORA-45.md) — 7.3 audio port, fc45 packages, GNOME 51/TuneD 2.29 review and the staged rebase.
- [Touch Bar idle fix](T1-IDLE-AND-ASPM.md) — patch provenance and hardware acceptance.
- [File map](FILE-MAP.md) — sources, tools, evidence locations and upstream commits.
- [Timeline](TIMELINE.md) — milestones rather than a live troubleshooting log.

## Historical research and evidence

These explain how the current setup was reached. Proposals, failed tests and old
commands are preserved as evidence, **not instructions to apply today**.

- [Original sleep research](SLEEP-RESUME-RESEARCH.md) — hypotheses and phased plan before the fix.
- [Older upstream model notes](model-notes.md) — Fedora 27 / kernel 4.14-era reference, not current instructions.
- [Sleep investigation directory](../sleep/README.md) — phase installers and test records.
- [Archived progress snapshot](archive/PROGRESS-snapshot-2026-11-10.md) — detailed deployment/sleep chronology.
- [Original sleep test table](archive/SLEEP-test-record-2026-11-01.md).
- [Earlier packaging notes](archive/PACKAGING-notes-2026-11-10.md).
- [Full initial log](archive/PROGRESS-full-log-2026-11-01.md) and
  [sleep-work log](archive/PROGRESS-log-2026-11-01-sleep-work.md).

Full journals, recordings, ACPI dumps, raw downloads and some build/test
artifacts are local-only (gitignored) and not published. A quoted filesystem path can refer to local-only
evidence; it is not necessarily a missing installation dependency. Published
sources, current RPMs, configuration and checksum manifests remain available.
