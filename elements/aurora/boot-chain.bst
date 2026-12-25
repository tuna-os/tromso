kind: stack
description: |
  Stage 2 boot inputs in /usr/lib/aurora-boot and Aurora's updater, which
  composes them with the kernel's device trees and keeps the ESP current.

depends:
- aurora/aura.bst
- aurora/uboot.bst
- aurora/update-aura.bst
