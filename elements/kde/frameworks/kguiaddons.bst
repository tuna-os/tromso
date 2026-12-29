kind: cmake
description: kguiaddons

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qttools.bst
- freedesktop-sdk.bst:components/mesa-headers.bst
- freedesktop-sdk.bst:components/wayland-protocols.bst
- kde-buildstream.bst:qt/qtwayland.bst
- kde/frameworks/plasma-wayland-protocols.bst

variables:
  cmake-local: -DBUILD_TESTING=OFF -DBUILD_PYTHON_BINDINGS=OFF

sources:
- kind: git_repo
  url: kde:frameworks/kguiaddons.git
  track: master
  ref: v6.33.0-rc1-3-g37f6bf100db6a791a7eba05cf4486a02c129a9c3
