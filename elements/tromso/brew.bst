kind: manual
description: Homebrew system files staged using Dakota's split pattern

sources:
- kind: git_repo
  url: github:ublue-os/brew.git
  track: main
  ref: c231cbd61b725dd4b30fd83b7ad1cd876c6c309d

build-depends:
- freedesktop-sdk.bst:public-stacks/runtime-gnu.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - cp -r system_files/usr/ "%{install-root}%{prefix}/"
  - cp -r system_files/etc/ "%{install-root}%{sysconfdir}/"
  - "%{install-extra}"
