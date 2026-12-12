kind: cmake
description: ktexteditor

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qttools.bst
- kde-buildstream.bst:qt/qtspeech.bst
- kde-buildstream.bst:qt/qtmultimedia.bst
- kde/frameworks/karchive.bst
- kde/frameworks/kxmlgui.bst
- kde/frameworks/kwidgetsaddons.bst
- kde/frameworks/kguiaddons.bst
- kde/frameworks/sonnet.bst
- kde/frameworks/kparts.bst
- kde/frameworks/kconfigwidgets.bst
- kde/frameworks/syntax-highlighting.bst
- kde/frameworks/kcolorscheme.bst
- kde/frameworks/kauth.bst
- kde/frameworks/kio.bst
- kde/frameworks/kconfig.bst
- kde/frameworks/ki18n.bst
- kde/frameworks/kcoreaddons.bst
- kde/frameworks/kglobalaccel.bst
- kde/frameworks/breeze-icons.bst
- kde/frameworks/knotifications.bst
- freedesktop-sdk.bst:components/mesa-headers.bst

variables:
  cmake-local: -DBUILD_TESTING=OFF -DBUILD_PYTHON_BINDINGS=OFF

sources:
- kind: git_repo
  url: kde:frameworks/ktexteditor.git
  track: master
  ref: v6.33.0-rc1-14-gf5bb29d1f789fcb5a69680025e5ad3fa38496ae2
