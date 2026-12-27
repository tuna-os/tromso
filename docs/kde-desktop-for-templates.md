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
| KDE OS stack | `elements/kde/deps.bst` | systemd, dbus, polkit, mesa, pipewire, bootc, podman, the NetworkManager VPN plugins, and the Plasma and Apps stacks. NetworkManager itself arrives through `elements/kde/plasma/plasma-nm.bst` (see below) |
| Plasma | `elements/kde/org.kde.plasma.desktop.bst` | kwin, plasma-workspace, plasma-desktop, systemsettings, powerdevil, plasma-nm, xdg-desktop-portal-kde, and `kde/plasma/sddm.bst` |
| Apps | `elements/kde/org.kde.apps.bst` | The essential KDE applications |
| Platform | `elements/kde-linux-deps/` | Single packages that `elements/kde/deps.bst` and `elements/tromso/deps.bst` pick from (bootc, pipewire-jack, distrobox, firewalld, VPN plugins, fonts). `elements/kde-linux-deps/deps.bst` only delegates to `elements/kde/deps.bst` |
| Boot | `elements/oci/initramfs.bst`, `elements/kde-linux-system/` | The initramfs and the `kde-linux-system/` elements that `elements/oci/kde-linux/stack.bst` depends on: `generate-initramfs.bst` (through the initramfs), `initramfs/signed-modules.bst` (kernel modules and vmlinuz), `replace-signed-systemd-boot.bst` (systemd-boot and `bootctl`), `reload-sysext.bst`, `systemd-pcrlock-workaround.bst`, and three empty stubs (see section 4). The rest of `elements/kde-linux-system/` (repart config, live image, NVIDIA and codec images) is not in the OCI image |

Frameworks and libraries sit under `elements/kde/frameworks/` and
`elements/kde/libs/`. Qt 6 itself comes from the `kde-buildstream.bst`
junction (`qt/`). `elements/kde/qt6/` holds only
`elements/kde/qt6/qt6-qtspeech.bst`, a local Qt module that the KDE stacks
still need (`kde/org.kde.Sdk.bst`, `kde/frameworks/ktextwidgets.bst`,
`kde/frameworks/ktexteditor.bst`, `kde/apps/okular.bst`,
`kde/apps/dolphin.bst`, `kde/apps/kate.bst` and `kde/plasma/konsole.bst`). A
template that copies the Plasma stack must copy that element too.

A KDE folder in a template needs, at minimum:

- the Plasma stack (`elements/kde/org.kde.plasma.desktop.bst`), which includes
  SDDM;
- the platform pieces that Plasma assumes at runtime: systemd, dbus, polkit,
  mesa, pipewire and wireplumber, all listed in `elements/kde/deps.bst`;
- NetworkManager. `elements/kde/deps.bst` does not list it, because a second
  copy from freedesktop-sdk would overlap. It comes from
  `elements/kde/plasma/plasma-nm.bst` and `elements/kde/frameworks/networkmanager-qt.bst`,
  which depend on `gnome-build-meta.bst:core-deps/NetworkManager.bst`. The VPN
  plugins in `deps.bst` build on it. A template needs the same chain, or its own NetworkManager element, and
  must enable the service (section 2, item 8);
- `accountsservice`, which SDDM needs to list users. Tromso takes it from
  `gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/accountsservice.bst`
  in `elements/tromso/deps.bst`;
- fonts. Without them the greeter shows empty boxes. Tromso adds
  `kde-linux-deps/noto-fonts.bst`, `kde-linux-deps/noto-cjk.bst`, DejaVu,
  Liberation, Noto Emoji, and a fontconfig default in
  `elements/tromso/kde-linux-noto-fontconfig.bst`;
- the system config element described next, which is more than the SDDM units.

## 2. A working greeter and session

Installing the packages is not enough. SDDM only starts when the configuration
below exists. `elements/tromso/system-config.bst` writes items 1 to 5 and 7 to
10, and part of item 6. `elements/tromso/ldconfig-paths.bst` and
`elements/oci/tromso.bst` do the rest of item 6, and `elements/oci/tromso.bst`
alone does item 11.

1. **Enable SDDM.** Link `display-manager.service` to `sddm.service`, and add
   `sddm.service` to `graphical.target.wants`.
   `elements/kde/config/50-plasma.preset` also lists `enable sddm.service`.
2. **Boot to the graphical target.** Link `default.target` to
   `graphical.target`.
3. **Run the greeter on Wayland.** Write `/etc/sddm.conf.d/wayland.conf` with
   `DisplayServer=wayland` and a `CompositorCommand` that starts
   `kwin_wayland`. Tromso ships no Xorg.
4. **Software rendering for the greeter.** Tromso forces it on every machine,
   not only in VMs. `GreeterEnvironment` in `wayland.conf` sets
   `QT_QUICK_BACKEND=software`, and the `sddm.service.d/debug.conf` drop-in sets
   it for the service. That drop-in also sets `QT_LOGGING_RULES=*.debug=true`
   and sends output to the journal and console (`StandardOutput` and
   `StandardError` set to `journal+console`). Those are debug settings. A
   template should not copy them. If it needs software rendering, it can set
   `QT_QUICK_BACKEND=software` only where there is no usable GPU, such as
   libvirt or QEMU guests, because SDDM can fail on virtual GPUs.
5. **Give dbus real units.** `system-config.bst` writes `dbus.service` and
   `dbus.socket`. Do not add `Before=basic.target` to dbus: it causes an
   ordering cycle, and systemd then skips dbus, which breaks SDDM.
6. **Refresh the linker cache.** Qt 6 libraries live in `/usr/lib`. Two files
   are needed before `ldconfig` finds them: the `ld.so.conf.d` drop-in from
   `elements/tromso/ldconfig-paths.bst`, and `/etc/ld.so.conf` with
   `include /etc/ld.so.conf.d/*.conf`, which `system-config.bst` writes
   (`ldconfig` ignores the drop-ins without it). Then
   `elements/oci/tromso.bst` runs `ldconfig` on the composed root. Run it
   against the merged parent and layer, since a chroot into only the top layer
   misses the base Qt libraries.
7. **System accounts.** `/usr/lib/sysusers.d/tromso-system.conf` creates
   `messagebus` (dbus-daemon runs as this user and fails without it), `polkitd`,
   `rtkit` and `sshd`.
8. **Networking.** Enable `NetworkManager.service` through a link in
   `multi-user.target.wants`. Mask `systemd-networkd.service`,
   `systemd-networkd.socket` and `systemd-networkd-wait-online.service` with
   links to `/dev/null` in `/etc/systemd/system`, so they do not conflict.
9. **PAM.** Without these, login and the screen locker fail:
   - fallbacks in `/usr/lib/pam.d/`: `/usr/lib/pam.d/other`, `system-auth` and
     `login`. freedesktop-sdk's linux-pam ships factory defaults but never
     copies them, so every service without its own config fails with
     "Critical error - abort";
   - `/etc/pam.d/kde`, `kde-fingerprint` and `kde-smartcard`, which
     `kscreenlocker_greet` uses. Without `kde` it falls back to `other`;
   - a setuid `unix_chkpwd` (mode 4755). The screen locker runs as the user and
     cannot check the password without it;
   - an empty `/usr/share/pam/security/namespace.conf`, which the user session
     PAM stack needs.
10. **KDE defaults and fonts in the session.** `system-config.bst` writes
    `/etc/xdg/plasma-workspace/env/kde-settings.sh`, which adds the
    `kde-settings` profile to `XDG_CONFIG_DIRS`, and ships that profile's
    `kdeglobals`, which sets Noto Sans for every font role. Without it Plasma
    can pick a font that lacks the panel's symbols and draw empty boxes.
11. **Restore file capabilities on the final tree.** Compose and export drop
    them, so `elements/oci/tromso.bst` runs `setcap` on `kwin_wayland`,
    `newuidmap` and `newgidmap` after composing.

`system-config.bst` also ships things a desktop does not need: `sshd` (unit,
config and PAM file), a dracut opt-in for bootc, default Flatpak preinstall
refs, and empty dconf database directories. A template can drop those.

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
- Tailscale (`elements/tromso/tailscale.bst`) and
  `elements/tromso/fcitx5-cluster.bst`;
- the extra codecs in `elements/tromso/multimedia-overrides.bst`;
- developer tooling listed under "Developer tooling" in
  `elements/tromso/deps.bst`;
- the unused parts of `system-config.bst` named in section 2.

Keep these, because the image stack depends on them (`elements/oci/kde-linux/stack.bst`
and `elements/oci/initramfs/deps.bst`):

- the initramfs: `elements/oci/initramfs.bst` with
  `elements/kde-linux-system/generate-initramfs.bst`, and bootc with
  `elements/oci/integration/bootc-config.bst`, which the installer needs;
- `elements/kde-linux-system/initramfs/signed-modules.bst`, which provides the
  kernel modules and vmlinuz. Both `elements/oci/kde-linux/stack.bst` and
  `elements/oci/initramfs/deps.bst` depend on it;
- `elements/kde-linux-system/replace-signed-systemd-boot.bst`. Despite the name
  it does no signing: it installs `bootctl`, the `systemd/boot/efi/*.efi` and
  `*.stub` files and `libdir/systemd/*.so`. The live ISO copies the
  systemd-boot loader from there (`tromso/Containerfile`, `tromso/src/build-iso.sh`),
  and `iso.justfile` from section 3 needs it;
- `elements/kde-linux-system/reload-sysext.bst`, a unit that runs
  `systemctl daemon-reload` after sysexts merge, and
  `elements/kde-linux-system/systemd-pcrlock-workaround.bst`, a drop-in that
  sets the PCRs for `systemd-pcrlock make-policy`. A template without sysexts
  or a TPM policy can drop them, but `systemd-pcrlock-workaround.bst` is only
  in `elements/oci/kde-linux/stack.bst`, while `reload-sysext.bst` is listed in
  both `elements/oci/kde-linux/stack.bst` and `elements/oci/initramfs/deps.bst`.
  Dropping `reload-sysext.bst` means removing it from both files, or the unit
  stays in the initramfs.

These elements are disabled stubs in this tree. They are empty stacks that add
nothing to the image (no signing keys for development builds), so a template can
drop them without any effect:
`elements/kde-linux-system/import-deployment-pub-key.bst`,
`elements/kde-linux-system/public-keys.bst` and
`elements/kde-linux-system/fwupd-efi-signed-maybe.bst`, which only pulls in the
empty `elements/kde-linux-system/fwupd-efi-signed.bst`. A template that signs
its boot chain has to supply real versions (see [Secure Boot](secure-boot.md)).
Removing them from the stack means editing it, so test the boot after.

The NVIDIA and codec images in `elements/kde-linux-system/nvidia-runtime/` and
`elements/kde-linux-system/codecs-extra/` are not part of the OCI image.

## 5. Turning KDE on, in order

1. Depend on `elements/kde/org.kde.plasma.desktop.bst` and
   `elements/kde/org.kde.apps.bst` through `elements/kde/deps.bst`.
2. Add accountsservice and the fonts from section 1.
3. Add a system-config element that does items 1 to 5 and 7 to 10 of
   section 2 (including `/etc/ld.so.conf` from item 6), and add the
   `ld.so.conf.d` drop-in from item 6.
4. Compose the image with an element like `elements/oci/tromso.bst`, with
   `gzip: gzip` and the `ldconfig` and `setcap` steps.
5. For an ISO, reuse `iso.justfile`, `scripts/embed-oci-payload.sh` and the
   installer recipe with `composeFsBackend: true`.
6. Boot the result in QEMU and check that SDDM shows a greeter and that logging
   in starts a Plasma Wayland session.
