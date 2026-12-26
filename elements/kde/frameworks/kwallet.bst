kind: cmake
description: kwallet

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qttools.bst
- kde/frameworks/kwidgetsaddons.bst
- kde/frameworks/kconfig.bst
- kde/frameworks/ki18n.bst
- kde/frameworks/kdbusaddons.bst
- kde/frameworks/kcoreaddons.bst
- freedesktop-sdk.bst:components/mesa-headers.bst
- freedesktop-sdk.bst:components/libgcrypt.bst
- kde/frameworks/kdoctools.bst
- kde/frameworks/kservice.bst
- kde/frameworks/kwindowsystem.bst
- kde/frameworks/knotifications.bst
- kde/libs/libcanberra.bst
- kde/frameworks/kcrash.bst
- kde/frameworks/kcolorscheme.bst
- gnome-build-meta.bst:sdk/libsecret.bst

variables:
  cmake-local: -DBUILD_TESTING=OFF -DBUILD_PYTHON_BINDINGS=OFF -DCMAKE_DISABLE_FIND_PACKAGE_KF6DocTools=ON -DBUILD_KSECRETD=OFF

sources:
- kind: git_repo
  url: kde:frameworks/kwallet.git
  track: master
  ref: v6.33.0-rc1-17-g3b6da6b34a648e80e4fb0cbf73d1ad8069ce843a
