kind: stack

depends:
- gnome-build-meta.bst:sdk-platform.bst
- gnome-build-meta.bst:sdk/os-release.bst
- gnome-build-meta.bst:oci/integration/extrafs.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:vm/mesa-default.bst

