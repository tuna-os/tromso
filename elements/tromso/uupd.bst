kind: manual
description: uupd payload built from upstream source

build-depends:
- freedesktop-sdk.bst:public-stacks/runtime-gnu.bst
- freedesktop-sdk.bst:components/go.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

sources:
- kind: git_repo
  url: github:ublue-os/uupd.git
  track: v[0-9]*
  ref: v1.5.10-0-g63f97b0a61b06b39e683993f03c7a096775ede13

variables:
  strip-binaries: ""

config:
  build-commands:
  # Without cgo: Go enables it by default, and there is no C compiler here.
  - |
    CGO_ENABLED=0 go build -v -trimpath -mod=vendor -o uupd .

  # The program only. The units, preset, config and polkit rule come from the
  # common layer (tromso/bluefin-common.bst and the reviewed copy in
  # files/tromso/aurora-common).
  install-commands:
  - |
    install -Dm755 uupd "%{install-root}%{bindir}/uupd"
  - |
    %{install-extra}
