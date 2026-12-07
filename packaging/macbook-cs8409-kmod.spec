%global debug_package %{nil}
%global modname macbook-cs8409
%global AkmodsBuildRequires gcc make
Name: %{modname}-kmod
Version: 0.1.20261205
Release: 2%{?dist}
Summary: Experimental Apple CS8409 audio driver for MacBookPro13,2
License: GPL-2.0-only AND GPL-2.0-or-later
URL: https://github.com/davidjo/snd_hda_macbookpro
Source0: %{modname}-%{version}.tar.gz
ExclusiveArch: x86_64
BuildRequires: kmodtool, gcc, make, kernel-devel, redhat-rpm-config
%{expand:%(kmodtool --target %{_target_cpu} --repo fedora --kmodname %{name} %{!?kernels:--akmod} %{?kernels:--for-kernels "%{kernels}"} 2>/dev/null)}

%description
Apple-specific amplifier initialization from pinned community driver 89b22ff.
Bundles two Linux HDA trees, selected by target kernel series: 7.2.13 (hda-7.2,
hardware-validated) and 7.3.6 (hda-7.3, jack-table port). Both share identical
Apple codec sources. No build-time network downloads. Headphones and suspend
behavior remain experimental.

%package common
Summary: Apple CS8409 module precedence and provenance
Provides: %{modname}-kmod-common = %{version}-%{release}
# Block OS updates that bring a kernel these drivers have not been reviewed for: kmodtool's
# akmod %posttrans ignores build failures, so a 7.4 deployment would boot without them.
Conflicts: kernel-core >= 7.4

%description common
Selects the packaged Apple codec module without overwriting Fedora's stock codec.

%prep
%{?kmodtool_check}
%setup -q -n %{modname}-%{version}
for kv in %{?kernel_versions}; do
    # Refuse unreviewed major/minor API changes; add a reviewed tree before upgrading.
    case "${kv%%-*}" in 7.2.*|7.3.*) ;; *) echo "Apple CS8409 source requires review for kernel ${kv%%___*}" >&2; exit 1;; esac
    cp -a . "../_kmod_build_${kv%%___*}"
done

%build
for kv in %{?kernel_versions}; do
    series=$(echo "${kv%%___*}" | cut -d. -f1-2)
    make %{?_smp_mflags} -C "${kv##*___}" M="$(realpath ../_kmod_build_${kv%%___*}/hda-${series})" CFLAGS_MODULE='-DAPPLE_PINSENSE_FIXUP -DAPPLE_CODECS -DCONFIG_SND_HDA_RECONFIG=1 -Wno-unused-variable -Wno-unused-function' modules
done

%install
for kv in %{?kernel_versions}; do
    series=$(echo "${kv%%___*}" | cut -d. -f1-2)
    install -Dpm 0644 "../_kmod_build_${kv%%___*}/hda-${series}/codecs/cirrus/snd-hda-codec-cs8409.ko" "%{buildroot}%{kmodinstdir_prefix}/${kv%%___*}%{kmodinstdir_postfix}/snd-hda-codec-cs8409.ko"
done
install -d %{buildroot}%{_prefix}/lib/depmod.d %{buildroot}%{_prefix}/lib/dracut/dracut.conf.d
printf 'override snd-hda-codec-cs8409 * extra/macbook-cs8409\n' > %{buildroot}%{_prefix}/lib/depmod.d/macbook-cs8409.conf
printf 'add_drivers+=" snd_hda_codec_cs8409 "\n' > %{buildroot}%{_prefix}/lib/dracut/dracut.conf.d/92-macbook-cs8409.conf
%{?akmod_install}

%files common
%license LICENSE
%doc PROVENANCE.md
%{_prefix}/lib/depmod.d/macbook-cs8409.conf
%{_prefix}/lib/dracut/dracut.conf.d/92-macbook-cs8409.conf

%changelog
* Mon Dec 07 2026 Local hardware audit <nobody@localhost> - 0.1.20261205-2
- common: Conflicts kernel-core >= 7.4 so an unreviewed kernel series blocks the OS
  update instead of booting without the driver. No source change.

* Sat Dec 05 2026 Local hardware audit <nobody@localhost> - 0.1.20261205-1
- Add Linux 7.3.6 HDA tree (hda-7.3) selected for 7.3.x kernels (Fedora 44 updates, Fedora 45).
- Port Apple jack-table helpers to the 7.3 linked-list jacktbl; 7.2 code path unchanged.

* Sun Nov 01 2026 Local hardware audit <nobody@localhost> - 0.1.20261101-1
- Add .probe to Apple ops (re-probe); re-run Apple boot setup on resume after system sleep.

* Sat Oct 31 2026 Local hardware audit <nobody@localhost> - 0.1.20261031-2
- Use literal module filename in depmod override; verify selection against stock.
* Sat Oct 31 2026 Local hardware audit <nobody@localhost> - 0.1.20261031-1
- Bundle pinned Apple driver plus Linux 7.2.13 HDA source and adapted header.
