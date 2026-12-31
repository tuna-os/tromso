# DRAFT: first stable Tromsø release

> **DRAFT. Not released and not approved.** There is no `:stable` tag and no
> `stable` branch. [#801](https://github.com/tuna-os/tromso/issues/801) tracks
> the release, and the [gate](../../ROADMAP.md#first-stable-release) is in the
> roadmap. The evidence below is as of 2026-12-31.

**There is no documented way to install Tromsø on a machine yet.** Tromsø is in
Alpha. Do not use it on a machine or with data that you cannot lose.

## Candidate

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
- No failed system unit was listed. User units were not listed.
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

- [Install](../user-guide.md#install): no published ISO, and no documented way
  to install on a machine. You can try the live session in a virtual machine
  with an ISO that you build yourself. It needs UEFI with Secure Boot off.
  Publication of the installer image is a manual step that is off by default.
  Escape Hatch and <https://iso.tunaos.org> do not list Tromsø.
- If you run the installer anyway: it can erase the selected disk, so back up
  first. Keep the passphrase of an encrypted disk, because this repository
  documents no way to recover or reset it. Keep Secure Boot off.
- [Update](../user-guide.md#update): `bootc upgrade` has not been tested. No
  test has shown automatic updates. Do not use `ujust update`.
- [Recovery](../user-guide.md#recovery): `sudo bootc rollback`, or the previous
  boot menu entry if one is shown. The user guide says that no test has shown
  either on Tromsø. Stage 7 above has now run `bootc rollback` once per medium
  in a VM; the boot menu method is still untested. A rollback is not a backup.
  If no deployment boots, this repository documents no way to repair the system.

## Support status

See [Support status](../user-guide.md#support-status). Tromsø is Alpha. Only the
most recent build of each tag has active support: `latest` is supported, and
`<git-sha>` and `nightly-<YYYYMMDD>` are best effort. Report bugs in
[GitHub issues](https://github.com/tuna-os/tromso/issues), and vulnerabilities
privately as [SECURITY.md](../../SECURITY.md) describes.

## Known limitations

See [Known limitations](../user-guide.md#known-limitations).

- Installation has no documented procedure yet.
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
- Not tested: `bootc upgrade`, and installation beside another operating system.
  For `bootc rollback`, see Recovery above.

## Before promotion

`Promote main to stable` does **not** take a pinned digest. It selects the newest
successful `main` build at the time it is dispatched. It runs the ISO, plain and
encrypted gates again on that build, but not the image installer or the rollback
dry run.

The daily build starts at 00:30 UTC. If a newer build exists at dispatch, repeat
these for it before promotion:

- the `Image installer (tromso:kde)` run;
- the screenshot review;
- the `Rollback :stable` dry run.

Then update the candidate and the evidence in this file.

Enabling the workflow also turns on its weekly schedule (Tuesday 09:00 UTC),
which promotes each candidate that passes the workflow's own gates.

## Decision record

| Item | Value |
|---|---|
| Candidate commit | `ef5be476f48a7f730886a22afb48b53e3f7c1b1c` |
| Image digest | `sha256:a0fae113ba086ee09dbacfba0942e12e1d22f02178908d83dfe30edaef221123` |
| Evidence | The [runs above](#evidence) |
| Tested configurations | x86_64 QEMU virtual machines only |
| Known limitations and support | [Above](#known-limitations) |
| Rollback | [Recovery](../user-guide.md#recovery) for a machine; the [runbook](../../runbooks/rollback-a-bad-stable-release.md) to withdraw a release |
| Approval | **Pending** |
