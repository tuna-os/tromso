kind: import
description: aurora-update-boot, which composes Stage 2 from this image's parts.

config:
  target: '%{bindir}'

sources:
- kind: local
  path: files/aurora/boot
