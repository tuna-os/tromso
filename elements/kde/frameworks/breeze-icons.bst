kind: cmake
description: breeze-icons

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qttools.bst
- freedesktop-sdk.bst:components/mesa-headers.bst

variables:
  cmake-local: -DBUILD_TESTING=OFF -DBUILD_PYTHON_BINDINGS=OFF -DWITH_ICON_GENERATION=OFF

sources:
- kind: git_repo
  url: kde:frameworks/breeze-icons.git
  track: master
  ref: v6.33.0-rc1-9-g27062eb3ad14295ecf7ee1876838ee83ee0d4aec
