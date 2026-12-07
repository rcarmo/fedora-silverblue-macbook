// SPDX-License-Identifier: GPL-2.0
/*
 * macbook_tb_rtd3 — Apple Alpine Ridge Thunderbolt runtime power control (MacBookPro13,2).
 *
 * Apple's SSDT "TbtOnPCH" cuts power to an Alpine Ridge controller in its root port's
 * _PS3 (RP05 = 00:1c.4, RP09 = 00:1d.0) only when RTBT and RUSB are both 0. macOS clears
 * them via RTPC(0) on UPSB.DSB0.NHI0 (Thunderbolt) and UPSB.DSB2.XHC2/XHC3 (USB); Linux
 * never does. Measured 2026-12-07: ~0.35-0.4 W for both controllers; DisplayPort alt mode
 * and USB 2.0 keep working with the controller off.
 *
 * While a controller is off, plugging something in makes the firmware raise its hotplug
 * GPE (0x32/0x33), which sends Bus Check to NHI0. This module turns such a notification
 * into a KOBJ_CHANGE uevent on /sys/module/macbook_tb_rtd3 with MACBOOK_TB_RTD3=wake and
 * PORT=RP05|RP09, so user space (macbook-tb-rtd3) can power the controller back on.
 * The firmware also notifies NHI0 right after the controller is powered off; notifications
 * are only forwarded when the root port has been runtime-suspended for more than 2 s.
 *
 * Parameters (root only):
 *   rp05, rp09   write 0/1: evaluate NHI0.RTPC(v) and the xHCI's RTPC(v) for that port
 *                read: "RTBT=<n> RUSB=<n>"
 *   wake_events  forwarded wake notifications (read-only)
 * Nothing is evaluated at load. Unload restores RTPC(1) on both ports.
 */
#define pr_fmt(fmt) KBUILD_MODNAME ": " fmt

#include <linux/acpi.h>
#include <linux/dmi.h>
#include <linux/ktime.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/pci.h>
#include <linux/pm_runtime.h>

#define ECHO_NS (2ULL * NSEC_PER_SEC)

struct tb_port {
	const char *name;	/* RP05 / RP09 */
	const char *xhci;	/* xHCI ACPI child of the upstream bridge */
	acpi_handle rp, nhi, xhc;
	bool rp_h, nhi_h, xhc_h;	/* notify handler installed */
};

static struct tb_port ports[] = {
	{ .name = "RP05", .xhci = "UPSB.DSB2.XHC2" },
	{ .name = "RP09", .xhci = "UPSB.DSB2.XHC3" },
};

static DEFINE_MUTEX(rtpc_lock);
static unsigned int wake_events;
module_param(wake_events, uint, 0444);
MODULE_PARM_DESC(wake_events, "Hotplug notifications forwarded as wake uevents");

static acpi_handle handle(const char *rp, const char *rel)
{
	char path[64];
	acpi_handle h;

	snprintf(path, sizeof(path), "\\_SB.PCI0.%s%s%s", rp, rel ? "." : "", rel ? rel : "");
	return ACPI_SUCCESS(acpi_get_handle(NULL, path, &h)) ? h : NULL;
}

static int rtpc(struct tb_port *p, u64 v)
{
	union acpi_object arg = { .integer = { .type = ACPI_TYPE_INTEGER, .value = v } };
	struct acpi_object_list args = { .count = 1, .pointer = &arg };
	acpi_handle targets[2] = { p->nhi, p->xhc };
	int i, ret = 0;

	mutex_lock(&rtpc_lock);
	for (i = 0; i < 2; i++) {
		acpi_status st = targets[i] ?
			acpi_evaluate_object(targets[i], "RTPC", &args, NULL) : AE_NOT_FOUND;

		if (ACPI_FAILURE(st)) {
			pr_warn("%s %s RTPC(%llu): %s\n", p->name, i ? "xHCI" : "NHI0", v,
				acpi_format_exception(st));
			ret = -EIO;
		}
	}
	mutex_unlock(&rtpc_lock);
	pr_info("%s RTPC(%llu)%s\n", p->name, v, ret ? " failed" : "");
	return ret;
}

/* True if the root port is runtime-suspended and has been for longer than ECHO_NS. */
static bool port_sleeping(struct tb_port *p)
{
	struct pci_dev *pdev = p->rp ? acpi_get_pci_dev(p->rp) : NULL;
	bool asleep = false;

	if (!pdev)
		return false;
	if (pm_runtime_suspended(&pdev->dev)) {
		u64 since = READ_ONCE(pdev->dev.power.accounting_timestamp);

		asleep = ktime_get_mono_fast_ns() - since > ECHO_NS;
	}
	pci_dev_put(pdev);
	return asleep;
}

static void notify(acpi_handle h, u32 event, void *ctx)
{
	struct tb_port *p = ctx;
	char port_env[16];
	char *envp[] = { "MACBOOK_TB_RTD3=wake", port_env, NULL };

	if (h == p->rp || (event != ACPI_NOTIFY_BUS_CHECK && event != ACPI_NOTIFY_DEVICE_CHECK)) {
		pr_debug("%s: notify 0x%x ignored\n", p->name, event);
		return;
	}
	if (!port_sleeping(p)) {
		pr_debug("%s: notify 0x%x while powered or just powered off: ignored\n", p->name, event);
		return;
	}
	snprintf(port_env, sizeof(port_env), "PORT=%s", p->name);
	wake_events++;
	pr_info("%s: hotplug while powered off (notify 0x%x): requesting power-on\n", p->name, event);
	kobject_uevent_env(&THIS_MODULE->mkobj.kobj, KOBJ_CHANGE, envp);
}

static int show(struct tb_port *p, char *buf)
{
	unsigned long long t = 99, u = 99;

	if (p->rp) {
		acpi_evaluate_integer(p->rp, "RTBT", NULL, &t);
		acpi_evaluate_integer(p->rp, "RUSB", NULL, &u);
	}
	return sysfs_emit(buf, "RTBT=%llu RUSB=%llu\n", t, u);
}

static int set_port(const char *val, struct tb_port *p)
{
	unsigned int v;

	if (kstrtouint(val, 0, &v) || v > 1)
		return -EINVAL;
	return rtpc(p, v);
}

static int set05(const char *val, const struct kernel_param *kp) { return set_port(val, &ports[0]); }
static int get05(char *buf, const struct kernel_param *kp) { return show(&ports[0], buf); }
static int set09(const char *val, const struct kernel_param *kp) { return set_port(val, &ports[1]); }
static int get09(char *buf, const struct kernel_param *kp) { return show(&ports[1], buf); }
static const struct kernel_param_ops ops05 = { .set = set05, .get = get05 };
static const struct kernel_param_ops ops09 = { .set = set09, .get = get09 };
module_param_cb(rp05, &ops05, NULL, 0600);
MODULE_PARM_DESC(rp05, "RP05 controller: write 0/1 to evaluate RTPC; read RTBT/RUSB");
module_param_cb(rp09, &ops09, NULL, 0600);
MODULE_PARM_DESC(rp09, "RP09 controller: write 0/1 to evaluate RTPC; read RTBT/RUSB");

static bool install(acpi_handle h, struct tb_port *p)
{
	return h && ACPI_SUCCESS(acpi_install_notify_handler(h, ACPI_SYSTEM_NOTIFY, notify, p));
}

static const struct dmi_system_id ids[] = {
	{ .matches = { DMI_MATCH(DMI_SYS_VENDOR, "Apple Inc."),
		       DMI_MATCH(DMI_PRODUCT_NAME, "MacBookPro13,2") } },
	{}
};

static void remove_handlers(void)
{
	int i;

	for (i = 0; i < ARRAY_SIZE(ports); i++) {
		struct tb_port *p = &ports[i];

		if (p->nhi_h)
			acpi_remove_notify_handler(p->nhi, ACPI_SYSTEM_NOTIFY, notify);
		if (p->xhc_h)
			acpi_remove_notify_handler(p->xhc, ACPI_SYSTEM_NOTIFY, notify);
		p->nhi_h = p->xhc_h = false;
	}
}

static int __init tb_rtd3_init(void)
{
	int i;

	if (!dmi_check_system(ids))
		return -ENODEV;
	for (i = 0; i < ARRAY_SIZE(ports); i++) {
		struct tb_port *p = &ports[i];

		p->rp = handle(p->name, NULL);
		p->nhi = handle(p->name, "UPSB.DSB0.NHI0");
		p->xhc = handle(p->name, p->xhci);
		if (!p->rp || !p->nhi || !p->xhc) {
			pr_err("%s: ACPI objects missing (rp=%d nhi=%d xhci=%d)\n", p->name,
			       !!p->rp, !!p->nhi, !!p->xhc);
			remove_handlers();
			return -ENODEV;
		}
		p->nhi_h = install(p->nhi, p);
		p->xhc_h = install(p->xhc, p);
		pr_info("%s: hotplug notify handlers nhi=%d xhci=%d\n", p->name, p->nhi_h, p->xhc_h);
	}
	return 0;
}

static void __exit tb_rtd3_exit(void)
{
	int i;

	remove_handlers();
	for (i = 0; i < ARRAY_SIZE(ports); i++)
		rtpc(&ports[i], 1);
}

module_init(tb_rtd3_init);
module_exit(tb_rtd3_exit);
MODULE_DESCRIPTION("Apple Alpine Ridge Thunderbolt runtime power control (MacBookPro13,2)");
MODULE_LICENSE("GPL");
