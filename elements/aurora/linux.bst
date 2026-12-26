kind: manual
description: |
  Aurora Silicon's Linux kernel for Apple Silicon (aarch64 only). Replaces
  components/linux.bst when built with `-o aurora true`; see docs/aurora.md.

# The commit and the config are the pair Aurora ships: linux-aurora in
# fedora-aurora and nixos-aurora pins this commit, and its resolved config
# comes from alarm-aurora at the commit below (nixos-aurora
# kernel/provenance.json). Bump both together, with patches/aurora/bindgen and
# the boot chain (aurora/aura.bst, aurora/uboot.bst) from the same release.

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-make.bst
- freedesktop-sdk.bst:components/bc.bst
- freedesktop-sdk.bst:components/bison.bst
- freedesktop-sdk.bst:components/cpio.bst
- freedesktop-sdk.bst:components/flex.bst
- freedesktop-sdk.bst:components/gzip.bst
- freedesktop-sdk.bst:components/llvm.bst
- freedesktop-sdk.bst:components/openssl.bst
- freedesktop-sdk.bst:components/pahole.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:components/rsync.bst
- freedesktop-sdk.bst:components/rust.bst
- freedesktop-sdk.bst:components/rust-src.bst
- freedesktop-sdk.bst:components/util-linux.bst
- freedesktop-sdk.bst:components/zstd.bst
- aurora/bindgen.bst

variables:
  indep-libdir: '%{prefix}/lib'
  # Modules are stripped by kbuild (INSTALL_MOD_STRIP=1); leave the rest alone.
  strip-binaries: ''
  optimize-debug: false
  # Aurora builds with LLVM. The release string is <version>-aurora.
  kmake: >-
    make LLVM=1 ARCH=arm64 LOCALVERSION=-aurora
    BINDGEN=%{libexecdir}/aurora/bindgen

environment:
  # compile.h has a hardcoded timestamp; seed it for reproducibility.
  KBUILD_BUILD_TIMESTAMP: 'Thu Nov 10 15:00:00 UTC 2011'
  KBUILD_BUILD_USER: 'tomjon'
  RUSTC_BOOTSTRAP: '1'
  MAXJOBS: "%{max-jobs}"

environment-nocache:
- MAXJOBS

config:
  configure-commands:
  - |
    cp alarm-aurora/packages/linux-aurora/config .config
    scripts/kconfig/merge_config.sh -m .config arch/arm64/configs/asahi.config ohio.config
    %{kmake} olddefconfig
    %{kmake} rustavailable

  # Every line of ohio.config has to survive olddefconfig.
  - |
    bad=0
    while read -r line; do
      case "${line}" in
        CONFIG_*=*)
          grep -qxF "${line}" .config || { echo "Missing ${line}" >&2; bad=1; }
          ;;
        "# CONFIG_"*" is not set")
          symbol=${line#\# }
          if grep -q "^${symbol%% *}=" .config; then
            echo "Still set: ${symbol%% *}" >&2
            bad=1
          fi
          ;;
      esac
    done <ohio.config
    [ "${bad}" = 0 ]

  build-commands:
  - |
    %{kmake} -j"${MAXJOBS}" Image modules dtbs

  install-commands:
  - |
    release=$(%{kmake} -s kernelrelease)
    moddir="%{install-root}%{indep-libdir}/modules/${release}"
    install -Dm644 arch/arm64/boot/Image "${moddir}/vmlinuz"
    install -Dm644 vmlinux "${moddir}/vmlinux"
    install -Dm644 System.map "${moddir}/System.map"
    install -Dm644 .config "${moddir}/config"
    ZSTD_CLEVEL=19 %{kmake} -j1 INSTALL_MOD_PATH="%{install-root}%{prefix}" INSTALL_MOD_STRIP=1 modules_install
    %{kmake} -j1 INSTALL_DTBS_PATH="${moddir}/dtbs" dtbs_install
    test -s "${moddir}/dtbs/apple/t8103-j274.dtb"
    # update-aura reads the trees from dtb, and the DT ABI generation from
    # dtb-abi (fedora-aurora packages/kernel-aurora/dtb-abi: bump with the
    # kernel).
    ln -s dtbs "${moddir}/dtb"
    echo 1 >"${moddir}/dtb-abi"

  # Headers for out-of-tree module builds, as in core/linux-fdsdk.bst.
  - |
    release=$(%{kmake} -s kernelrelease)
    targetdir="%{install-root}%{prefix}/src/linux-${release}"
    rm "%{install-root}%{indep-libdir}/modules/${release}"/build
    for file in Makefile Module.symvers .config arch/arm64/include arch/arm64/Makefile scripts include; do
      install -d "$(dirname "${targetdir}/${file}")"
      cp -aT "${file}" "${targetdir}/${file}"
    done
    ln -sr "${targetdir}" "%{install-root}%{indep-libdir}/modules/${release}/build"

  - |
    %{install-extra}

public:
  bst:
    split-rules:
      devel:
        (>):
        - '%{indep-libdir}/modules/*/System.map'
        - '%{indep-libdir}/modules/*/vmlinux'
    overlap-whitelist:
    - "%{project_licensedir}"
    - "%{project_licensedir}/**"

sources:
- kind: tar
  url: github_files:aurora-silicon/linux/archive/ecd83d78d58a70bf88fe002b3defbcd6675d9f55.tar.gz
  ref: 410f563dafabc590f09942070bb5637940709626e5034b404d5b456bb82d0b9b
- kind: tar
  url: github_files:aurora-silicon/alarm-aurora/archive/8b219fd11d2f1e77aca7a91eed7c8860e6cd1268.tar.gz
  directory: alarm-aurora
  ref: 14f5127e875bef5a07a75787009405ba4021991143794a6da4f324e728a5631a
- kind: local
  path: files/aurora/linux/ohio.config
