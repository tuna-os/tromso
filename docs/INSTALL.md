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

The image includes `uupd`, and `uupd.timer` is its automatic updater. This is
**not tested on a running system**, so check with `sudo bootc status` and run
`sudo bootc upgrade` yourself if no new image arrives.

As the units and the `uupd` 1.5.10 source read, `uupd` runs every six hours, and
after sleep, on AC power only. It skips the run on a metered network or when the
machine is busy. It runs `bootc upgrade` and updates Flatpak applications and
Homebrew packages. It does not restart the machine: a new system image starts at
your next reboot.

`bootc-fetch-apply-updates.timer`, which restarts the machine when there is a new
image, is masked.

To update by hand, `ujust update` runs `sudo bootc upgrade` and then updates
Flatpak applications and Homebrew packages. It does not restart the machine. In
a build from before this command was fixed
([#808](https://github.com/tuna-os/tromso/issues/808)), it calls `rpm-ostree`,
which is not in the image: run `sudo bootc upgrade` there.

To stop automatic updates, run `ujust toggle-updates`, or:

```bash
sudo systemctl disable --now uupd.timer uupd-resume.timer
```

A build from before `uupd` was added, such as `ef5be47`, does not have it. Run
`sudo bootc upgrade` once on such a system to get it.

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
build exists. Also stop the timers with the command in [Automatic
updates](#automatic-updates) as soon as the previous version runs.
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
| Automatic updates | `uupd` is included, not tested on a running system: see [Automatic updates](#automatic-updates) |
| Desktop checks | CI checks that the desktop starts. It does not check the default applications |
