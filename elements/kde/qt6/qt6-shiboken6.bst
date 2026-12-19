# No image element depends on this element now: its Qt 6.12 configure failure
# is tracked in tuna-os/tromso#725 (fix or drop). Kept local, not deleted.
kind: cmake
description: Shiboken6 — CPython binding generator for Qt6

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- freedesktop-sdk.bst:components/llvm.bst
- freedesktop-sdk.bst:components/python3.bst
- kde-buildstream.bst:qt/qtbase.bst
- freedesktop-sdk.bst:components/mesa-headers.bst

depends:
- freedesktop-sdk.bst:components/llvm.bst
- freedesktop-sdk.bst:components/python3.bst
- kde-buildstream.bst:qt/qtbase.bst

config:
  configure-commands:
  - cmake -B%{build-dir} -H"%{conf-root}/sources/shiboken6" -G"%{generator}" %{cmake-args}

variables:
  cmake-local: >-
    -DBUILD_SHARED_LIBS=ON
    -DShiboken6_USE_SYSTEM_CLANG=ON

sources:
# 6.12 carries PYSIDE-3286 (clang 22 support), so the clang-22 backport
# patches that Tromso kept for 6.10.3 are gone.
- kind: tar
  url: tar_https:download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.0-src/pyside-setup-everywhere-src-6.12.0.tar.xz
  ref: 099c1a597cf33c1b000e11cf68a0b82d216fb802bf81726efc720394f10c7751
