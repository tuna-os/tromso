kind: cmake
description: sonnet

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qttools.bst
- freedesktop-sdk.bst:components/mesa-headers.bst
- freedesktop-sdk.bst:components/hunspell.bst

variables:
  cmake-local: >-
    -DBUILD_TESTING=OFF
    -DBUILD_PYTHON_BINDINGS=OFF
    -DSONNET_USE_ASPELL=OFF
    -DSONNET_USE_HSPELL=OFF
    -DSONNET_USE_VOIKKO=OFF

sources:
- kind: git_repo
  url: kde:frameworks/sonnet.git
  track: master
  ref: v6.33.0-rc1-9-gd39feb3bf3bfd7e25acdd8f4d1fa787b8a2ad52b
