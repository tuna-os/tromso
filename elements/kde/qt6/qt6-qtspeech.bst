# The upstream element depends on
# freedesktop-sdk-extra.bst:components/speech-dispatcher.bst. Tromso has no
# freedesktop-sdk-extra junction yet (step 8, tuna-os/tromso#531) and builds
# QtSpeech against no speech backend, so this element stays local. It moves
# to kde-buildstream.bst:qt/qtspeech.bst with step 8.
kind: cmake
description: Qt6 speech module

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-cmake.bst
- kde-buildstream.bst:qt/qtbase.bst
- kde-buildstream.bst:qt/qtshadertools.bst
- kde-buildstream.bst:qt/qtdeclarative.bst
- freedesktop-sdk.bst:components/mesa-headers.bst
- kde-buildstream.bst:qt/qtmultimedia.bst

sources:
- kind: tar
  url: qt:6.12/6.12.0/submodules/qtspeech-everywhere-src-6.12.0.tar.xz
  ref: 9a60ce5bee54a9343740feab2582bffb996812f43d6c5585aade26dbd04933db
