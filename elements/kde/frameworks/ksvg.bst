kind: cmake
description: ksvg

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qttools.bst
- kde-buildstream.bst:qt/qtsvg.bst
- kde/frameworks/karchive.bst
- kde/frameworks/ki18n.bst
- kde/frameworks/kconfig.bst
- kde/frameworks/kcolorscheme.bst
- kde/frameworks/kcoreaddons.bst
- kde/frameworks/kguiaddons.bst
- freedesktop-sdk.bst:components/mesa-headers.bst
- kde/frameworks/kirigami.bst

variables:
  cmake-local: -DBUILD_TESTING=OFF -DBUILD_PYTHON_BINDINGS=OFF

sources:
- kind: git_repo
  url: kde:frameworks/ksvg.git
  track: master
  ref: v6.33.0-rc1-10-gc881dd067cf0ca6d0018b6b16be7106a6154ee6c
