kind: cmake
description: qcoro - C++ coroutines for Qt

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtwebsockets.bst
- freedesktop-sdk.bst:components/mesa-headers.bst
- freedesktop-sdk.bst:components/mesa-headers.bst

variables:
  cmake-local: >-
    -DBUILD_TESTING=OFF
    -DQCORO_BUILD_EXAMPLES=OFF
  # QCoro builds static libraries, which shared objects such as powerdevil's
  # link in. aarch64 refuses that without -fPIC. x86_64 keeps its cache key.
  (?):
  - arch == "aarch64":
      cmake-local: >-
        -DBUILD_TESTING=OFF
        -DQCORO_BUILD_EXAMPLES=OFF
        -DCMAKE_POSITION_INDEPENDENT_CODE=ON

sources:
- kind: git_repo
  url: github:danvratil/qcoro.git
  track: main
  ref: 720ea7f6322bbba9f5d5aa3888a222397a1f72f1
