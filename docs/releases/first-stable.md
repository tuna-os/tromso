# DRAFT: first stable Tromsø release

> **DRAFT. Not released and not approved.** There is no `:stable` tag and no
> `stable` branch. [#801](https://github.com/tuna-os/tromso/issues/801) tracks
> the release, and the [gate](../../ROADMAP.md#first-stable-release) is in the
> roadmap. The evidence below is as of 2026-12-31.

**There is no installer or published ISO for new users.** A machine that already
runs a `bootc` system can move to Tromsø with `bootc switch`, but no test has
tried that from another distribution. Tromsø is in Alpha. Do not use it on a
machine or with data that you cannot lose.

**The candidate below is superseded.** `ef5be47` has no working automatic
updater: it enables `uupd.timer` without the `uupd` program. The next candidate
is the first scheduled build that contains the fix and the `ujust update` fix
([#808](https://github.com/tuna-os/tromso/issues/808)). Its evidence is still to be
produced, and the recorded runs stay as evidence for `ef5be47` only.

**Automatic updates are included from that build on, and are not tested on a
running system.** See [Update](#install-update-and-recovery).

## Candidate

Superseded, see above.

- Commit: `ef5be476f48a7f730886a22afb48b53e3f7c1b1c`
- Image:
  `ghcr.io/tuna-os/tromso@sha256:a0fae113ba086ee09dbacfba0942e12e1d22f02178908d83dfe30edaef221123`
- Desktop: the screenshots show **KDE Plasma 6.7 Dev**, a development version
  of Plasma, with the notice "Visit bugs.kde.org to report issues".

## Evidence

| Check | Run | Result |
|---|---|---|
| Scheduled build of the candidate | [52699100294](https://github.com/tuna-os/tromso/actions/runs/52699100294) | Passed |
| `Qualify release candidate` (ISO boot, plain install, encrypted install) | [52908469972](https://github.com/tuna-os/tromso/actions/runs/52908469972) | Passed. The workflow ran from `main` at `04f4e86` and tested the newest successful build, `ef5be47` |
| `Image installer (tromso:kde)`, `publish` off, `candidate` empty | [52908521932](https://github.com/tuna-os/tromso/actions/runs/52908521932) | All seven stages passed as CD-ROM and as USB disk. `:latest` resolved to the candidate digest |
| `Rollback :stable` dry run | [52906458025](https://github.com/tuna-os/tromso/actions/runs/52906458025) | Passed |

### What was tested

x86_64 virtual machines under QEMU with KVM. The image installer run clicked
through the graphical installer, installed to a 64 GiB virtual disk with TPM
encryption, unlocked the disk with the TPM, checked that the recovery key opens
it, and logged in with the account that the installer made. No real hardware was
tested.

### Stage 7, the switch stage

The `candidate` input was empty, but stage 7 did not stay a marker. The pinned
tunaOS workflow then picks a digest itself, and it picked the candidate digest.
The installed system runs the installer medium's own build of that image, which
has a different digest (`sha256:39cff937…`). On both media, the test:

1. ran `bootc switch` to the candidate digest and rebooted into it;
2. ran `bootc rollback` and rebooted into the installed build.

This is a switch between two builds of the same image. It is not an update from
an older release, and it does not test `bootc upgrade`. After each reboot the
screenshot shows the login screen; the test did not log in again.

### Installed desktop screenshots

- The Plasma session starts, with a panel that has application launchers,
  Firefox and a system tray.
- An app store window (it looks like Bazaar) is open and covers most of the
  desktop.
- The login screen offers Plasma (Wayland) and shows the test user. Its keyboard
  layout selector reads `??` and `zz` instead of a layout name.
- `systemctl --failed`, run a few minutes after boot, listed no system unit. That
  was before `uupd.timer` was due to fire.
  User units were not listed.
- The serial logs of the installed system repeat
  `systemd-resolved: Failed to open /etc/resolv.conf: Permission denied`. They
  also have `kwin_wayland` warnings: `MESA-EGL: failed to create dri2 screen`
  and a QML `TypeError` in `VirtualKeyboard_wayland.qml`. The effect of these
  was not checked.
- No check confirms that the preconfigured Flatpaks are all present.

The final screenshots of the plain and encrypted installs in the qualification
run show the login screen with no user listed, so they do not show a desktop.
The live session screenshot shows the Plasma 6.7 Dev desktop.

The maintainer's review of the screenshots is still pending.

## Install, update and recovery

The [install guide](../INSTALL.md) has the commands. The [user
guide](../user-guide.md) says more about what tests have shown.

- [Install](../INSTALL.md#install): no published ISO and no installer for new
  users. From an existing `bootc` system:

  ```bash
  sudo bootc switch ghcr.io/tuna-os/tromso:latest
  sudo systemctl reboot
  ```

  No test has tried this from another distribution. After the release, [switch to
  `:stable`](../INSTALL.md#follow-the-stable-channel) to follow it:

  ```bash
  sudo bootc switch ghcr.io/tuna-os/tromso:stable
  sudo systemctl reboot
  ```

- To try it without changing a machine, [build the live ISO](../user-guide.md#install)
  and boot it in a virtual machine. It needs UEFI with Secure Boot off.
  Publication of the installer image is a manual step that is off by default.
  Escape Hatch and <https://iso.tunaos.org> do not list Tromsø.
- If you run the installer anyway: it can erase the selected disk, so back up
  first. Keep the passphrase of an encrypted disk, because this repository
  documents no way to recover or reset it. Keep Secure Boot off.
- [Update](../INSTALL.md#update): `sudo bootc upgrade`, which no test has run.
  [Automatic updates](../INSTALL.md#automatic-updates) come from `uupd`, which
  `uupd.timer` starts. It is not tested on a running system. It stages updates
  and does not restart the machine, and `bootc-fetch-apply-updates.timer` is
  masked. This describes the next candidate, not `ef5be47`. To stop automatic
  updates:

  ```bash
  sudo systemctl disable --now uupd.timer uupd-resume.timer
  ```

- [Recovery](../INSTALL.md#recover-from-a-bad-update): `sudo bootc rollback`,
  then `sudo systemctl reboot`. Stage 7 above ran this once per medium in a VM.
  If the system does not start, use the boot menu. A system from the installer
  uses systemd-boot; the test VM showed its menu for 5 seconds at each start. If
  no menu shows, hold Space while the machine starts. A system moved with `bootc
  switch` keeps its own bootloader and its menu. No test has chosen an entry in
  the menu. After a rollback, do not run `sudo bootc upgrade` until a fixed
  build exists, and stop automatic updates too. A
  rollback is not a backup. If no deployment boots, this repository documents no
  way to repair the system.

## Support status

See [Support status](../user-guide.md#support-status). Tromsø is Alpha. Only the
most recent build of each tag has active support: `latest` is supported, and
`<git-sha>` and `nightly-<YYYYMMDD>` are best effort. Report bugs in
[GitHub issues](https://github.com/tuna-os/tromso/issues), and vulnerabilities
privately as [SECURITY.md](../../SECURITY.md) describes.

## Known limitations

See [Known limitations](../user-guide.md#known-limitations).

- There is no installer or published ISO for new users. The `bootc switch` route
  is not tested from another distribution.
- Automatic updates through `uupd` are included, but not tested on a running
  system. `ef5be47` does not have them.
- Secure Boot is incomplete. The live ISO needs it off, and it must stay off on
  an installed system: shim support in the installer is still open
  ([fisherman#521](https://github.com/tuna-os/fisherman/issues/521)). The
  initramfs and the kernel command line have no signature. Boot with shim and
  the tunaOS key, MokManager and real hardware are not tested.
- No enforcing mandatory access control: SELinux is disabled and AppArmor does
  not take its place.
- Hardware is not tested.
- aarch64 images are built only on request, have no Secure Boot layer and are
  not part of the promotion tests.
- NVIDIA driver elements are not in the image.
- SSH is off after installation.
- Not tested: `bootc upgrade`, the boot menu rollback, and installation beside
  another operating system.

## Before promotion

The next candidate is the first scheduled build that contains `uupd` and the
`ujust update` fix ([#808](https://github.com/tuna-os/tromso/issues/808)). It
needs all of these again:

- `Qualify release candidate`;
- the `Image installer (tromso:kde)` run;
- the screenshot review;
- the `Rollback :stable` dry run.

Then update the candidate, the evidence and the decision record in this file.

`Promote main to stable` does **not** take a pinned digest. It selects the newest
successful `main` build at the time it is dispatched. It runs the ISO, plain and
encrypted gates again on that build, but not the image installer or the rollback
dry run. The daily build starts at 00:30 UTC. If a build newer than the tested
candidate exists at dispatch, repeat the image installer run, the screenshot
review and the rollback dry run for it before promotion.

Enabling the workflow also turns on its weekly schedule (Tuesday 09:00 UTC),
which promotes each candidate that passes the workflow's own gates.

## Decision record

| Item | Value |
|---|---|
| Candidate commit | `ef5be476f48a7f730886a22afb48b53e3f7c1b1c` (superseded) |
| Image digest | `sha256:a0fae113ba086ee09dbacfba0942e12e1d22f02178908d83dfe30edaef221123` |
| Evidence | The [runs above](#evidence) |
| Tested configurations | x86_64 QEMU virtual machines only |
| Known limitations and support | [Above](#known-limitations) |
| Rollback | [Recovery](../INSTALL.md#recover-from-a-bad-update) for a machine; the [runbook](../../runbooks/rollback-a-bad-stable-release.md) to withdraw a release |
| Approval | **Pending** |
