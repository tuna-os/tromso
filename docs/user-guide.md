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

To try Tromsø now, build a live ISO on your own computer from a checkout of this
repository. You need Podman and [`just`](https://github.com/casey/just).

```bash
just iso-sd-boot tromso   # writes output/tromso-live.iso
just boot-iso-vnc tromso  # boots it in QEMU
```

The ISO uses the image that `tromso/payload_ref` names. It boots on x86_64 UEFI
with **Secure Boot off**. The live session starts the installer. The installer
has a disk step and an encryption step.

- Installation can erase the disk that you select. Back up your data first.
- If you encrypt the disk, keep the passphrase. This repository documents no way
  to recover or reset it.
- CI tests plain and encrypted installs in a VM, and drives the installer
  backend from a script. Those tests do not click through the graphical
  installer.

## Update

An installed system updates from the container registry with
[bootc](https://bootc-dev.github.io/bootc/):

```bash
sudo bootc status    # the image you run, and any staged image
sudo bootc upgrade   # download and stage the newest image
sudo systemctl reboot
```

`bootc upgrade` has not been tested on Tromsø. Do not rely on automatic updates:
no test has shown one. Do not use `ujust update`: it can call `rpm-ostree`,
which Tromsø does not use.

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

If the system does not boot, choose the previous entry in the boot menu, if one
is shown. **No test has shown either method on Tromsø.** A rollback is not a
backup of your files. If no deployment boots, install again from an installer
medium; assume that this erases the disk.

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

- **Secure Boot** is incomplete. The live ISO needs it off. The initramfs and
  the kernel command line have no signature. Boot with shim and the tunaOS key,
  MokManager and real hardware are not tested. See [Secure Boot](secure-boot.md).
- **No enforcing mandatory access control.** SELinux is disabled and AppArmor
  does not take its place. See
  [Mandatory Access Control](ARCHITECTURE.md#9-mandatory-access-control).
- **Hardware** is not tested. The install tests run in virtual machines.
- **aarch64** images are built only on request, have no Secure Boot layer and
  are not part of the promotion tests.
- **NVIDIA** driver elements are not in the image.
- **Remote access:** SSH is off after installation.
- **Not tested:** `bootc upgrade`, `bootc rollback`, and installation beside
  another operating system.
