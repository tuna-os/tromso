kind: cmake

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde/frameworks/syntax-highlighting.bst

depends:
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde/frameworks/syntax-highlighting.bst

variables:
  # The manual needs qdoc, and qdoc needs libclang. The Qt tools do not bring
  # LLVM at run time (patches/kde-buildstream/0005).
  cmake-local: >-
    -DQT_VERSION_MAJOR=6
    -DBUILD_TESTING=OFF
    -DGAMMARAY_INSTALL_QT_LAYOUT=ON
    -DGAMMARAY_BUILD_DOCS=OFF

sources:
# 3.4.1 is the first release that links with Qt 6.12, which no longer exports
# the private QtQml symbols that 3.4.0 used.
- kind: tar
  url: github:KDAB/GammaRay/releases/download/v3.4.1/gammaray-3.4.1.tar.gz
  ref: f3b9e28a6d799a3b798e9e0dfde52481a9b8aa6aeb68c65890b3736731603740
