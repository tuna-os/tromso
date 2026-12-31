# Tromsø user guide

Tromsø is in **Alpha**, and there is no `:stable` release yet. Do not use it on
a machine or with data that you cannot lose. This guide says what a test has
shown and what no test has shown.

## Install

Tromsø is published as a signed OCI image, `ghcr.io/tuna-os/tromso`. No ISO
file is published for download.

The release installer medium is the signed image
`ghcr.io/tuna-os/tromso-installer`. Its publication is a manual step that is off
by default, so do not assume that one is available. Escape Hatch and
<https://iso.tunaos.org> do not list Tromsø yet.

There is no installer for new users. A machine that already runs a `bootc`
system can move to Tromsø with `bootc switch`: see the [install
guide](INSTALL.md#install). No test has tried that from another distribution.

You can also try the live session in a virtual machine, with an ISO that you
build from a checkout of this repository.

You need an x86_64 Linux host with:

- Podman, Buildah, `sudo` and [`just`](https://github.com/casey/just). Install
  `just` where `sudo` can find it, for example in `/usr/local/bin`.
- To build the ISO: `jq`, `mksquashfs` (squashfs-tools), `mkfs.fat`
  (dosfstools), `mmd` and `mcopy` (mtools) and `xorriso`.
- To run the VM: KVM, `qemu-system-x86_64` or `qemu-kvm`, OVMF firmware and a
  VNC client. The recipe does not find the `OVMF_CODE_4M.fd` file that some
  distributions ship as their only firmware.

```bash
sudo just iso-sd-boot tromso  # writes output/tromso-live.iso
just boot-iso-vnc tromso      # runs it in QEMU; asks for your sudo password
```

The second command opens no window. It keeps running while the VM runs. Connect a
VNC client on the same machine to `127.0.0.1:5910`.

The ISO uses the image that `tromso/payload_ref` names. It needs UEFI with
**Secure Boot off**. The live session starts the installer, but this VM has only
the ISO, so there is no disk to install to. CI tests plain and encrypted installs
in a VM, and drives the installer backend from a script. Those tests do not click
through the graphical installer.

If you run the installer on a machine or a VM with a disk anyway:

- Installation can erase the disk that you select. Back up your data first.
- If you encrypt the disk, keep the passphrase. This repository documents no way
  to recover or reset it.
- Keep Secure Boot off on an installed system too. `bootc` copies no shim, and no
  test has shown that the installer adds one. Without shim, firmware that does not
  have the tunaOS key cannot start the system with Secure Boot on.
  See [the installed ESP](secure-boot.md#what-has-no-signature).

## Update

An installed system updates from the container registry with
[bootc](https://bootc-dev.github.io/bootc/):

```bash
sudo bootc status    # the image you run, and any staged image
sudo bootc upgrade   # download and stage the newest image
sudo systemctl reboot
```

`bootc upgrade` has not been tested on Tromsø.

**A system from the Tromsø installer gets no automatic system updates.** Run
`sudo bootc upgrade` yourself, often, and reboot. The installer uses the
composefs backend. There `bootc-fetch-apply-updates.timer` is enabled but does
not start, because `/run/ostree-booted` does not exist. A system with the ostree
backend that you moved to Tromsø may update and restart itself without asking.
This comes from the `bootc` source, not from a test. `uupd.timer` is enabled too,
but the `uupd` program is not in the image. See
[Automatic updates](INSTALL.md#automatic-updates). To stop automatic updates on
an ostree-backend system:

```bash
sudo systemctl disable --now bootc-fetch-apply-updates.timer uupd.timer
```

Do not use `ujust update` to update the system: it calls `rpm-ostree`, which is
not in the image.

**Signature policy.** Images built from `main` after PR #731 require a signature
made with the key in `cosign.pub` for `ghcr.io/tuna-os/tromso`. A system gets
this rule only when it updates to an image that carries it, and then refuses an
image without that signature. A VM test showed that `bootc switch` does so
([details and limits](../SECURITY.md#security-model)). To check an image
yourself, see [Verifying Signatures](../README.md#verifying-signatures).

## Recovery

If an update is bad, go back to the previous deployment:

```bash
sudo bootc rollback
sudo systemctl reboot
```

If the system does not boot, use the boot menu. A system from the installer uses
systemd-boot. In the test VM it showed its menu for 5 seconds at each start:
choose the previous entry there. If no menu shows, hold Space while the machine
starts. A system moved with `bootc switch` keeps its own bootloader, so open the
menu as you did before. An [installer test
run](https://github.com/tuna-os/tromso/actions/runs/52908521932) has run `bootc
rollback` in a virtual machine. **No test has chosen an entry in the boot menu.**

After a rollback, do not run `sudo bootc upgrade` until a fixed build exists, or
the bad version comes back. On an ostree-backend system, also stop the
[automatic updates](#update). A rollback is not a backup of your files. If no
deployment boots, this repository documents no way to repair the system, so keep
copies of your files on another device.

Maintainers who must withdraw a bad release use the
[rollback runbook](../runbooks/rollback-a-bad-stable-release.md). It does not
change an installed machine until that machine updates.

## Support status

- Status: Alpha. There is no `:stable` tag or `stable` branch yet.
- Only the most recent build of each tag has active support. `latest` is
  supported; `<git-sha>` and `nightly-<YYYYMMDD>` are best effort. See
  [Supported Versions](../SECURITY.md#supported-versions).
- Report bugs in [GitHub issues](https://github.com/tuna-os/tromso/issues).
  Report vulnerabilities privately, as [SECURITY.md](../SECURITY.md) describes.
- The evidence that a release still needs is in the
  [roadmap](../ROADMAP.md#release-readiness).

## Known limitations

- **Installation:** there is no installer or published ISO for new users. The
  [`bootc switch` route](INSTALL.md#install) is not tested from another
  distribution.
- **Automatic updates:** a system from the installer has none, so update it by
  hand. On an ostree-backend system they can restart the machine, which is not
  tested. `uupd` is missing from the image. See [Update](#update).
- **Secure Boot** is incomplete. The live ISO needs it off. Keep Secure Boot off
  on an installed system too: shim support in the installer is still open
  ([fisherman#521](https://github.com/tuna-os/fisherman/issues/521)). The
  initramfs and the kernel command line have no signature. Boot with shim and the
  tunaOS key, MokManager and real hardware are not tested. See
  [Secure Boot](secure-boot.md).
- **No enforcing mandatory access control.** SELinux is disabled and AppArmor
  does not take its place. See
  [Mandatory Access Control](ARCHITECTURE.md#9-mandatory-access-control).
- **Hardware** is not tested. The install tests run in virtual machines.
- **aarch64** images are built only on request, have no Secure Boot layer and
  are not part of the promotion tests.
- **NVIDIA** driver elements are not in the image.
- **Remote access:** SSH is off after installation.
- **Not tested:** `bootc upgrade`, the boot menu rollback, and installation
  beside another operating system.
