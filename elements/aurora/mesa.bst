kind: meson
description: |
  Aurora Silicon's Mesa (AGX "aurora" Gallium and Vulkan drivers, formerly
  asahi) in the freedesktop-sdk GL extension prefix, replacing mesa-extra in
  `-o aurora true` builds. aarch64 only.

# Recipe: freedesktop-sdk 26.08 elements/extensions/mesa/mesa.yml, with the
# driver list cut to what an Apple Silicon Mac can use (plus software
# renderers, so VM tests run). Re-check it at every fdsdk bump. The commit is
# the one Aurora ships with the kernel in aurora/linux.bst.

(@):
- freedesktop-sdk.bst:elements/extensions/mesa/config.yml

build-depends:
- freedesktop-sdk.bst:components/bison.bst
- freedesktop-sdk.bst:components/flex.bst
- freedesktop-sdk.bst:components/llvm.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:components/python3-mako.bst
- freedesktop-sdk.bst:components/python3-packaging.bst
- freedesktop-sdk.bst:components/python3-ply.bst
- freedesktop-sdk.bst:components/python3-pycparser.bst
- freedesktop-sdk.bst:components/python3-pyyaml.bst
- freedesktop-sdk.bst:components/rust.bst
- freedesktop-sdk.bst:components/rust-bindgen.bst
- freedesktop-sdk.bst:components/rust-cbindgen.bst
- freedesktop-sdk.bst:components/spirv-llvm-translator.bst
- freedesktop-sdk.bst:components/spirv-tools.bst
- freedesktop-sdk.bst:components/vulkan-headers.bst
- freedesktop-sdk.bst:components/wayland-protocols.bst
- freedesktop-sdk.bst:components/glslang.bst
- freedesktop-sdk.bst:public-stacks/buildsystem-meson.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/libdrm.bst
- freedesktop-sdk.bst:components/libva.bst
- freedesktop-sdk.bst:components/opencl.bst
- freedesktop-sdk.bst:components/xorg-lib-x11.bst
- freedesktop-sdk.bst:components/xorg-lib-xfixes.bst
- freedesktop-sdk.bst:components/xorg-lib-xrandr.bst
- freedesktop-sdk.bst:components/xorg-lib-xshmfence.bst
- freedesktop-sdk.bst:components/xorg-lib-xxf86vm.bst
- freedesktop-sdk.bst:components/vulkan-icd-loader.bst
- freedesktop-sdk.bst:components/wayland.bst
- freedesktop-sdk.bst:components/libglvnd.bst
- freedesktop-sdk.bst:components/libvdpau.bst
- freedesktop-sdk.bst:components/libpng.bst
- freedesktop-sdk.bst:components/zstd.bst
- freedesktop-sdk.bst:extensions/mesa/libclc.bst
- freedesktop-sdk.bst:extensions/mesa/libdrm.bst
- freedesktop-sdk.bst:extensions/mesa/llvm.bst

environment:
  PKG_CONFIG_PATH: "%{libdir}/pkgconfig:%{datadir}/pkgconfig"
  CXXFLAGS: "%{target_flags} -std=gnu++17"

variables:
  optimize-debug: "false"
  # project.conf turns every `auto` meson feature on. This recipe, like
  # freedesktop-sdk's, names what it wants and leaves the rest auto
  # (libdisplay-info is not a dependency here).
  meson-global: --buildtype=plain --wrap-mode=nodownload
  meson-local: >-
    -Db_ndebug=true
    -Degl=enabled
    -Dgallium-drivers=aurora,softpipe,llvmpipe,virgl,zink
    -Dvulkan-drivers=aurora,swrast
    -Dgallium-rusticl=false
    -Dgallium-va=enabled
    -Dgallium-mediafoundation=disabled
    -Dgbm=enabled
    -Dgbm-backends-path="/usr/lib/%{gcc_triplet}/GL/lib/gbm"
    -Dgles1=enabled
    -Dgles2=enabled
    -Dglvnd=enabled
    -Dglx=auto
    -Dlibunwind=disabled
    -Dllvm=enabled
    -Dlmsensors=disabled
    -Dmicrosoft-clc=disabled
    -Dandroid-libbacktrace=disabled
    -Dplatforms=x11,wayland
    -Dvalgrind=disabled
    -Dvulkan-layers=device-select,overlay
    -Dvulkan-icd-dir="%{libdir}/vulkan/icd.d"
    -Dxlib-lease=enabled
    -Dzstd=enabled
    -Dvideo-codecs=all
    -Drust_std=2021

config:
  install-commands:
    (>):
    - |
      mkdir -p "%{install-root}%{libdir}"
      mv "%{install-root}%{sysconfdir}/OpenCL" "%{install-root}%{libdir}/" 2>/dev/null || true
      ln -s libEGL_mesa.so.0 %{install-root}%{libdir}/libEGL_indirect.so.0
      ln -s libGLX_mesa.so.0 %{install-root}%{libdir}/libGLX_indirect.so.0
      rm -f "%{install-root}%{libdir}"/libGLESv2*
      rm -f "%{install-root}%{libdir}/libGLX_mesa.so"
      rm -f "%{install-root}%{libdir}/libEGL_mesa.so"
      rm -f "%{install-root}%{libdir}/libglapi.so"

    - |
      ln -sr '%{install-root}%{datadir}/glvnd' '%{install-root}%{prefix}/glvnd'
      mkdir -p '%{install-root}%{prefix}/vulkan'
      ln -sr '%{install-root}%{libdir}/vulkan/icd.d' '%{install-root}%{prefix}/vulkan/icd.d'
      ln -sr '%{install-root}%{datadir}/vulkan/explicit_layer.d' '%{install-root}%{prefix}/vulkan/explicit_layer.d'
      ln -sr '%{install-root}%{datadir}/vulkan/implicit_layer.d' '%{install-root}%{prefix}/vulkan/implicit_layer.d'

    - |
      test -e "%{install-root}%{libdir}/libvulkan_aurora.so"
      DIR="%{install-root}%{project_licensedir}/mesa"
      mkdir -p "$DIR"
      cp -rv licenses/* "$DIR"

public:
  bst:
    split-rules:
      devel:
        (>):
        - '%{libdir}/libgbm.so'
        - '%{libdir}/libglapi.so'
        - '%{libdir}/libwayland-egl.so'
  cpe:
    product: mesa
    vendor: mesa3d

sources:
- kind: tar
  url: github_files:aurora-silicon/mesa/archive/6e98bc6c8765cdc25fcf0a51d140827123203449.tar.gz
  ref: ec9a2bc0710804da536c70943a8fe9f2ae51141d8f02acce2f97473a0aae4601
# The Rust subprojects the AGX compiler uses (subprojects/*-rs.wrap).
- kind: tar
  directory: subprojects/packagecache/syn-2.0.87
  url: crates:crates/syn/syn-2.0.87.crate
  ref: 25aa4ce346d03a6dcd68dd8b4010bcb74e54e62c90c573f394c46eae99aba32d
- kind: tar
  directory: subprojects/packagecache/unicode-ident-1.0.12
  url: crates:crates/unicode-ident/unicode-ident-1.0.12.crate
  ref: 3354b9ac3fae1ff6755cb6db53683adb661634f67557942dea4facebec0fee4b
- kind: tar
  directory: subprojects/packagecache/proc-macro2-1.0.86
  url: crates:crates/proc-macro2/proc-macro2-1.0.86.crate
  ref: 5e719e8df665df0d1c8fbfd238015744736151d4445ec0836b8e628aae103b77
- kind: tar
  directory: subprojects/packagecache/quote-1.0.35
  url: crates:crates/quote/quote-1.0.35.crate
  ref: 291ec9ab5efd934aaf503a6466c5d5251535d108ee747472c3977cc5acc868ef
- kind: tar
  directory: subprojects/packagecache/paste-1.0.14
  url: crates:crates/paste/paste-1.0.14.crate
  ref: de3145af08024dea9fa9914f381a17b8fc6034dfb00f3a84013f7ff43f29ed4c
- kind: tar
  directory: subprojects/packagecache/rustc-hash-2.1.1
  url: crates:crates/rustc-hash/rustc-hash-2.1.1.crate
  ref: 357703d41365b4b27c590e3ed91eabb1b663f07c4c084095e60cbed4362dff0d
# This repository's freedesktop-sdk (26.08.4) has wayland-protocols 1.49, and
# this Mesa needs 1.50. Meson builds it as a subproject for Mesa alone, so the
# protocols the rest of the image builds against do not change. The ref is
# freedesktop-sdk 26.08.6's. Drop it when the junction reaches that release.
- kind: git_repo
  url: freedesktop:wayland/wayland-protocols.git
  ref: 1.50-0-g3eab2dccf4bfdd85c16d312a6c8c8fbc2a6e73a8
  directory: subprojects/wayland-protocols-1.50
