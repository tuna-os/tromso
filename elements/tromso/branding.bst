kind: manual
description: >-
  Tromso's branding from tunaos.toml ([[sibling_images]] tromso, [project],
  [defaults.branding]): fastfetch and its lettermark, /etc/issue, the
  project logo under os-release LOGO, plymouthd.defaults (the splash that
  branding.plymouth names) and the runtime branding check with its boot unit.
  scripts/render-branding.sh renders files/branding/generated/rootfs/ with
  tunaOS's scripts/branding/render-sibling-branding.py at the commit in
  branding/tunaos.pin; nothing here is written by hand.

sources:
- kind: local
  path: files/branding/generated/rootfs

build-depends:
- freedesktop-sdk.bst:public-stacks/runtime-gnu.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - cp -a . "%{install-root}/"

public:
  bst:
    split-rules:
      runtime:
        (>):
        - '%{sysconfdir}/**'
        - '%{datadir}/**'
        - '%{libexecdir}/**'
        - '%{indep-libdir}/systemd/**'
