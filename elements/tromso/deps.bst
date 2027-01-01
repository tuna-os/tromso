kind: stack
description: Tromso-specific additions over KDE Linux base (mirrors dakota/elements/bluefin/deps.bst)

depends:
  # KDE Linux base provides Plasma, Frameworks, Qt6, Apps, kernel, systemd, bootc,
  # pipewire, networkmanager, polkit, mesa, podman, skopeo, sshd, etc.
  # Only list what Aurora adds *on top* of the base image here.

  # dosfstools: mkfs.fat required by bootc install to-disk for EFI partition
  - freedesktop-sdk.bst:components/dosfstools.bst

  # dconf: needed by dconf-update.service and KDE/GNOME settings infrastructure
  - gnome-build-meta.bst:core-deps/dconf.bst

  # accountsservice: required by SDDM to list users and manage user sessions
  - gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/accountsservice.bst

  # System configuration: dbus units, system users, sshd, networkd DHCP
  - tromso/system-config.bst

  # containers policy.json: required by bootc at runtime to accept images
  # (containers-common puts this in 'sysconf' split which tromso-runtime excludes)
  - tromso/containers-config.bst

  # Qt6 libraries install to /usr/lib, so add a runtime ld.so.conf.d drop-in
  # to make them visible to SDDM and other dynamically linked Qt binaries.
  - tromso/ldconfig-paths.bst

  # kernel.kexec_load_disabled = 1 (mirrors dakota bluefin/kexec-disable.bst)
  - tromso/kexec-disable.bst

  # /home is a directory on the read-only root: bind /var/home onto it
  # (mirrors dakota bluefin/bindmounts.bst)
  - tromso/bindmounts.bst

  # Upstream layer parity:
  # Bluefin common shared payload -> common -> Brew -> image overlay.
  - tromso/bluefin-common.bst
  # The automatic updater. Its units come from the common layer.
  - tromso/uupd.bst

  # Common config layer (vendored from get-aurora-dev/common)
  - tromso/common.bst
  - tromso/brew.bst
  - tromso/tailscale.bst
  - tromso/image-overlay.bst
  - tromso/multimedia-overrides.bst
  - tromso/fcitx5-cluster.bst

  # Fonts for SDDM and desktop text rendering. These were previously added in
  # 89d117f0a to fix tofu boxes in the graphical stack.
  - kde-linux-deps/noto-fonts.bst
  - kde-linux-deps/noto-cjk.bst
  - freedesktop-sdk.bst:components/dejavu-fonts.bst
  - freedesktop-sdk.bst:components/liberation-fonts.bst
  - freedesktop-sdk.bst:components/noto-emoji.bst
  - tromso/kde-linux-noto-fontconfig.bst

  # System infrastructure (hardware enablement)
  - tromso/hardware-enablement.bst

  # Boot splash: plymouth (auto-included in the initramfs by kde-build-meta's
  # 50-plymouth module once /usr/bin/plymouth exists) + KDE Linux breeze-bgrt
  # theme. Gives a branded splash and a graphical LUKS passphrase prompt.
  - gnome-build-meta.bst:core-deps/plymouth.bst
  - tromso/plymouth-theme.bst

  # Developer tooling (Aurora ships these in addition to base)
  - freedesktop-sdk.bst:components/buildstream2.bst
  - freedesktop-sdk.bst:components/debuginfod.bst
  - freedesktop-sdk.bst:components/bpf-maybe.bst
  - freedesktop-sdk.bst:components/vmlinuxh.bst
  - gnome-build-meta.bst:core/sysprof-app.bst
  - kde-linux-deps/just.bst
  # Dakota uses sudo-rs to preserve the setuid sudo binary in the final image.
  - tromso/sudo-rs.bst

  # Tromso-specific KDE components
  # Orca screen reader: Plasma 6 starts it with Meta+Alt+S
  - gnome-build-meta.bst:core/orca.bst

  - tromso/kcm_ublue.bst
  - tromso/krunner-bazaar.bst

  # Branding rendered from tunaos.toml: fastfetch, /etc/issue, the logo, the
  # splash selection and the runtime check (scripts/render-branding.sh).
  # fastfetch itself comes from kde-buildstream.bst:components/fastfetch.bst
  # via kde/deps.bst.
  - tromso/branding.bst

(?):
# Apple Silicon: firmware handoff and the Stage 2 boot chain.
- aurora == true:
    depends:
      (>):
      - aurora/system.bst
