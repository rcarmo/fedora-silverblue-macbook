# Updating the system

[Documentation index](README.md) · [Kernel hold](KERNEL-HOLD.md) · [Rebuild kit](../rebuild-kit/README.md)

**Recommended:** stage updates with the helper, which also audits the result:

```bash
pkexec /usr/bin/bash "$PWD/tools/upgrade.sh" --check   # preview the plan
pkexec /usr/bin/bash "$PWD/tools/upgrade.sh"           # stage + audit; reboot when ready
```

It previews the update and refuses kernel series the drivers have not been reviewed for (7.2.x
and 7.3.x are accepted). In the same transaction it returns locally pinned `kernel-devel(-matched)`
RPMs to the repository package and swaps in newer driver pairs from the kit. It then runs
`tools/audit.sh` on the staged deployment. It never reboots.

**GNOME Software / plain `rpm-ostree upgrade` are also safe:** both driver `-common` packages
(Release 2) declare `Conflicts: kernel-core >= 7.4`. An update that brings an unreviewed kernel
series therefore fails to resolve and the system stays on its working deployment. Without that
guard, kmodtool's akmod step ignores build failures and would boot without audio or Touch Bar.

When Fedora moves to 7.4: hold the kernel ([kernel hold](KERNEL-HOLD.md)) until reviewed driver
packages exist, then update with the helper.

**Wi-Fi roaming policy:** keep `/etc/modprobe.d/90-macbook-wifi-roaming.conf`
(`options brcmfmac roamoff=1`) and the `brcmfmac.roamoff=1` kernel argument.
Normal updates inherit `/etc` and kernel arguments. The helper now checks both
before staging, and its post-stage audit checks the target argument and installed
fallback. After reboot, verify the live module value too. Plain rpm-ostree/GNOME
Software updates do not run the repository audit automatically.
[Scope, verification and rollback](../wifi/ROAMING.md).

**Do not change layered packages on an old base** (for example `rpm-ostree install` weeks after
the last update). rpm-ostree re-resolves `kernel-devel-matched`, which fails once the repositories
drop the booted kernel's build. Combine layer changes with an upgrade (the helper does this), or
see [locally pinned kernel-devel](KERNEL-HOLD.md#locally-pinned-kernel-devel-since-2026-12-07).

Validated 2026-12-07: 45.20261205.0 / 7.3.6 → **45.20261207.0 / 7.3.8** with the helper. It
unpinned kernel-devel, installed Release 2 drivers, the staged and booted audits passed with 0
failures, and all five driver modules matched independent test builds.
