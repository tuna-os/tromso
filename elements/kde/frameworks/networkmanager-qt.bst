kind: cmake
description: networkmanager-qt

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qttools.bst
- freedesktop-sdk.bst:components/mesa-headers.bst
- gnome-build-meta.bst:sdk/glib.bst

depends:
- gnome-build-meta.bst:core-deps/NetworkManager.bst

variables:
  cmake-local: -DBUILD_TESTING=OFF -DBUILD_PYTHON_BINDINGS=OFF -DWITH_NMQT_STATIC=OFF

sources:
- kind: git_repo
  url: kde:frameworks/networkmanager-qt.git
  track: master
  ref: v6.34.0-rc1-1-g0f1df78a84f6a2d708ab580c5de3cf3f1bb90bbc
