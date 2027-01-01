kind: manual
description: |
  Aurora Silicon's U-Boot for Apple Silicon (aarch64 only). Part of Stage 2,
  which aurora-update-boot composes (docs/aurora.md).

# Recipe: fedora-aurora packages/uboot-aurora. .scmversion carries the source
# commit's time and hash in the form Aurora's updater orders U-Boot images by.

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-make.bst
- freedesktop-sdk.bst:components/bc.bst
- freedesktop-sdk.bst:components/bison.bst
- freedesktop-sdk.bst:components/dtc.bst
- freedesktop-sdk.bst:components/flex.bst
- freedesktop-sdk.bst:components/gnutls.bst
- freedesktop-sdk.bst:components/openssl.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:components/python3-pyelftools.bst
- freedesktop-sdk.bst:components/python3-setuptools.bst
- freedesktop-sdk.bst:components/swig.bst
- freedesktop-sdk.bst:components/util-linux.bst

variables:
  strip-binaries: ''

environment:
  # The commit's time, so the version banner names the source, not the build.
  SOURCE_DATE_EPOCH: '1798040304'
  MAXJOBS: "%{max-jobs}"

environment-nocache:
- MAXJOBS

config:
  build-commands:
  - |
    printf -- '-aurora-src.%s-g%.12s\n' "$(date -u -d "@${SOURCE_DATE_EPOCH}" +%Y%m%d%H%M%S)" e4210140203277a7bed9546da5e958fd53d15e81 >.scmversion
    make O=build apple_m1_defconfig
    make O=build -j"${MAXJOBS}"

  install-commands:
  - |
    install -Dm644 build/u-boot-nodtb.bin "%{install-root}%{indep-libdir}/aurora-boot/u-boot-nodtb.bin"
    install -Dm644 Licenses/gpl-2.0.txt "%{install-root}%{project_licensedir}/u-boot-aurora/gpl-2.0.txt"

  - |
    %{install-extra}

sources:
- kind: tar
  url: github_files:aurora-silicon/u-boot/archive/e4210140203277a7bed9546da5e958fd53d15e81.tar.gz
  ref: 7d49b02b40573837d2fa39c6f8602642e473f07becc6b7cabde9a61c524a47eb
