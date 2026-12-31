# Install, update and recover Tromsø

Tromsø is **Alpha**. There is no stable release yet. See the
[release gate](../ROADMAP.md#first-stable-release).

## Before you start

- **Use a machine you can reinstall.** Keep a copy of your files elsewhere.
- **x86_64 only.** aarch64 images are built on request, and no release covers them.
- **There is no installer for new users yet.** The project publishes no ISO, and
  neither [Escape Hatch](https://github.com/tuna-os/escape-hatch) nor
  [the browser builder](https://iso.tunaos.org) lists Tromsø. The routes below
  are for people who use a terminal.
- **Secure Boot is unproven on hardware.** Turn it off. [Secure
  Boot](secure-boot.md) says what tests have shown.

## Install

To move a machine that already runs a `bootc` system to Tromsø:

```bash
sudo bootc switch ghcr.io/tuna-os/tromso:latest
sudo systemctl reboot
```

This route has no test from another distribution. To try Tromsø with no risk to
your machine, build a disk image and boot it in a virtual machine: see [Quick
Start](../README.md#quick-start).

At the first boot the system downloads the default applications from Flathub,
for example Firefox. This needs a network connection.

### Follow the stable channel

After the first stable release, a system follows it only if you switch:

```bash
sudo bootc switch ghcr.io/tuna-os/tromso:stable
sudo systemctl reboot
```

`latest` changes each day. `stable` changes only when a tested build is
promoted. Installer media currently install `latest`.

## Update

To update now, and to see what is installed:

```bash
sudo bootc upgrade
sudo bootc status
```

No test has run `bootc upgrade` on Tromsø. The system accepts an update only if
the project's key signed it ([README](../README.md#verifying-signatures)).

### Automatic updates

This depends on the `bootc` storage backend of the system.

**A system from the Tromsø installer gets no automatic system updates.** It uses
the composefs backend. Run `sudo bootc upgrade` yourself, often, and reboot. The
image enables `bootc-fetch-apply-updates.timer`, but the timer and its service
start only if `/run/ostree-booted` exists, and a composefs system does not have
that file.

**A system with the ostree backend may update and restart itself without
asking.** You can have one if you moved it to Tromsø with `bootc switch`. There
the timer first fires one to three hours after boot, then every eight to ten
hours, and runs `bootc upgrade --apply`, which restarts the machine when there is
a new image. Save your work.

This comes from the source of `bootc` 1.15.1, the version in the image. No test
has checked the timer on a running system. `ls /run/ostree-booted` shows which
case you have: the timer can run only if the file is there.

The image also enables `uupd.timer`, but the `uupd` program is not in the image,
so `uupd.service` fails when the timer starts it. Do not expect automatic updates
of Flatpak applications from it; update them with `flatpak update`. `ujust
update` does not update the system, because it calls `rpm-ostree`, which is not
in the image. `ujust toggle-updates` does not change the `bootc` timer. Homebrew
has its own timers, which no test has checked.

To stop automatic updates on an ostree-backend system (the command does no harm
on a composefs system):

```bash
sudo systemctl disable --now bootc-fetch-apply-updates.timer uupd.timer
```

## Recover from a bad update

The system keeps the previous version. If the desktop still starts:

```bash
sudo bootc rollback
sudo systemctl reboot
```

If it does not start, use the boot menu. A system from the installer uses
systemd-boot. In the test VM it showed its menu for 5 seconds at each start:
choose the previous entry there. If no menu shows, hold Space while the machine
starts. A system moved with `bootc switch` keeps its own bootloader, for example
GRUB, so open the menu as you did before. A test in a virtual machine has run
`bootc rollback`. No test has chosen an entry in the boot menu.

The bad version can come back. Do not run `sudo bootc upgrade` until a fixed
build exists. On an ostree-backend system, also stop the timers with the command
in [Automatic updates](#automatic-updates), as soon as the previous version runs.
A rollback is not a backup of your files. If no version boots, this repository
documents no way to repair the system. Maintainers who must withdraw a release
use [the rollback runbook](../runbooks/rollback-a-bad-stable-release.md).

## Support

- Only the newest build of a tag gets fixes. There is no promised response time.
- Report bugs in [GitHub Issues](https://github.com/tuna-os/tromso/issues). Add
  the output of `sudo bootc status`.
- Report security problems as [SECURITY.md](../SECURITY.md) says.

## Known limitations

| Limitation | Detail |
|---|---|
| No installer in the public builders | See [Before you start](#before-you-start) |
| Secure Boot | Not shown with the project key on hardware |
| aarch64 | Not part of a release |
| Automatic updates | None on a system from the installer: update by hand. On an ostree-backend system they can restart the machine (untested). `uupd` is missing: see [Automatic updates](#automatic-updates) |
| Desktop checks | CI checks that the desktop starts. It does not check the default applications |
