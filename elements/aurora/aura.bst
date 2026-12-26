kind: manual
description: |
  Aura, Aurora Silicon's m1n1 fork, built as the ESP Stage 2 (aarch64 only).
  Stage 1 is what Aurora's installer puts on the Mac from macOS; this image
  does not ship or touch it.

# Recipe: fedora-aurora packages/aura (Stage 2 only). The commit is the tree of
# the Stage 2 Aurora ships with the kernel in aurora/linux.bst: the release tag
# plus its J614s camera patch. update-aura orders Stage 2 by this version, so a
# tree or label older than what Aurora's installer put on the ESP would leave
# that boot.bin in place. Crates come from rust/Cargo.lock; core and alloc for the
# bare-metal target are built from rust-src (BUILDSTD=1).

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-make.bst
- freedesktop-sdk.bst:components/gzip.bst
- freedesktop-sdk.bst:components/llvm.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:components/rust.bst
- freedesktop-sdk.bst:components/rust-src.bst

variables:
  strip-binaries: ''

environment:
  RUSTC_BOOTSTRAP: '1'
  MAXJOBS: "%{max-jobs}"

environment-nocache:
- MAXJOBS

config:
  build-commands:
  # build-std resolves the standard library's own crates too; rust-src ships
  # them in its vendor directory.
  - |
    if [ -d /usr/lib/rustlib/src/rust/vendor ]; then
      for crate in /usr/lib/rustlib/src/rust/vendor/*; do
        dest=".vendored-crates/std-${crate##*/}"
        [ -e "${dest}" ] || cp -r "${crate}" "${dest}"
      done
    fi
    make -j"${MAXJOBS}" BUILDSTD=1 RELEASE=1 CHAINLOADING=1 ESP_STAGE2=1 \
      USE_CLANG=1 BUILTIN_LOGO=aurora AURA_VERSION_TAG=v1.0.0b23.2-1-g831207e2

  install-commands:
  - |
    install -Dm644 build/aura.bin "%{install-root}%{indep-libdir}/aurora-boot/aura.bin"
    # This aura has no monitor (aura#77). The marker tells update-aura to
    # write m1n1/boot-ctxr.bin on M4 and later Macs, as Aurora's package does;
    # the kernel needs CONFIG_ARM64_CTXR_EXECMEM for it.
    install -Dm644 /dev/null "%{install-root}%{datadir}/aura/monitor-free"
    mkdir -p "%{install-root}%{project_licensedir}/aura"
    cp -r LICENSE 3rdparty_licenses "%{install-root}%{project_licensedir}/aura/"

  - |
    %{install-extra}

sources:
- kind: tar
  url: github_files:aurora-silicon/aura/archive/831207e294be9edcb620e0fd289715a64e04e491.tar.gz
  ref: fdf8846b9b5f2afcc39bbeb914afcefbb1f140bdbbd5d30008bef719202a60d8
- kind: cargo2
  url: crates:crates
  cargo-lock: rust/Cargo.lock
  ref:
  - kind: registry
    name: bitflags
    version: 2.13.0
    sha: b4388bee8683e3d04af747c73422af53102d2bd24d9eadb6cbc100baef4b43f8
  - kind: registry
    name: block-buffer
    version: 0.10.4
    sha: 3078c7629b62d3f0439517fa394996acacc5cbc91c5a20d8c658e77abd503a71
  - kind: registry
    name: cfg-if
    version: 1.0.5
    sha: 4e7648175b45a9a48536d676f68d918270699102aa8dab5496df06904c914600
  - kind: registry
    name: cpufeatures
    version: 0.2.17
    sha: 59ed5838eebb26a2bb2e58f6d5b5316989ae9d08bab10e0e6d103e656d1b0280
  - kind: registry
    name: crypto-common
    version: 0.1.7
    sha: 78c8292055d1c1df0cce5d180393dc8cce0abec0a7102adb6c7b1eef6016d60a
  - kind: registry
    name: digest
    version: 0.10.7
    sha: 9ed9a281f7bc9b7576e61468ba615a66a5c8cfdff42420a70aa82701a3b1e292
  - kind: registry
    name: ed25519-compact
    version: 2.6.1
    sha: 9547879431a90e352a35863a54416d92898a787b9af09e6ae2e09a96bd78be80
  - kind: git
    name: fatfs
    version: 0.4.0
    repo: github:aurora-silicon/fatfs
    commit: 7d505fbfa37a945af5549517f47c1d2e87a8333e
    query:
      rev: 7d505fbfa37a945af5549517f47c1d2e87a8333e
  - kind: registry
    name: generic-array
    version: 0.14.7
    sha: 85649ca51fd72272d7821adaf274ad91c288277713d9c18820d8499a7ff69e9a
  - kind: registry
    name: libc
    version: 0.2.191
    sha: 65cd87c9a6d60536580b316ad985726104730a5151c99845f2490428ef91240a
  - kind: registry
    name: log
    version: 0.4.33
    sha: 0ceec5bc11778974d1bcb055b18002eba7f4b3518b6a0081b3af5f21666da9ad
  - kind: registry
    name: sha1_smol
    version: 1.0.1
    sha: bbfa15b3dddfee50a0fff136974b3e1bde555604ba463834a7eb7deb6417705d
  - kind: registry
    name: sha2
    version: 0.10.9
    sha: a7507d819769d01a365ab707794a4084392c824f54a7a6a7862f8c3d0892b283
  - kind: registry
    name: typenum
    version: 1.20.1
    sha: b6f5e870be6c3b371b77fe0ee0bafb859fa4964b4404c27de1d380043c4dda20
  - kind: registry
    name: uuid
    version: 1.23.4
    sha: bf80a72845275afea99e7f2b434723d3bc7e38470fcd1c7ed39a599c73319a53
  - kind: registry
    name: version_check
    version: 0.9.5
    sha: 0b928f33d975fc6ad9f86c8f283853ad26bdd5b10b7f1542aa2fa15e2289105a
