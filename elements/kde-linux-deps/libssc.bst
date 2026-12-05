kind: meson

sources:
- kind: git_repo
  url: codeberg:DylanVanAssche/libssc.git
  track: 'v*'
  ref: v0.4.2-0-gfea9c0d9ecb5b8aecdf26554b26c1df6286526df

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst

depends:
- gnome-build-meta.bst:sdk/glib.bst
- freedesktop-sdk.bst:components/libqmi.bst
- gnome-build-meta.bst:core-deps/protobuf-c.bst
