kind: stack
description: |
  Stage 2 boot inputs in /usr/lib/aurora-boot and the tool that composes them
  with the kernel's device trees. Nothing writes to the ESP by itself.

depends:
- aurora/aura.bst
- aurora/uboot.bst
- aurora/boot-tool.bst
