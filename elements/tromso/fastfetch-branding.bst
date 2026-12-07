kind: manual
description: >-
  TunaOS fastfetch branding: /etc/xdg/fastfetch/config.jsonc with Tromso's
  name as a two-tone lettermark, in the TunaOS layout the bootc images
  generate in tuna-os/tunaOS build_scripts/90-image-info.sh (and tuna-os/ohio
  ships for its BuildStream image). Plain fastfetch finds /etc/xdg itself,
  after the user's own ~/.config/fastfetch, so no alias passes --config.
  The lettermark was rendered with tunaOS scripts/branding/
  make-fastfetch-logos.py's renderer (pyfiglet 1.0.4, ANSI Shadow).

sources:
- kind: local
  path: files/tromso/branding

# The Dakota-pinned freedesktop-sdk's runtime-minimal has no `sh` (brussels
# PR 373 build), so the install commands need buildsystem-make's shell.
build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-make.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    install -Dm644 tromso-fastfetch.txt \
      "%{install-root}%{datadir}/tunaos/fastfetch/tromso.txt"
    install -Dm644 fastfetch.jsonc \
      "%{install-root}%{sysconfdir}/xdg/fastfetch/config.jsonc"
    install -Dm644 tunaos-fastfetch.sh \
      "%{install-root}%{sysconfdir}/profile.d/tunaos-fastfetch.sh"
    install -Dm644 tunaos-fastfetch.fish \
      "%{install-root}%{datadir}/fish/vendor_conf.d/tunaos-fastfetch.fish"
  - "%{install-extra}"

public:
  bst:
    split-rules:
      runtime:
        (>):
        - '%{datadir}/tunaos/fastfetch/tromso.txt'
        - '%{sysconfdir}/xdg/fastfetch/config.jsonc'
        - '%{sysconfdir}/profile.d/tunaos-fastfetch.sh'
        - '%{datadir}/fish/vendor_conf.d/tunaos-fastfetch.fish'
