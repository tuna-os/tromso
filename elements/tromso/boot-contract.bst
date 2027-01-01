kind: manual
description: >-
  The desktop contract that the boot gate reads from the console
  (.github/workflows/boot-gate.yml, tunaOS scripts/corral-boot-gate.sh).
  The unit runs only with the kernel argument tunaos.e2e.

sources:
- kind: local
  path: files/boot-contract

build-depends:
- freedesktop-sdk.bst:public-stacks/runtime-gnu.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - bash ./install.sh "%{install-root}"

public:
  bst:
    split-rules:
      runtime:
        (>):
        - '%{libexecdir}/**'
        - '%{indep-libdir}/systemd/**'
