# Fedora Silverblue on a 2016 MacBook Pro with Touch Bar

Drivers, configuration and reproducible notes for **MacBookPro13,2**: the
13-inch, four-port 2016 MacBook Pro with an **Apple T1**, not a T2.

The reference machine runs **Fedora Silverblue 45** (45.20261205.0, kernel
**7.3.6-300.fc45**, GNOME 51). Touch Bar, speakers and microphone, dual-band Wi-Fi,
deep suspend, USB-C/Thunderbolt and a Mac-specific Power Saver work with the
included setup. Full hardware acceptance passed on **2026-12-05**.

> **Experimental; tested on one machine.** Read the [safety rules](docs/KNOWN-ISSUES.md)
> before installing. Only the Fedora/kernel combinations below are supported; other
> MacBook models (including T2 Macs) are not validated by this project.

## Supported Fedora and kernel versions

The out-of-tree **audio** driver is the limiting factor. It bundles reviewed Linux
HDA source per kernel series and **refuses to build** for an unreviewed series.
The Touch Bar driver builds against the installed kernel headers.

| Fedora Silverblue | Kernel | Driver packages | Status |
|---|---|---|---|
| **45** | **7.3.x** (validated: 7.3.6-300.fc45, 7.3.8-300.fc45) | `rebuild-kit/rpms-fc45/`: audio 0.1.20261205, Touch Bar 0.1.20261207 | ✅ **Hardware-validated** 2026-12-05: audio, Touch Bar, S3, USB-C, Power Saver, GNOME 51 extension (Touch Bar 0.1.20261207 booted and audited 2026-12-07) |
| 44 | 7.2.x (validated: 7.2.13, 7.2.15) | `rebuild-kit/rpms/`: audio 0.1.20261205, Touch Bar 0.1.20261207 | ✅ **Hardware-validated** Nov–Dec 2026 with audio 0.1.20261101 and Touch Bar 0.1.20261110. 0.1.20261205's 7.2 path compiles to identical code; Touch Bar 0.1.20261207 adds only an unused module (build-validated on 7.2.13/7.2.15) |
| 44 | 7.3.x (current F44 default, e.g. 7.3.6-200.fc44) | `rebuild-kit/rpms/` (same as above) | ⚠️ **Build-validated only.** Same driver source as the validated F45 build; not hardware-tested on F44's kernel build |
| 46+ / any | **7.4 or newer** | – | ❌ **Unsupported.** The audio package rejects 7.4+ until a new HDA tree is reviewed. [Hold the kernel](docs/KERNEL-HOLD.md) or wait for a port |
| 43 or older | 7.1 or older | – | ❌ Not supported by these packages |

Other components:

| Component | Supported |
|---|---|
| GNOME Shell (LG brightness extension) | 50 (Fedora 44) and 51 (Fedora 45) |
| TuneD (Power Saver profile) | 2.28 (Fedora 44) and 2.29 (Fedora 45) |
| Firmware | Apple EFI 529.120.1.0.0 (the only version tested) |
| Hardware | MacBookPro13,2 only |

Moving an existing install between releases: [Fedora 45 rebase](docs/FEDORA-45.md)
(scripted, check-first). Upgrading Fedora 44 without leaving 7.2.x:
[kernel hold](docs/KERNEL-HOLD.md).

## Start here

| I want to… | Read |
|---|---|
| Install the working setup | [Installation guide](docs/CLEAN-INSTALL.md) |
| Check support and limitations | [Known issues and safety](docs/KNOWN-ISSUES.md) |
| Move an existing install to Fedora 45 | [Fedora 45 readiness and rebase](docs/FEDORA-45.md) |
| Understand suspend/resume | [Sleep guide](docs/SLEEP.md) |
| Make Power Saver effective / keep it cool | [Power Saver & thermals](docs/POWER-THERMALS.md) |
| See how the hardware and scripts fit together | [Architecture diagrams](docs/ARCHITECTURE.md) |
| Install OS updates safely | [Updating the system](docs/UPDATES.md) |
| Control LG UltraFine brightness in GNOME | [Quick Settings extension + CLI](docs/LG-BRIGHTNESS.md) |
| See the latest verified state | [Current status](PROGRESS.md) |
| Rebuild the drivers | [Packaging guide](packaging/README.md) |
| Browse the evidence and history | [Documentation index](docs/README.md) |

## Hardware status

Last verified **2026-12-05** on Fedora 45 / kernel 7.3.6-300.fc45:

| Area | Status | Notes |
|---|---|---|
| Keyboard / trackpad | Working | Stock `applespi`; intermittent phantom-click reports remain unresolved |
| Touch Bar | Working | Local T1 driver: keys, Fn layer, idle blank/restore, after S3 |
| Speakers | Working | Local CS8409 driver (Apple amp init); left/right confirmed, also after S3 |
| Microphone | Working | About −28 dBFS speech over a −60 dBFS floor; a click as capture opens |
| Headphone jack | Untested | |
| Wi-Fi (BCM43602) | Working, 2.4 + 5 GHz | Board NVRAM required; **no WPA3-Personal** (firmware); 5 GHz verified on F44 |
| Deep suspend (S3) | Working on battery | On AC the SMC wakes S3 within seconds, so a closed lid on AC only locks ([details](docs/SLEEP.md#usb-c-display-and-the-closed-lid-wake-loop-dec-2026)) |
| USB-C / Thunderbolt | Working on both sides | LG UltraFine picture, USB and brightness; DP loss after resume is handled automatically ([details](docs/SLEEP.md#usb-c-display-and-the-closed-lid-wake-loop-dec-2026)). Docks not validated |
| Power Saver | Working | Mac-specific TuneD profile (RAPL 8/15 W, CPU/iGPU caps), Thunderbolt L1 with a 60 s watch, Touch Bar 60 s |
| Fans | Working | Stock SMC control plus a stepped minimum-speed floor; never manual mode |
| Camera | Working in Firefox | GNOME Camera crashed on F44; not re-tested on F45 |
| Bluetooth | Working (LE mouse validated) | Needs Wi-Fi coexistence `btc_mode=3` (installed); default mode starves Bluetooth on 2.4 GHz ([details](docs/BLUETOOTH.md)) |
| Touch ID | Unsupported | |

The [rebuild kit](rebuild-kit/README.md) contains the driver RPMs per Fedora release
and the working configuration. Follow the [installation guide](docs/CLEAN-INSTALL.md)
in order; its version check and recovery preparation are part of the procedure.

## Power

- **S3 standby:** an overnight estimate was about **0.45 W**, conditional on the
  charger being unplugged at lid close. Not a guaranteed figure. See the [sleep guide](docs/SLEEP.md).
- **Power Saver:** stock Fedora Power Saver is largely a no-op on this Mac (no ACPI
  platform profile; RAPL left at 100/125 W). The kit adds a `macbook-powersave`
  TuneD profile. It caps the package at 10 W sustained / 15 W burst, CPU at 55%
  and the iGPU at 650 MHz, blanks the Touch Bar after 60 s, and enables **ASPM L1
  on the six internal Thunderbolt links**: about **1.6 W** less in a short trial.
  L1 is cleared before each suspend and re-applied after resume. Balanced and
  Performance keep firmware defaults. Validated with S3 and USB-C hotplug on F45.
- **Cooling:** an SMC fan floor raises the minimum fan speed in steps from skin,
  heatsink and CPU temperatures; the SMC keeps automatic control.
  [Details and measurements](docs/POWER-THERMALS.md).

## Repository contents

- [`rebuild-kit/`](rebuild-kit/README.md): installable configuration, driver RPMs (`rpms/` for F44, `rpms-fc45/` for F45) and checksums.
- [`packaging/`](packaging/README.md): driver sources (audio carries `hda-7.2/` and `hda-7.3/` trees), patches, specs and build instructions.
- [`tools/`](docs/FILE-MAP.md): consistency audit, attended S3 test, Fedora 45 rebase, power/thermal installer, ASPM diagnostics.
- [`extensions/`](extensions/): optional GNOME Shell 50/51 LG brightness slider; [installation](docs/LG-BRIGHTNESS.md).
- [`docs/`](docs/README.md): current guides, experiment results and historical references.
- `sleep/`, `wifi/`, `audio/`, `touchbar/`: detailed investigations, not alternative install guides.

Recordings, full journals, raw downloads, ACPI dumps and other machine-specific
evidence stay local (gitignored) and are not published; notes that name them say so.

## Credits and licensing

Built on [AJ-dev-i60/t1-touchbar](https://github.com/AJ-dev-i60/t1-touchbar),
[davidjo/snd_hda_macbookpro](https://github.com/davidjo/snd_hda_macbookpro),
[BCM43602 NVRAM research](https://bugzilla.kernel.org/show_bug.cgi?id=193121),
[omarchy's Thunderbolt suspend work](https://github.com/omacom/omarchy/pull/11570),
[simbilim's T1 work](https://github.com/simbilim/omarchy-macbookpro13-3-t1), and
[mikeypdev's T1 idle/power follow-up](https://github.com/mikeypdev/macbook-t1-suspend).

Original scripts and documentation: MIT. Driver sources and RPMs: GPL-2.0;
upstream notices are retained. See [LICENSE](LICENSE) for the licensing overview
and the individual driver source trees for their licences.
