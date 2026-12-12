kind: cmake
description: kxmlgui

depends:
- kde/frameworks/kiconthemes.bst

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde/frameworks/extra-cmake-modules.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qttools.bst
- kde/frameworks/kglobalaccel.bst
- kde/frameworks/kwidgetsaddons.bst
- kde/frameworks/kcoreaddons.bst
- kde/frameworks/kiconthemes.bst
- kde/frameworks/ki18n.bst
- kde/frameworks/kconfigwidgets.bst
- kde/frameworks/kconfig.bst
- kde/frameworks/kcodecs.bst
- kde/frameworks/kitemviews.bst
- kde/frameworks/kguiaddons.bst
- kde/frameworks/kcolorscheme.bst
- freedesktop-sdk.bst:components/mesa-headers.bst

variables:
  cmake-local: -DBUILD_TESTING=OFF -DBUILD_PYTHON_BINDINGS=OFF

sources:
- kind: git_repo
  url: kde:frameworks/kxmlgui.git
  track: master
  ref: v6.33.0-rc1-3-gdd02cbc02e9c30ea8d4fd0598d8fca1b74b4d795
