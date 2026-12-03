kind: cmake
description: kconfig

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde/qt6/qt6-qtbase.bst
- kde/qt6/qt6-qtdeclarative.bst
- kde/qt6/qt6-qtshadertools.bst
- kde/qt6/qt6-qttools.bst
- freedesktop-sdk.bst:components/mesa-headers.bst

variables:
  cmake-local: -DBUILD_TESTING=OFF -DBUILD_PYTHON_BINDINGS=OFF

sources:
- kind: git_repo
  url: kde:frameworks/kconfig.git
  track: master
  ref: v6.32.0-rc1-18-g23838ecb69d9fea799986f00b3960644c52e796c
# kconfig master (since 1a24c0c4, "Expose choices as Enum map") calls
# QQmlPropertyMap::create(), which is new in Qt 6.11. It still declares
# REQUIRED_QT_VERSION 6.10.0, and Tromso pins Qt 6.10.3, so the nightly
# failed in build_core (run 46978908522). Drop the patch with the Qt 6.11
# bump; tests/pytest/test_kconfig_qt_compat.py says when.
- kind: patch
  path: patches/kconfig/0001-kconfigpropertymap-build-with-qt-6.10.patch
