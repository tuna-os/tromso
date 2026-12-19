kind: manual
description: Homebrew system files staged using Dakota's split pattern

sources:
- kind: git_repo
  url: github:ublue-os/brew.git
  track: main
  ref: 15d3e6968ee007cfda0ea4704f5f97198a0ff804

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
