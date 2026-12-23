kind: stack
description: KDE Aurora OS dependencies

depends:
# Base OS stack from freedesktop-sdk
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/util-linux-full.bst
# linux.bst omitted: kernel modules come from kde-linux-system/initramfs/signed-modules.bst
# (which has linux.bst as a build-dep). Adding it here causes overlap errors.
- freedesktop-sdk.bst:components/wireless-regdb-bin.bst
- freedesktop-sdk.bst:components/systemd.bst
- freedesktop-sdk.bst:components/dbus.bst
- freedesktop-sdk.bst:components/dracut.bst
# os-release removed: provided by oci/integration/os-release.bst
- freedesktop-sdk.bst:components/shadow.bst
- freedesktop-sdk.bst:components/tzdata.bst
- freedesktop-sdk.bst:components/iproute2.bst
- freedesktop-sdk.bst:components/udisks.bst
- freedesktop-sdk.bst:vm/base-filesystem.bst
- freedesktop-sdk.bst:vm/config/journald.bst
- freedesktop-sdk.bst:vm/config/networkd.bst
- freedesktop-sdk.bst:vm/config/resolved.bst
# useradd-default removed: provided by freedesktop-sdk.bst:vm/config/useradd-ostree.bst
- freedesktop-sdk.bst:vm/config/flathub.bst
- freedesktop-sdk.bst:components/usbutils.bst
- freedesktop-sdk.bst:components/hosts.bst
- freedesktop-sdk.bst:components/flatpak.bst
- freedesktop-sdk.bst:components/nsswitch-config.bst

# KDE Plasma Desktop
- kde/org.kde.plasma.desktop.bst
- kde/config/plasma.bst

# KDE Applications
- kde/org.kde.apps.bst

# KDE Qt-adjacent libraries
- kde/libs/qcoro.bst
- kde/libs/qtkeychain-qt6.bst
- kde/libs/poppler-qt6.bst

# bootc for image-based updates
- kde-linux-deps/bootc.bst

# Audio
- freedesktop-sdk.bst:components/pipewire-daemon.bst
- freedesktop-sdk.bst:components/wireplumber.bst
- kde-linux-deps/pipewire-jack.bst

# Network — provided by core-deps/NetworkManager.bst via plasma-nm/networkmanager-qt transitive deps
# (using freedesktop-sdk version here would cause a duplicate-file overlap)

# Security
- freedesktop-sdk.bst:vm/config/sudo.bst
- freedesktop-sdk.bst:components/polkit.bst

# Graphics
- freedesktop-sdk.bst:vm/mesa-default.bst
- freedesktop-sdk.bst:components/vulkan-icd-loader.bst
- freedesktop-sdk.bst:components/libheif.bst
- freedesktop-sdk.bst:components/libjxl.bst
- freedesktop-sdk.bst:components/libavif.bst

# Storage
- freedesktop-sdk.bst:components/btrfs-progs.bst

# Containers
- freedesktop-sdk.bst:components/podman.bst
- freedesktop-sdk.bst:components/skopeo.bst
- kde-linux-deps/distrobox.bst
- kde-linux-deps/toolbox.bst

# Networking tools
- freedesktop-sdk.bst:components/iproute2.bst
- freedesktop-sdk.bst:components/iputils.bst

# Firewall
- kde-linux-deps/nftables.bst
- kde-linux-deps/firewalld.bst
- kde-buildstream.bst:components/ufw.bst

# VPN plugins (NetworkManager)
- kde-linux-deps/NetworkManager-openvpn.bst
- kde-linux-deps/NetworkManager-openconnect.bst
- kde-linux-deps/NetworkManager-vpnc.bst
- kde-linux-deps/NetworkManager-l2tp.bst
- kde-linux-deps/NetworkManager-pptp.bst
- kde-linux-deps/NetworkManager-sstp.bst
- kde-linux-deps/NetworkManager-strongswan.bst

# Shell and text tools
- freedesktop-sdk.bst:components/bash-completion.bst
- freedesktop-sdk.bst:components/bash-config.bst
- freedesktop-sdk.bst:components/jq.bst
- freedesktop-sdk.bst:components/less.bst
- freedesktop-sdk.bst:components/nano.bst
- freedesktop-sdk.bst:components/vim.bst
- freedesktop-sdk.bst:components/man-db.bst
- freedesktop-sdk.bst:components/man-pages.bst
- freedesktop-sdk.bst:components/plocate.bst
- freedesktop-sdk.bst:components/procps.bst

# Git
- freedesktop-sdk.bst:components/git.bst
- freedesktop-sdk.bst:components/git-lfs.bst

# Firmware
- freedesktop-sdk.bst:components/linux-firmware.bst
- freedesktop-sdk.bst:components/sof-firmware.bst

# SSH
- freedesktop-sdk.bst:components/openssh-systemd.bst

# Sync
- freedesktop-sdk.bst:components/rsync.bst

# Hardware
- kde-linux-deps/android-udev-rules.bst
- kde-linux-deps/iio-sensor-proxy.bst
- kde-linux-deps/nvme-cli.bst
- kde-linux-deps/uinput.bst
- kde-buildstream.bst:components/switcheroo-control.bst
- kde-buildstream.bst:components/efibootmgr.bst
- freedesktop-sdk.bst:components/kmod.bst
- freedesktop-sdk.bst:components/tpm2-tss.bst
- freedesktop-sdk.bst:components/sbsigntools-maybe.bst
- freedesktop-sdk.bst:components/ccid.bst
- freedesktop-sdk.bst:components/libva.bst
- kde-buildstream.bst:components/powertop.bst
- kde-linux-deps/solaar.bst
- kde-buildstream.bst:components/ydotool.bst
- kde-buildstream.bst:components/libratbag.bst
# Runtime dependencies of libratbag that upstream omits
- freedesktop-sdk.bst:components/json-c.bst
- freedesktop-sdk.bst:components/json-glib.bst
- freedesktop-sdk.bst:components/libevdev.bst
- freedesktop-sdk.bst:components/libgudev.bst
- freedesktop-sdk.bst:components/libunistring.bst
- kde-linux-deps/steam-devices.bst
- kde-buildstream.bst:components/pam-u2f.bst
- kde-buildstream.bst:components/yubikey-manager.bst
# Runtime dependencies of yubikey-manager that upstream omits
- freedesktop-sdk.bst:components/python3-click.bst
- freedesktop-sdk.bst:components/python3-cryptography.bst
- freedesktop-sdk.bst:components/libfido2.bst
- kde-linux-deps/python-fido2.bst
- kde-linux-deps/python-keyring.bst
- kde-linux-deps/python-pskc.bst
- kde-linux-deps/pyscard.bst
- kde-buildstream.bst:components/acsccid.bst
- kde-linux-deps/usb-modeswitch.bst
- kde-linux-deps/usbmuxd.bst
# Local on purpose: upstream builds without the "stable" quirks
- kde-linux-deps/udev-hid-bpf.bst
# Intel GPU media/video acceleration
- kde-linux-deps/libvpl.bst
- kde-linux-deps/vpl-gpu-rt.bst
# YubiKey full-disk encryption support
- kde-linux-deps/yubico-c.bst
- kde-linux-deps/yubico-c-client.bst
- kde-linux-deps/yubikey-personalization.bst
- kde-linux-deps/yubikey-full-disk-encryption.bst
# OpenRazer daemon (userspace; no DKMS kernel modules)
- kde-linux-deps/python-daemonize.bst
- kde-buildstream.bst:components/python-pyudev.bst
- kde-linux-deps/python-setproctitle.bst
- kde-linux-deps/openrazer-daemon.bst

# Filesystem support
# ntfs-3g omitted: modern kernels have ntfs3 built-in (5.15+)
- kde-linux-deps/btrfsmaintenance.bst
- freedesktop-sdk.bst:components/e2fsprogs.bst
- freedesktop-sdk.bst:components/dosfstools.bst
- freedesktop-sdk.bst:components/xfsprogs.bst
- freedesktop-sdk.bst:components/erofs-utils.bst
- freedesktop-sdk.bst:components/f2fs-tools.bst
- freedesktop-sdk.bst:components/lvm2.bst
- kde-linux-deps/udisks2-btrfs.bst

# Printing and scanning
- kde-linux-deps/sane-backends.bst
- kde-linux-deps/sane-airscan.bst
- kde-buildstream.bst:components/cups-browsed.bst
- kde-buildstream.bst:components/ipp-usb.bst
# Upstream installs only the simplified Gutenprint PPDs, and adds escputil and
# the sample images. The old local recipe installed only the full PPDs.
- kde-buildstream.bst:components/gutenprint.bst
- kde-linux-deps/hplip.bst

# VM support
- kde-linux-deps/virtiofsd.bst
- kde-linux-deps/swtpm.bst
- kde-linux-deps/spice-vdagent.bst
- freedesktop-sdk.bst:components/libarchive.bst  # provides unzip (bsdunzip)

# Network utilities
- kde-linux-deps/dnsmasq.bst
- kde-buildstream.bst:components/iw.bst
- kde-linux-deps/nss-mdns.bst

# Bluetooth (BlueDevil, KDE Plasma)
- freedesktop-sdk.bst:components/bluez.bst

# Wayland utilities
- kde-linux-deps/wl-clipboard.bst
- freedesktop-sdk.bst:components/xwayland.bst

# Realtime audio privileges
- kde-linux-deps/realtime-privileges.bst

# Zram swap
- kde-linux-deps/zram-generator.bst

# Console
- kde-linux-deps/kmscon.bst

# Shell
- kde-linux-deps/fish.bst
- kde-linux-deps/zsh.bst

# Zsh plugins
- kde-buildstream.bst:components/zsh-autosuggestions.bst
- kde-buildstream.bst:components/zsh-syntax-highlighting.bst
- kde-buildstream.bst:components/zsh-history-substring-search.bst
- kde-buildstream.bst:components/zsh-completions.bst

# Flathub
- kde-linux-deps/flathub-config.bst

# System config
- kde-linux-deps/journald-config.bst
- kde-linux-deps/nm-connectivity-config.bst
- kde-linux-deps/wpa-supplicant-config.bst

# Noise suppression
- kde-linux-deps/noise-suppression-for-voice.bst

# KDE Plasma extras
- kde/plasma/plasma-vault.bst

# Printing
- freedesktop-sdk.bst:components/cups-daemon.bst

# Network filesystems
- kde-linux-deps/nfs-utils.bst

# Power management (x86 Intel thermal daemon, tuned PPD proxy)
- kde-linux-deps/upower.bst
- kde-buildstream.bst:components/thermald.bst
- kde-linux-deps/tuned-ppd.bst

# CLI tools (KDE Linux parity)
- kde-buildstream.bst:components/lsof.bst
- kde-buildstream.bst:components/tree.bst
- kde-linux-deps/alsa-utils.bst
- kde-buildstream.bst:components/inotify-tools.bst
- kde-linux-deps/espeak-ng.bst
- kde-buildstream.bst:components/drm-info.bst
- kde-buildstream.bst:components/fastfetch.bst
# Runtime dependencies of fastfetch that upstream omits (dbus, libva and
# vulkan-icd-loader are listed above). It loads them with dlopen.
- freedesktop-sdk.bst:components/libdrm.bst
- freedesktop-sdk.bst:components/sqlite.bst
- freedesktop-sdk.bst:components/wayland.bst
- kde-buildstream.bst:components/lshw.bst
- kde-buildstream.bst:components/wireguard-tools.bst
- kde-buildstream.bst:components/udftools.bst
- kde-buildstream.bst:components/cpupower.bst

# VM guest integration
- kde-linux-deps/qemu-guest-agent.bst

# XDG portal backends
# Upstream builds the GTK backend with the Settings, AppChooser and Lockdown
# portals, which the old local recipe disabled. Tromsø accepts them on purpose:
# plasma-workspace's kde-portals.conf asks for "Settings=kde;gtk;". The KDE
# backend stays first for Settings and stays the default for AppChooser. It has
# no Lockdown, so xdg-desktop-portal falls back to the GTK one.
- kde-buildstream.bst:components/xdg-desktop-portal-gtk.bst

# Archive format support (Ark)
# arj disabled: needs 9 Arch security patches + custom build system, low priority
- kde-buildstream.bst:components/lzop.bst
- kde-buildstream.bst:components/lrzip.bst
- kde-buildstream.bst:components/unrar.bst

# Document conversion
- kde-buildstream.bst:components/catdoc.bst

# Backup tools
- kde-buildstream.bst:components/bup.bst

# Encrypted filesystems
- kde-linux-deps/encfs.bst
- kde-linux-deps/cryfs.bst
# Upstream also installs the gocryptfs-xray inspection tool
- kde-buildstream.bst:components/gocryptfs.bst

# Filesystem tools
- freedesktop-sdk.bst:components/exfat-progs.bst
- kde-buildstream.bst:components/fatresize.bst
- kde-buildstream.bst:components/quota-tools.bst

# Android tools (ADB/fastboot)
- kde-buildstream.bst:components/android-tools.bst
# Runtime dependencies of android-tools that upstream omits (e2fsprogs is
# listed under "Filesystem support"). It links its bundled libusb statically.
- freedesktop-sdk.bst:components/protobuf.bst
- freedesktop-sdk.bst:components/abseil-cpp.bst
- freedesktop-sdk.bst:components/brotli.bst
- freedesktop-sdk.bst:components/lz4.bst
- freedesktop-sdk.bst:components/zstd.bst
- freedesktop-sdk.bst:bootstrap/pcre2.bst

# Audio encoding/decoding
- kde-buildstream.bst:components/libopusenc.bst
- kde-buildstream.bst:components/opus-tools.bst

# Spell checking and location
- freedesktop-sdk.bst:components/hunspell.bst
- freedesktop-sdk.bst:components/geoclue.bst

# RAW image support (Gwenview/digiKam)
- kde-linux-deps/libraw.bst

# Image codecs (HDR/JPEG XR)
# Upstream builds openexr without the exr* command-line tools (exrheader,
# exrinfo and others). Tromsø drops them on purpose: the image needs only the
# library.
- kde-buildstream.bst:components/openexr.bst
- kde-linux-deps/jxrlib.bst

# OCR support (Tesseract)
# Upstream builds leptonica with GIF, JPEG 2000, TIFF and WebP support and its
# command-line programs, and tesseract with the training tools. The old local
# recipes had none of these.
- kde-buildstream.bst:components/leptonica.bst
- kde-linux-deps/tesseract-data-eng.bst
- kde-buildstream.bst:components/tesseract.bst

# Fonts
- kde-linux-deps/noto-fonts-emoji.bst

# Spell check dictionaries
- kde-linux-deps/hunspell-en_us.bst

# Desktop integration (system tray, app menus)
- kde-linux-deps/libdbusmenu-gtk3.bst
- kde-linux-deps/ayatana-ido.bst
- kde-linux-deps/libayatana-indicator.bst
- kde-buildstream.bst:components/appmenu-gtk-module.bst
- kde-linux-deps/libappindicator-gtk3.bst

# AppImage support
- kde-linux-deps/squashfuse.bst
- kde-linux-deps/libappimage.bst

# KDE developer tools
- kde/apps/gammaray.bst

(?):
- arch == "aarch64":
    depends:
      (>):
      - kde-linux-deps/deps-aarch64.bst
- arch == "x86_64":
    depends:
      (>):
      - kde-linux-deps/microcode.bst
      - freedesktop-sdk.bst:components/ovmf-maybe.bst
