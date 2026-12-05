kind: stack

depends:
- gnome-build-meta.bst:core/meta-gnome-core-developer-tools.bst

- freedesktop-sdk.bst:components/buildstream2.bst
- freedesktop-sdk.bst:components/debuginfod.bst

# Useful utilities for testing and CI
- gnome-build-meta.bst:core-deps/foundry.bst
- gnome-build-meta.bst:core-deps/python-dbusmock.bst
- gnome-build-meta.bst:core-deps/setxkbmap.bst
- gnome-build-meta.bst:core-deps/umockdev.bst
- gnome-build-meta.bst:core-deps/xvfb.bst
- kde-linux-deps/bpftop.bst
- kde-linux-deps/just.bst
- kde-linux-deps/swtpm.bst
- kde-linux-deps/sysext-utils.bst
- kde-linux-deps/virtiofsd.bst
- kde-linux-deps/wl-clipboard.bst
- freedesktop-sdk.bst:components/systemd-ukify.bst
- freedesktop-sdk.bst:components/tpm2-tools.bst

# Currently for sysprof-ebpf but useful in general
- freedesktop-sdk.bst:components/bpf-maybe.bst
- freedesktop-sdk.bst:components/vmlinuxh.bst

# Common build deps that do not make it to the runtime
- gnome-build-meta.bst:core-deps/python-argcomplete.bst
- gnome-build-meta.bst:core-deps/umockdev.bst
- freedesktop-sdk.bst:components/docbook-xsl.bst
- freedesktop-sdk.bst:components/libxslt.bst
- freedesktop-sdk.bst:components/mtools.bst
- freedesktop-sdk.bst:components/python3-docutils.bst
- freedesktop-sdk.bst:components/python3-tomlkit.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/libsass.bst
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/sassc.bst
- gnome-build-meta.bst:sdk/gi-docgen.bst
- freedesktop-sdk.bst:components/xmlto.bst
# Used by gdm tests
- gnome-build-meta.bst:core-deps/libcheck.bst
# Some testsuites depend on zenity
- gnome-build-meta.bst:core-deps/zenity.bst

- gnome-build-meta.bst:sdk.bst

- kde-linux-deps/qemu-user.bst
