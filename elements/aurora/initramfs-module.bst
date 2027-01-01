kind: import
description: |
  The generate-initramfs module for Apple Silicon. Staged only into the
  initramfs build (oci/initramfs/deps.bst under aurora), not into the image.

depends:
- aurora/firmware.bst

config:
  target: '%{datadir}/generate-initramfs/modules/60-aurora'

sources:
- kind: local
  path: files/aurora/initramfs
