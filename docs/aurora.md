# Apple Silicon (Aurora Silicon)

`-o arch aarch64 -o aurora true` builds for Apple Silicon Macs with the
[Aurora Silicon](https://github.com/aurora-silicon) kernel, Mesa, aura, U-Boot
and firmware handoff. The option defaults to off, and other builds have the same
element keys as without it. No workflow publishes an Aurora image.

```sh
BST_FLAGS="-o arch aarch64 -o aurora true" just bst build oci/tromso.bst
```

`elements/aurora/`, `files/aurora/` and `patches/aurora/` come from
[tuna-os/ohio](https://github.com/tuna-os/ohio) at
`287c2c99f3e03a04c24b4140b784a71773c9550f` (tuna-os/ohio#389), with the
boot updater from `d30df8d4e86d2e54437af197b590d3edea72406a` (tuna-os/ohio#423). Its
`docs/aurora.md` describes the elements, how to install and update the boot
chain, and the source pins that have to move together.

## How this repository uses them

The kernel replaces `components/linux.bst`. `extensions/mesa/mesa-extra.bst` is also overridden with `aurora/mesa.bst`, because
`tromso/multimedia-overrides.bst` names it directly. `-o flavor=ogc` is rejected.

Tromso builds its own initramfs, so `aurora/initramfs-module.bst` is added to
`oci/initramfs/deps.bst` under `aurora`. `kde-linux-system/initramfs/signed-modules.bst`
drops the debug `vmlinux` from its copy of the modules.

`aurora/system.bst` (firmware handoff and boot chain) is added to the image's
package stack.

## Updating boot.bin

Aurora's `update-aura` runs at each boot from the deployment that booted and
keeps `m1n1/boot.bin` current, with its own checks (trial boot, device-tree ABI,
aura and U-Boot downgrades). `sudo update-aura --check` checks by hand, and
`journalctl -u aurora-stage2-commit` says why a run kept the old file.

## Not proven

Nothing here has booted on a Mac.

## Full image

`.github/workflows/aurora-image.yml` builds the whole image on arm64 and runs
`scripts/check-aurora-image.py` on it (kernel, Mesa driver, boot chain,
firmware handoff, initramfs). It publishes no image; it saves BuildStream
artifacts to GHCR so that a re-run resumes.
