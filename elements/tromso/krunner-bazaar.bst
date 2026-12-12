kind: cmake
description: KRunner plugin for searching Flatpak apps via Bazaar

environment:
  LD_LIBRARY_PATH: /usr/lib

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- freedesktop-sdk.bst:components/gettext.bst
- kde/frameworks/extra-cmake-modules.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde/frameworks/kconfig.bst
- kde/frameworks/kcoreaddons.bst
- kde/frameworks/ki18n.bst
- kde/frameworks/krunner.bst

variables:
  cmake-local: -DBUILD_TESTING=OFF

sources:
- kind: git_repo
  url: github:bazaar-org/krunner-bazaar.git
  track: v[0-9]*
  ref: v1.4.0-0-g323fc8d684a60a7f864964e97d55371bd6a74d9c
