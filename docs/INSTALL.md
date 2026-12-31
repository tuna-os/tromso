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

**The system may update and restart itself without asking.** The image enables
`bootc-fetch-apply-updates.timer`. It first fires one hour after boot, then about
every eight hours, and runs `bootc upgrade --apply`, which restarts the machine
when there is a new image. Save your work. No test has shown this timer at work.

The image also enables `uupd.timer`, but the `uupd` program is not in the image,
so `uupd.service` fails when the timer starts it. Do not expect automatic updates
of Flatpak applications from it; update them with `flatpak update`. `ujust
update` does not update the system, because it calls `rpm-ostree`, which is not
in the image. `ujust toggle-updates` does not change the `bootc` timer. Homebrew
has its own timers, which no test has checked.

To stop automatic updates:

```bash
sudo systemctl disable --now bootc-fetch-apply-updates.timer uupd.timer
```

## Recover from a bad update

The system keeps the previous version. If the desktop still starts:

```bash
sudo bootc rollback
sudo systemctl reboot
```

If it does not start, hold Space while the machine starts to show the boot menu,
and choose the previous entry. A test in a virtual machine has run `bootc
rollback`. No test has used the boot menu.

The automatic update can install the bad version again. As soon as the previous
version runs, stop the timers with the command in [Automatic
updates](#automatic-updates), until a fixed build exists. A rollback is not a
backup of your files. If no version boots, this repository documents no way to
repair the system. Maintainers who must withdraw a release use [the rollback
runbook](../runbooks/rollback-a-bad-stable-release.md).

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
| Automatic updates | Untested, and can restart the machine. `uupd` is missing: see [Automatic updates](#automatic-updates) |
| Desktop checks | CI checks that the desktop starts. It does not check the default applications |
