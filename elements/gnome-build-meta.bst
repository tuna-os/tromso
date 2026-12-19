kind: junction

# The ref, options and patch queue match projectbluefin/dakota, so junction
# elements get Dakota's cache keys and come from cache.projectbluefin.io
# (tuna-os/bst-ci#142). Follow Dakota's pins; do not track this junction on
# its own.
sources:
- kind: git_repo
  url: gnome:gnome-build-meta.git
  track: gnome-51
  ref: 51.1-36-g8a89846df11e86cee57c728a86a247e61d604b84
- kind: patch_queue
  path: patches/gnome-build-meta

config:
  options:
    arch: '%{arch}'
    x86_64_v3: false
    (?):
    - arch == 'x86_64' and x86_64_v3:
        x86_64_v3: true

  overrides:
    # This along with the patches is required and has to match what gnome-build-meta is using
    freedesktop-sdk.bst: freedesktop-sdk.bst

    # Not taken from Dakota: its GNOME app set, its Plymouth theme and
    # os-release (Bluefin branding), its kernel modules (Dakota's Secure Boot
    # key), its bootc and its dnsmasq. Tromso uses none of these
    # gnome-build-meta elements; it has its own KDE equivalents.

    plugins/buildstream-plugins.bst: plugins/buildstream-plugins.bst
    plugins/buildstream-plugins-community.bst: plugins/buildstream-plugins-community.bst
