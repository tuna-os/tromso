kind: cmake
description: kuserfeedback

build-depends:
- freedesktop-sdk.bst:components/mesa-headers.bst
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde/frameworks/kcoreaddons.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtcharts.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qtsvg.bst
- kde-buildstream.bst:qt/qttools.bst

variables:
  # The manual needs qdoc, and qdoc needs libclang. The Qt tools do not bring
  # LLVM at run time (patches/kde-buildstream/0005).
  cmake-local: -DBUILD_TESTING=OFF -DBUILD_PYTHON_BINDINGS=OFF -DENABLE_DOCS=OFF

sources:
- kind: git_repo
  url: kde:frameworks/kuserfeedback.git
  track: master
  ref: v6.33.0-rc1-21-gb7e7ba44a16fa83a9f0e0395ee7f07d3e41b06da
