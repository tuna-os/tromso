kind: meson
description: >-
  wpctl of WirePlumber with the OGC patch: Steam cannot clear the default audio
  device

# The patch changes wpctl only. It is not in the junction queue, because there it
# gives wireplumber.bst a new cache key, and with it Qt and KDE (docs/OGC.md).
# This element builds WirePlumber again and installs only wpctl, over the one of
# the junction. Keep the two refs equal to
# freedesktop-sdk.bst:components/wireplumber.bst. CI checks this:
# scripts/check-ogc-wireplumber-refs.py.

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst
- freedesktop-sdk.bst:components/_private/git-minimal.bst
- freedesktop-sdk.bst:components/doxygen.bst
- freedesktop-sdk.bst:components/flex.bst
- freedesktop-sdk.bst:components/gobject-introspection.bst
- freedesktop-sdk.bst:components/hotdoc.bst
- freedesktop-sdk.bst:components/lua.bst
- freedesktop-sdk.bst:components/systemd.bst

depends:
- freedesktop-sdk.bst:components/glib.bst
- freedesktop-sdk.bst:components/pipewire.bst
- freedesktop-sdk.bst:components/pygobject.bst
- freedesktop-sdk.bst:components/systemd-libs.bst
- freedesktop-sdk.bst:components/wireplumber.bst

variables:
  meson-local: >-
    -Dsystem-lua=true
    -Delogind=disabled
    -Ddoc=disabled

public:
  bst:
    overlap-whitelist:
    - '%{bindir}/wpctl'
    - '%{debugdir}%{bindir}/wpctl.debug'

config:
  install-commands:
  # `meson install` fixes the run path of the binary. Only wpctl is kept.
  - DESTDIR="${PWD}/staged" meson install -C %{build-dir} --no-rebuild
  - install -Dm755 -t '%{install-root}%{bindir}' "staged%{bindir}/wpctl"
  - '%{install-extra}'

sources:
# Tag 0.5.18 of pipewire/wireplumber.
- kind: git_repo
  url: freedesktop:pipewire/wireplumber.git
  ref: 0.5.18-0-g81606cbb32d29df20147d1b68b662c1082654d81
- kind: git_repo
  url: github:skystrife/cpptoml.git
  directory: subprojects/cpptoml
  ref: v0.1.1-0-gfededad7169e538ca47e11a9ee9251bc361a9a65
# OpenGamingCollective/wireplumber 3a9ba0b025fb3cd2307720188f31407bc292363f (MIT)
- kind: patch_queue
  path: patches/ogc-wireplumber
