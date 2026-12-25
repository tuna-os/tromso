kind: cmake
description: >-
  Tells the dmem cgroup controller which Plasma window is in the foreground

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde/frameworks/kconfig.bst
- kde/frameworks/kdbusaddons.bst
- kde/frameworks/kitemmodels.bst
- kde/frameworks/kwindowsystem.bst
- kde/plasma/plasma-workspace.bst
- ogc/kcgroups-dmemcg.bst
# plasma-workspace.bst declares no runtime dependencies. The linker needs the
# libraries behind its libtaskmanager, so they are listed here.
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtsvg.bst
- kde-buildstream.bst:qt/qtwayland.bst
- kde/frameworks/breeze-icons.bst
- kde/frameworks/karchive.bst
- kde/frameworks/kcoreaddons.bst
- kde/frameworks/kglobalaccel.bst
- kde/frameworks/ki18n.bst
- kde/frameworks/kio.bst
- kde/frameworks/kjobwidgets.bst
- kde/frameworks/knotifications.bst
- kde/frameworks/kpackage.bst
- kde/frameworks/kservice.bst
- kde/frameworks/ksvg.bst
- kde/libs/libcanberra.bst
- kde/plasma/libplasma.bst
- kde/plasma/plasma-activities.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde/frameworks/kconfig.bst
- kde/frameworks/kdbusaddons.bst
- kde/frameworks/kitemmodels.bst
- kde/frameworks/kwindowsystem.bst
- kde/plasma/plasma-workspace.bst
- ogc/kcgroups-dmemcg.bst

variables:
  cmake-local: >-
    -DBUILD_TESTING=OFF
    -DBUILD_WITH_QT6=ON
    -DCMAKE_SKIP_INSTALL_RPATH=ON

sources:
# Tag booster-dmemcg-experimental-0.2
- kind: git_repo
  url: github:pixelcluster/kcgroups.git
  ref: 295961729f8eccbbbd2b81af12f04291318225fa
