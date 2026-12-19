kind: autotools
description: NetworkManager VPN plugin for SSTP (Secure Socket Tunneling Protocol)

sources:
- kind: tar
  url: gnome_downloads:NetworkManager-sstp/1.3/NetworkManager-sstp-1.3.2.tar.xz
  ref: cddfa0f3a7192f289b2e160b6a5e97cd46fdc05bbb90744ea742b344cf794278

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/intltool.bst
- kde-linux-deps/sstp-client.bst

depends:
- kde-linux-deps/sstp-client.bst
- gnome-build-meta.bst:sdk/gtk.bst
- gnome-build-meta.bst:sdk/libsecret.bst
- gnome-build-meta.bst:core-deps/libnma.bst
- gnome-build-meta.bst:core-deps/NetworkManager.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/ppp.bst
- freedesktop-sdk.bst:components/openssl.bst

variables:
  conf-local: >-
    --without-libnm-glib
    --with-gtk4
