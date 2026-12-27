# KDE Plasma desktop: what Tromso assembles

This guide is for people who build a KDE desktop folder for a BuildStream image
template, such as `tuna-os/bst-image-template`. It lists what Tromso puts in the
image to get a working Plasma session and a login screen, and which ISO and
installer pieces are worth copying. Compare a template's KDE option against it.

Tromso is the reference. Follow the element paths below rather than inventing
replacements, and read [Architecture](ARCHITECTURE.md) first for the junction
layout (`freedesktop-sdk`, `gnome-build-meta`, `kde-buildstream`).

## 1. Packages: the element stacks

Plasma comes from stacks, not from one element. The first rows pull in the later
ones through `depends:`.

| Layer | Element | What it provides |
|---|---|---|
| Image | `elements/oci/tromso.bst` | Composes the final bootc OCI image |
| Layer | `elements/oci/layers/tromso-stack.bst` | KDE Linux base stack plus Tromso additions |
| Base | `elements/oci/kde-linux/stack.bst` | The KDE Linux base image |
| Tromso additions | `elements/tromso/deps.bst` | Fonts, accountsservice, system config, plymouth, branding |
| KDE OS stack | `elements/kde/deps.bst` | systemd, dbus, polkit, mesa, pipewire, NetworkManager, bootc, podman, firmware, and the Plasma and Apps stacks |
| Plasma | `elements/kde/org.kde.plasma.desktop.bst` | kwin, plasma-workspace, plasma-desktop, systemsettings, powerdevil, plasma-nm, xdg-desktop-portal-kde, and `kde/plasma/sddm.bst` |
| Apps | `elements/kde/org.kde.apps.bst` | The essential KDE applications |
| Platform | `elements/kde-linux-deps/` | Mesa and DRM, audio, Wayland, VPN plugins, hardware support |
| Boot | `elements/kde-linux-system/` | Initramfs, signed boot, repart config, live image |

Frameworks and libraries sit under `elements/kde/frameworks/` and
`elements/kde/libs/`. Qt 6 comes from the `kde-buildstream.bst` junction
(`qt/`), not from `elements/kde/qt6/`.

A KDE folder in a template needs, at minimum:

- the Plasma stack (`elements/kde/org.kde.plasma.desktop.bst`), which includes
  SDDM;
- the platform pieces that Plasma assumes at runtime: systemd, dbus, polkit,
  mesa, pipewire and wireplumber, NetworkManager (all listed in
  `elements/kde/deps.bst`);
- `accountsservice`, which SDDM needs to list users. Tromso takes it from
  `gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/accountsservice.bst`
  in `elements/tromso/deps.bst`;
- fonts. Without them the greeter shows empty boxes. Tromso adds
  `kde-linux-deps/noto-fonts.bst`, `kde-linux-deps/noto-cjk.bst`, DejaVu,
  Liberation, Noto Emoji, and a fontconfig default in
  `elements/tromso/kde-linux-noto-fontconfig.bst`;
- the system config element described next.

## 2. A working greeter and session

Installing the packages is not enough. SDDM only starts when the configuration
below exists. All of it lives in `elements/tromso/system-config.bst` unless
noted.

1. **Enable SDDM.** Link `display-manager.service` to `sddm.service`, and add
   `sddm.service` to `graphical.target.wants`.
   `elements/kde/config/50-plasma.preset` also lists `enable sddm.service`.
2. **Boot to the graphical target.** Link `default.target` to
   `graphical.target`.
3. **Run the greeter on Wayland.** Write `/etc/sddm.conf.d/wayland.conf` with
   `DisplayServer=wayland` and a `CompositorCommand` that starts
   `kwin_wayland`. Tromso ships no Xorg.
4. **Use software rendering in VMs.** A systemd drop-in for `sddm.service` sets
   `QT_QUICK_BACKEND=software`, and the greeter environment sets it too. Without
   it SDDM can fail on virtual GPUs (libvirt, QEMU).
5. **Give dbus real units.** `system-config.bst` writes `dbus.service` and
   `dbus.socket`. Do not add `Before=basic.target` to dbus: it causes an
   ordering cycle, and systemd then skips dbus, which breaks SDDM.
6. **Refresh the linker cache.** Qt 6 libraries live in `/usr/lib`.
   `elements/tromso/ldconfig-paths.bst` adds the `ld.so.conf.d` drop-in, and
   `elements/oci/tromso.bst` runs `ldconfig` on the composed root. Run it
   against the merged parent and layer, since a chroot into only the top layer
   misses the base Qt libraries.
7. **Restore file capabilities on the final tree.** Compose and export drop
   them, so `elements/oci/tromso.bst` runs `setcap` on `kwin_wayland`,
   `newuidmap` and `newgidmap` after composing.

`/home` is a bind mount of `/var/home` (`elements/tromso/bindmounts.bst`), which
Plasma needs because the root filesystem is read-only.

## 3. ISO and installer pieces worth copying

| Piece | File | Why copy it |
|---|---|---|
| OCI layer compression | `elements/oci/tromso.bst` (`gzip: gzip`) | Uncompressed layers make the bootc composefs import deadlock |
| Live ISO build | `iso.justfile` (`iso-sd-boot`) | Squashes the payload, embeds it, then builds a systemd-boot UEFI ISO |
| Payload embedding | `scripts/embed-oci-payload.sh` | Writes the payload as a gzip OCI layout at `/usr/lib/tunaos/payload` and writes the `media-input.json` receipt |
| Installer recipe | `tromso/src/etc/bootc-installer/recipe.json` | Sets `composeFsBackend: true`, which the installer needs for this image |
| Live session setup | `tromso/src/configure-live.sh` | Wires the installer app and prints the ready marker that CI waits for |
| Containerfile | `tromso/Containerfile` | The live installer image, built in stages |

Notes for each:

- **Keep `composeFsBackend` set to `true`.** The installer then exports the image
  to an OCI layout on the target disk and calls bootc with
  `--composefs-backend`. This path does not need `bootupd`.
- **Compress with gzip at both steps.** The element sets `gzip: gzip`, and
  `scripts/embed-oci-payload.sh` recompresses the squashed layer with
  `skopeo copy --dest-compress-format gzip`.
- **Read-only payload.** The receipt points at
  `/run/rootfsbase/usr/lib/tunaos/payload`, the read-only squashfs below the
  live overlay. The installer refuses a layout on a writable filesystem.
- **Disk images for tests.** Pre-allocate with `fallocate`, not `truncate`, and
  `sync` before detaching loop devices. Sparse files corrupt metadata under
  `bootc install`.

The CI side of this (multi-runner build, ISO build, LUKS and plain install
tests) is in [CI and ISO pipeline](ci-and-iso-pipeline.md).

## 4. What a template can leave out

Tromso carries items that a minimal KDE option does not need:

- Bluefin and Aurora layers (`elements/tromso/bluefin-common.bst`,
  `elements/tromso/common.bst`, `elements/tromso/brew.bst`,
  `elements/tromso/image-overlay.bst`);
- Tailscale, Sunshine and `elements/tromso/fcitx5-cluster.bst`;
- the NVIDIA and codec stacks under `elements/kde-linux-deps/` and
  `elements/kde-linux-system/`;
- signed boot and secure boot (see [Secure Boot](secure-boot.md));
- developer tooling listed under "Developer tooling" in
  `elements/tromso/deps.bst`.

## 5. Turning KDE on, in order

1. Depend on `elements/kde/org.kde.plasma.desktop.bst` and
   `elements/kde/org.kde.apps.bst` through `elements/kde/deps.bst`.
2. Add accountsservice and the fonts from section 1.
3. Add a system-config element that does everything in section 2.
4. Compose the image with an element like `elements/oci/tromso.bst`, with
   `gzip: gzip` and the `ldconfig` and `setcap` steps.
5. For an ISO, reuse `iso.justfile`, `scripts/embed-oci-payload.sh` and the
   installer recipe with `composeFsBackend: true`.
6. Boot the result in QEMU and check that SDDM shows a greeter and that logging
   in starts a Plasma Wayland session.
