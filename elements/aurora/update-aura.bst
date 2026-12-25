kind: manual
description: |
  Aurora's update-aura, which composes Stage 2 (boot.bin) and writes it to the
  ESP at boot, plus the front that lets it read a bootc system
  (files/aurora/bootbin). See docs/aurora.md.

# The updater comes from Aurora's own package, pinned by digest, so that every
# one of its safety checks runs unchanged. Bump it with aurora/aura.bst and
# aurora/uboot.bst from the same release. files/aurora/bootbin is a copy of
# tuna-os/tunaOS build_scripts/asahi/{aurora-bootbin,install-aurora-bootbin.sh}
# at fa6397d2e (tunaOS#6173); change it there and copy it here.
# The front goes once Aurora's updater reads a bootc system itself (the change
# to send Aurora is tunaOS docs/upstream-drafts/aurora-ostree-boot-bin.md).
# Left out of the package: the kernel-install plugins (bootc runs no
# kernel-install here), the desktop notice and the Secure Boot signing hook.

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:components/grep.bst
# bsdtar reads the RPM; it loads the bzip2, xz and zstd libraries.
- freedesktop-sdk.bst:components/libarchive.bst
- freedesktop-sdk.bst:components/bzip2.bst
- freedesktop-sdk.bst:components/xz.bst
- freedesktop-sdk.bst:components/zstd.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

runtime-depends:
- freedesktop-sdk.bst:bootstrap/bash.bst
- freedesktop-sdk.bst:bootstrap/coreutils.bst
# dtc and fdtget
- freedesktop-sdk.bst:components/dtc.bst
- freedesktop-sdk.bst:components/grep.bst
- freedesktop-sdk.bst:components/python3.bst
# findmnt, lsblk, blockdev, flock, mountpoint; mount and umount are in -full
- freedesktop-sdk.bst:components/util-linux.bst
- freedesktop-sdk.bst:components/util-linux-full.bst

variables:
  strip-binaries: ''

config:
  install-commands:
  - |
    mkdir unpacked
    bsdtar -xf update-aura.rpm -C unpacked
    put() {
      install -Dm"$1" "unpacked/$2" "%{install-root}/$2"
    }
    put 755 usr/bin/update-aura
    put 755 usr/libexec/aurora/bootchain.py
    put 755 usr/libexec/aurora/aurora-stage2-commit
    put 644 usr/libexec/aurora/mount-system-esp.sh
    put 644 etc/sysconfig/update-aura
    for unit in aurora-stage2-commit.service aurora-stage2-guard.service aurora-stage2-guard.timer; do
      put 644 "usr/lib/systemd/system/${unit}"
    done
    install -Dm644 unpacked/usr/share/licenses/update-aura/LICENSE \
      "%{install-root}%{project_licensedir}/update-aura/LICENSE"

  - |
    DESTDIR="%{install-root}" bash install-aurora-bootbin.sh

  # As the package's preset enables them.
  - |
    units="%{install-root}/usr/lib/systemd/system"
    mkdir -p "${units}/multi-user.target.wants" "${units}/timers.target.wants"
    ln -s ../aurora-stage2-commit.service "${units}/multi-user.target.wants/"
    ln -s ../aurora-stage2-guard.timer "${units}/timers.target.wants/"

  - |
    %{install-extra}

sources:
- kind: remote
  url: github_files:aurora-silicon/fedora-aurora/releases/download/testing-f45-20261224.2/update-aura-20261124-37.fc45.aurora.noarch.rpm
  filename: update-aura.rpm
  ref: 5f2152bd7d50b2b6974d827caff55bc39705f7e0de7061871edb14e4a4cd5c96
- kind: local
  path: files/aurora/bootbin
