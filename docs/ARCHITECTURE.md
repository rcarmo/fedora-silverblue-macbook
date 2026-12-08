# Architecture

[Documentation index](README.md) · [File map](FILE-MAP.md) · [Sleep](SLEEP.md) · [Power Saver](POWER-THERMALS.md)

Diagrams of the reference MacBookPro13,2 (2016, Apple T1) and of what this repository
installs. PCI bus numbers of the Thunderbolt endpoints change between boots and rescans
(for example `06:00.0` or `2c:00.0` for the left xHCI); the scripts find them by ID.

## Hardware topology

```mermaid
flowchart LR
  CPU["Skylake-U CPU<br/>Iris 550 iGPU 00:02.0"] --> eDP["Retina panel 2560x1600<br/>(no PSR)"]
  CPU --- PCH["Sunrise Point-LP PCH"]
  PCH --> XHC1["00:14.0 xHCI (XHC1)"]
  XHC1 --> T1["usb 1-3: Apple T1 iBridge<br/>Touch Bar, FaceTime camera"]
  XHC1 --> USB2["USB 2.0 lines of all four USB-C ports"]
  PCH --> RP01["00:1c.0 RP01"] --> NVMe["01:00.0 Apple S3X NVMe<br/>(d3cold_allowed=0 for S3)"]
  PCH --> RP12["00:1d.3 RP12"] --> WIFI["02:00.0 BCM43602 Wi-Fi (ARPT)"]
  PCH --> HDA["00:1f.3 HDA"] --> CS["CS8409 codec<br/>speakers, mic, jack"]
  PCH --> SPI["00:1e.3 SPI"] --> KBD["applespi keyboard/trackpad (SPIT, GPE 0x17)"]
  PCH --> UART["00:1e.0 UART"] --> BT["Bluetooth (BLTH)"]
  PCH --> LPC["00:1f.0 LPC"] --> SMC["EC / SMC<br/>fans, lid, AC, battery<br/>GPE 0x07, 0x6F"]
  PCH --> RP05["00:1c.4 RP05"] --> ARL
  PCH --> RP09["00:1d.0 RP09"] --> ARR
  subgraph ARL["Alpine Ridge left: 03:00.0 upstream"]
    L0["04:00.0"] --> LNHI["NHI 8086:15d2"]
    L2["04:02.0"] --> LX["xHCI 8086:15d4<br/>USB 3 of left ports"]
    L1["04:01.0 / 04:04.0"] --> LP["2 left USB-C ports<br/>(TB3 hotplug)"]
  end
  subgraph ARR["Alpine Ridge right: 79:00.0 upstream"]
    R0["7a:00.0"] --> RNHI["NHI 8086:15d2"]
    R2["7a:02.0"] --> RX["xHCI 8086:15d4<br/>USB 3 of right ports"]
    R1["7a:01.0 / 7a:04.0"] --> RP["2 right USB-C ports<br/>(TB3 hotplug)"]
  end
```

- The internal links (root port → upstream bridge, `00.0` → NHI and `02.0` → xHCI) get ASPM L1
  in Power Saver only ([macbook-tb-aspm](POWER-THERMALS.md#thunderbolt-l1-scope)).
- DisplayPort alt mode and USB 2.0 bypass the Alpine Ridge xHCI; USB 3 and Thunderbolt 3 need it.
- GPE 0x6F is shared by LID0, EC, ADP1 and BLTH; GPE 0x32/0x33 are the Thunderbolt hotplug lines.

## Software layers

```mermaid
flowchart TB
  subgraph RPM["Layered RPMs (rebuild-kit/rpms*, built from packaging/)"]
    TBPKG["macbook-t1-touchbar akmod<br/>apple-ibridge, apple-touchbar,<br/>macbook_t1_socw, macbook_tb_rtd3"]
    AUPKG["macbook-cs8409 akmod<br/>snd-hda-codec-cs8409 (hda-7.2 / hda-7.3)"]
  end
  subgraph KIT["rebuild-kit/files (install-files.sh)"]
    SLEEP["systemd-suspend drop-in<br/>macbook-sleep-hook"]
    TBRS["macbook-thunderbolt-remove-rescan"]
    TUNED["TuneD ppd.conf +<br/>macbook-powersave profile"]
    ASPM["macbook-tb-aspm (watch)"]
    TBIDLE["macbook-touchbar-idle"]
    FAN["macbook-fan-floor"]
    USBC["macbook-usbc-display-check<br/>+ 72 rule, 99 runtime rule"]
    LID["logind 50-macbook-lid-ac<br/>macbook-lid-unplug + 73 rule"]
    WIFI["Wi-Fi NVRAM + modprobe/dracut"]
    BTC["macbook-wifi-btcoex<br/>(NM dispatcher, btc_mode 3)"]
    RTD3["macbook-tb-rtd3 (experiment, not enabled)"]
  end
  subgraph TOOLS["tools/"]
    AUDIT["audit.sh"]
    S3["run-s3-test.sh"]
    TRACE["wake-trace.sh"]
    REBASE["rebase-fedora45.sh"]
    UPG["upgrade.sh"]
  end
  SLEEP --> TBRS
  SLEEP -->|"SOCW 0/1"| TBPKG
  SLEEP -->|"clear / re-apply L1"| ASPM
  SLEEP -->|"+10 s"| USBC
  TUNED -->|"starts in Power Saver"| ASPM
  TUNED -->|"starts in Power Saver"| TBIDLE
  RTD3 -.->|"RTPC"| TBPKG
  AUDIT -.->|"checks"| RPM
  AUDIT -.->|"checks"| KIT
```

## Power profiles

```mermaid
stateDiagram-v2
  [*] --> Balanced
  Balanced --> PowerSaver: GNOME Power Saver
  Performance --> PowerSaver: GNOME Power Saver
  PowerSaver --> Balanced: TuneD rollback
  PowerSaver --> Performance: TuneD rollback
  Balanced --> Performance
  Performance --> Balanced
  state PowerSaver {
    [*] --> Applied
    Applied: RAPL 8/15 W, CPU max_perf 55, iGPU 650 MHz, HDA 5 s
    Applied --> Services
    Services: macbook-tb-aspm watch (L1, re-check 60 s)<br/>macbook-touchbar-idle (60 s)
  }
  note right of Balanced
    Firmware defaults; L1 off.
    The fan floor runs in every profile.
  end note
```

## Suspend and resume

```mermaid
sequenceDiagram
  participant L as logind
  participant H as macbook-sleep-hook
  participant T as TB remove/rescan
  participant K as Kernel / firmware
  L->>H: pre (systemd-suspend)
  H->>H: mem_sleep=deep, NVMe d3cold_allowed=0 (abort if not)
  H->>H: unbind Wi-Fi
  H->>H: Power Saver: clear TB L1
  H->>T: pre: remove both TB upstream ports
  H->>H: wake masks: XHC1 off, LID0 off if lid open, SPIT off if lid closed
  H->>K: SOCW(0) to T1, then S3
  K-->>H: resume
  H->>K: SOCW(1) to T1 first
  H->>T: post: rescan (retries)
  H->>H: re-apply L1, rebind Wi-Fi, restore wake masks
  H->>H: log evidence (sleep length, lid, AC, GPE deltas)
  H-->>H: +10 s: macbook-usbc-display-check resume
  H->>H: re-send Touch Bar mode
```

## Lid and power policy

```mermaid
stateDiagram-v2
  [*] --> Open
  Open --> ClosedAC: lid closed on AC
  Open --> Asleep: lid closed on battery
  ClosedAC: Locked, screen off, awake<br/>(the SMC wakes S3 within ~4 s on AC)
  ClosedAC --> Asleep: charger removed (macbook-lid-unplug, 20 s)
  ClosedAC --> Open: lid opened
  Asleep: Deep S3
  Asleep --> Open: lid opened, key or power button
  Asleep --> Asleep: early wake with the lid closed, logind re-suspends
```

## USB-C display recovery

```mermaid
flowchart TD
  B["USB Billboard device appears<br/>(no DP alt mode)"] --> C{"DP output connected?"}
  C -->|yes| N["Nothing to do"]
  C -->|no| T{"Both Alpine Ridge trees present?"}
  T -->|no| S["Notify: sleep about a minute, then replug"]
  T -->|yes| R{"Re-initialised in the last 60 s?"}
  R -->|yes| P["Notify: replug"]
  R -->|no| I["Remove both TB upstream ports, rescan<br/>(skip a side with mounted storage)"] --> P
  RES["~10 s after every resume"] --> Q{"Nothing attached and no DP output?"}
  Q -->|yes| I2["Silent re-initialisation"]
  Q -->|no| N
```

## Fan floor

```mermaid
stateDiagram-v2
  direction LR
  S0: Step 0 - 1250/1350 RPM (stock)
  S1: Step 1 - 1850/2000
  S2: Step 2 - 2350/2540
  S3: Step 3 - 2950/3190
  S4: Step 4 - 3600/3900
  [*] --> S0
  S0 --> S1: skin 36.5 / fin 46.5 / CPU 56 C
  S1 --> S2: skin 38 / fin 49 / CPU 62 C
  S2 --> S3: skin 39.5 / fin 52.5 / CPU 68 C
  S3 --> S4: skin 41 / fin 56 / CPU 75 C
  S4 --> S3: cooler by the hysteresis (1.5-4 C)
  S3 --> S2: cooler
  S2 --> S1: cooler
  S1 --> S0: cooler
```

Only the minimum is raised; the SMC stays in automatic mode and can always go faster.
