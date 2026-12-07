# Thunderbolt controller power-off (experiment, not enabled)

[Documentation index](README.md) · [Power Saver & thermals](POWER-THERMALS.md) · [Known issues](KNOWN-ISSUES.md)

**Result (2026-12-07): about 0.4 W saved, but not safe yet, so not enabled.** The
module and helper are in the repository and the kit, but no profile starts them.

## How it works

Apple's SSDT `TbtOnPCH` cuts power to an Alpine Ridge controller in its root
port's `_PS3` (`RP05` = `00:1c.4`, left; `RP09` = `00:1d.0`, right). It does this only when
`RTBT` and `RUSB` are both 0. macOS clears them with `RTPC(0)` on `NHI0` and on the xHCI;
Linux never does. On top of that, the Linux software connection manager keeps
the NHI active, because only USB4 root switches get runtime PM.

- [`macbook_tb_rtd3`](../thunderbolt/tb-rtd3/) (Touch Bar package 0.1.20261207, patch 0005)
  calls `RTPC`. It also turns the firmware's hotplug Bus Check on a powered-off
  controller into a uevent.
- `macbook-tb-rtd3` unbinds the NHI and lets the USB3 root hub suspend, so the whole
  tree reaches D3. A uevent powers it back on.

```mermaid
stateDiagram-v2
  [*] --> On
  On --> Idle: no USB 3 / TB device, no DP output
  Idle --> On: device attached
  Idle --> Off: idle for 2 checks and on for at least 60 s<br/>RTPC(0), USB3 hub auto, unbind NHI, root port D3
  Off --> On: plug-in (firmware Bus Check, uevent)<br/>RTPC(1), bind NHI, hub on
  Off --> On: sleep hook / display recovery hold
  Idle --> Failed: tree did not suspend
  Failed --> On: next sleep
```

## Measured

| Check | Result |
|---|---|
| Both controllers off vs on (3 alternations, battery) | **10.7–10.8 W vs 11.1–11.2 W**, about 0.35–0.4 W |
| DP alt mode (LG UltraFine 4K) and USB 2.0 with a controller off | Work: they bypass the chip |
| Plug-in while off | Bus Check → power-on in ~0.1 s; USB 3 Ethernet enumerated at 5 Gb/s after ~2.6 s |
| L1 across power cycles | Kept (PCI save/restore) |

## Why it is not enabled

The tests above passed on controllers that had been through a sleep. After a
**cold boot**, the same steps broke both controllers until the next reboot:

- An xHCI runtime suspend dropped its internal link
  (`pciehp: Slot(0): Link Down` → `HC died`).
- Unbinding the NHI left the host router inaccessible (`timeout resetting host
  router`). A later sleep did not recover it.

Gating on "re-initialised by a sleep" did not help, because the failure had
already happened. A safe version would need to understand the boot firmware's
controller state first. The audit now requires every Alpine Ridge NHI to be
bound and this service to be inactive.

Raw notes: `journalctl -t macbook-tb-rtd3`; kernel messages are listed above.
