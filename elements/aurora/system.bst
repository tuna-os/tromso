kind: stack
description: |
  What an Apple Silicon image adds to its package manifest. The kernel, Mesa
  and initramfs module come in through junction overrides instead
  (docs/aurora.md).

depends:
- aurora/firmware.bst
- aurora/boot-chain.bst
