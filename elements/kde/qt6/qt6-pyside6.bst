# No image element depends on this element now: its Qt 6.12 configure failure
# is tracked in tuna-os/tromso#725 (fix or drop). Kept local, not deleted.
kind: cmake
description: PySide6 — Qt for Python bindings

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- freedesktop-sdk.bst:components/python3.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtremoteobjects.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qttools.bst
- kde/qt6/qt6-shiboken6.bst
- freedesktop-sdk.bst:components/mesa-headers.bst

depends:
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtremoteobjects.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qttools.bst
- freedesktop-sdk.bst:components/mesa-headers.bst
- kde/qt6/qt6-shiboken6.bst

config:
  configure-commands:
  - cmake -B%{build-dir} -H"%{conf-root}/sources/pyside6" -G"%{generator}" %{cmake-args}

# Qt is installed under /usr, which clang treats as a system-header path, so
# shiboken skips the Qt headers and builds a half-empty code model ("Class
# QTransform not found", qRed/qRgb/qRgba/qIsGray/qPixelFormat "not defined").
# Force shiboken to process the Qt include dirs anyway (same workaround used by
# Yocto meta-qt6 and Flatpak builds of PySide6 against system Qt).
variables:
  # BUILD_TESTS=OFF: PySide6's self-test target (pysidetest) generates wrapper
  # code referencing PySide::Signal against this repo's Qt6 headers, which fails
  # to compile and was taking the whole variant build down with it. The bindings
  # themselves are unaffected; only the upstream test suite is skipped.
  cmake-local: >-
    -DBUILD_SHARED_LIBS=ON
    -DPYSIDE_TREAT_QT_INCLUDE_DIRS_AS_NON_SYSTEM=ON
    -DBUILD_TESTS=OFF

# PySide6's per-module CMakeLists hard-code the generated *_wrapper.cpp files,
# including the private RHI/QShader types. The old qt6-pyside6 patch demoted
# those types to primitive-type, which makes shiboken skip wrapper generation
# and then fail the compile step (e.g. missing qshaderversion_wrapper.cpp).
# With PYSIDE_TREAT_QT_INCLUDE_DIRS_AS_NON_SYSTEM enabled above, shiboken now
# parses the QtCore/QtGui headers it needs, so build against the pristine
# upstream typesystem instead of patching it.
sources:
- kind: tar
  url: tar_https:download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.0-src/pyside-setup-everywhere-src-6.12.0.tar.xz
  ref: 099c1a597cf33c1b000e11cf68a0b82d216fb802bf81726efc720394f10c7751
