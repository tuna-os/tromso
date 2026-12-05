kind: autotools
description: NetworkManager VPN plugin for PPTP

sources:
- kind: tar
  url: gnome_downloads:NetworkManager-pptp/1.2/NetworkManager-pptp-1.2.12.tar.xz
  ref: e5fa59fe46117f0ee86e9ca62c6943bc063884b04dd2396ccec38a2d1f414982

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/intltool.bst
- freedesktop-sdk.bst:components/systemd.bst

depends:
- gnome-build-meta.bst:sdk/gtk.bst
- gnome-build-meta.bst:sdk/libsecret.bst
- gnome-build-meta.bst:core-deps/libnma.bst
- gnome-build-meta.bst:core-deps/NetworkManager.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/ppp.bst

variables:
  conf-local: >-
    --without-libnm-glib
    --with-gtk4
