kind: cmake
description: qtkeychain - Qt API to store passwords securely

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- freedesktop-sdk.bst:components/mesa-headers.bst
- kde-buildstream.bst:qt/qttools.bst
- gnome-build-meta.bst:sdk/libsecret.bst

variables:
  cmake-local: >-
    -DBUILD_TESTING=OFF
    -DBUILD_WITH_QT6=ON

sources:
- kind: git_repo
  url: github:frankosterfeld/qtkeychain.git
  track: main
  ref: 53a8e6a31f7d24bc58d91515cc7fcbb34af554db
