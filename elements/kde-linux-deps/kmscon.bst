kind: manual

# kmscon itself comes from the official KDE BuildStream project (step 10 of
# tuna-os/tromso#521). Two local files stay Tromsø's: the preset that keeps its
# virtual terminals off the display (see
# tests/pytest/test_kmscon_leaves_the_display_to_sddm.py) and the console font.
#
# Upstream builds kmscon without OpenGL rendering (renderer_gltex and
# video_drm3d). kmscon uses it only with the "hwaccel" option, which is off by
# default and which kmscon.conf does not set.
#
# Upstream kmscon brings no shell, coreutils or stripper at runtime, so the
# install commands below need runtime-gnu and must not strip.
build-depends:
- freedesktop-sdk.bst:public-stacks/runtime-gnu.bst

depends:
- kde-buildstream.bst:components/kmscon.bst

sources:
- kind: local
  path: files/kmscon/91-kmscon.preset
  directory: tromso-kmscon
- kind: local
  path: files/kmscon/kmscon.conf
  directory: tromso-kmscon

variables:
  strip-binaries: ''

config:
  install-commands:
  - |
    install -Dm644 tromso-kmscon/91-kmscon.preset "%{install-root}/usr/lib/systemd/system-preset/91-kmscon.preset"
    install -Dm644 tromso-kmscon/kmscon.conf "%{install-root}/etc/kmscon/kmscon.conf"
