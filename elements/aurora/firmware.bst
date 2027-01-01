kind: manual
description: |
  Loads an Apple Silicon Mac's own firmware (Wi-Fi, Bluetooth, trackpad,
  sensors) from vendorfw/firmware.cpio on its ESP, where Aurora's installer
  puts it. The image ships no Apple firmware.

# The two shell scripts are nixos-aurora's firmware/ (MIT, adapted from
# asahi-scripts). They extract into /run, so the read-only /usr of a bootc
# image needs no changes.

build-depends:
- core/sandbox-tools.bst

runtime-depends:
- freedesktop-sdk.bst:components/cpio.bst

variables:
  strip-binaries: ''
  systemdsystemdir: '%{indep-libdir}/systemd/system'

config:
  install-commands:
  - |
    libexec="%{install-root}%{libexecdir}/aurora"
    install -Dm755 nixos-aurora/firmware/extract-vendor-firmware.sh "${libexec}/aurora-extract-vendor-firmware"
    install -Dm755 nixos-aurora/firmware/load-vendor-firmware.sh "${libexec}/aurora-load-vendor-firmware"
    install -Dm755 nixos-aurora/firmware/aurora-peripheral-firmware.sh "${libexec}/aurora-peripheral-admission"
    install -Dm644 nixos-aurora/LICENSE "%{install-root}%{project_licensedir}/aurora-firmware/LICENSE"

  - |
    install -Dm644 aurora-blacklist.conf "%{install-root}%{indep-libdir}/modprobe.d/aurora-blacklist.conf"
    install -Dm644 10-aurora.toml "%{install-root}%{indep-libdir}/bootc/kargs.d/10-aurora.toml"
    for unit in aurora-firmware.service aurora-firmware-initrd.service; do
      install -Dm644 "${unit}" "%{install-root}%{systemdsystemdir}/${unit}"
    done
    mkdir -p "%{install-root}%{systemdsystemdir}/multi-user.target.wants" \
      "%{install-root}%{systemdsystemdir}/initrd.target.wants"
    ln -s ../aurora-firmware.service "%{install-root}%{systemdsystemdir}/multi-user.target.wants/"
    ln -s ../aurora-firmware-initrd.service "%{install-root}%{systemdsystemdir}/initrd.target.wants/"

sources:
- kind: tar
  url: github_files:aurora-silicon/nixos-aurora/archive/7efcc422ecb98b4ea6b7c178d1fc5cfe29c17382.tar.gz
  directory: nixos-aurora
  ref: 7042de65eb108d84ffd81c93d902351ee79cc129725903da3747868182da15ca
- kind: local
  path: files/aurora/firmware
