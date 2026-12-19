# Branding audit for issue #373

## Branding from tunaos.toml

Tromso takes its brand from `tunaos.toml` in tuna-os/tunaOS. The
`[[sibling_images]]` record `tromso` gives the name, accent, base and splash.
`[project]` and `[defaults.branding]` give the project name and the URLs.
`branding/tunaos.pin` names the tunaOS commit. Renovate moves that pin.

`scripts/render-branding.sh` runs the
[tunaOS renderer](https://github.com/tuna-os/tunaOS/blob/main/scripts/branding/render-sibling-branding.py)
at that commit. It writes
`files/branding/generated/`. Do not edit those files.

| surface | generated file | installed by |
|---|---|---|
| os-release branding keys | `os-release` | `include/branding-os-release.yml` |
| fastfetch and its lettermark | `rootfs/etc/xdg/fastfetch/`, `rootfs/usr/share/tunaos/fastfetch/` | `elements/tromso/branding.bst` |
| console banner | `rootfs/etc/issue` | `elements/tromso/branding.bst` |
| logo (`LOGO`), KDE About page | `rootfs/usr/share/pixmaps/`, `rootfs/etc/xdg/kcm-about-distrorc` | `elements/tromso/branding.bst` |
| splash selection | `rootfs/usr/share/plymouth/plymouthd.defaults` | `elements/tromso/branding.bst` |
| ISO label, boot entry, live hostname, installer names | `branding.env` | `tromso/src/build-iso.sh`, `tromso/src/configure-live.sh` |
| runtime check | `rootfs/usr/libexec/tunaos/verify-sibling-branding` | `elements/tromso/branding.bst` |

To change the brand, edit `tunaos.toml` in tunaOS. Then move the pin and run
`scripts/render-branding.sh`. `tests/pytest/test_branding_from_config.py`
fails when the files differ from the pinned config. It also runs
`scripts/check-branding-hardcodes.sh`, which fails on a brand value
outside the generated files.

The check runs on each boot and prints `TUNAOS_BRANDING_OK` or
`TUNAOS_BRANDING_FAIL` on the console. The ISO boot gate in
`build-iso.yml` needs `TUNAOS_BRANDING_OK`. The plain install test fails
on `TUNAOS_BRANDING_FAIL`.

The splash theme itself, breeze-bgrt, comes from KDE Linux's sources
(`elements/tromso/plymouth-theme.bst`). The config selects it by name.

Source audit: 2026-10-24, upstream `main` at `33c6bea`.
This inventories repository inputs; it does not certify published images,
the website, third-party asset permissions, or community agreement.

## Existing removal

[PR #301](https://github.com/tuna-os/tromso/pull/301) merged as
`6d470c64fade4324c8c5b0ea59225e601c516a92` on `main`. It removed the
Aurora logo directory, character artwork, look-and-feel packages, and the
logo, wallpaper and Aurora guide elements. README records attribution and
non-affiliation. The selected look-and-feel is stock Breeze Dark; fastfetch
selects the builtin `kdelinux` logo. This is not a new Tromso logo.

`elements/tromso/image-overlay.bst` fetches Aurora configuration and deletes
PNG, JPG, JPEG, JXL, SVG, SVGZ, WebP and GIF files before it stages the files. That guard
covers this overlay, not every image input or downloadable package.

## Remaining source findings

The Aurora `kcm-about-distrorc` and `ksplashrc` are gone. The rendered
`/etc/xdg/kcm-about-distrorc` replaces the first. Plasma's default splash
replaces the second.

Paths below are relative to
`files/tromso/aurora-common/system_files/shared/usr/share/`.
`elements/tromso/common.bst` copies this vendored `usr` tree into the image.

| Surface | File | Finding |
| --- | --- | --- |
| Lock screen | `kde-settings/kde-profile/default/xdg/kscreenlockerrc` | Image and preview point to `/usr/share/wallpapers/Aurora/`, whose provider was removed. |
| Welcome | `plasma/plasma-welcome/intro-customization.desktop` | Welcomes users to Aurora, requests `distributor-logo`, and links Aurora's blog. |
| Favorites | `kde-settings/kde-profile/default/xdg/kicker-extra-favoritesrc` | Refers to removed `dev.getaurora.aurora-docs.desktop`. |
| Optional artwork | `ublue-os/homebrew/artwork.Brewfile` | Lists `aurora-wallpapers`. A package entry is not evidence that the wallpapers are installed in a published image. |
| Terminal messaging | `ublue-os/motd/template.md` | Welcomes users to Aurora and directs support links to Aurora. |

The only image-extension file found under `files/tromso` is
`aurora-common/system_files/shared/usr/share/icons/hicolor/scalable/apps/framework.svg`.
Its filename does not establish authorship or permission. Source URLs,
licenses and provenance comments must retain attribution when contributors
adapt configuration.

## Follow-up and acceptance evidence

- Correct stale configuration and desktop messages in a follow-up.
  Verify the About page, welcome, splash, lock screen and favorites in a
  booted image. Check the installation path for optional artwork separately.
- Inspect the published OCI image and live ISO for logo assets and
  stale references. Record image digests and screenshots; this audit
  cannot establish what an older artifact contains.
- Audit website assets in the repository or service that publishes them.
  This checkout provides no evidence that the published website is clear.
- A maintainer should respond to the designer in
  [#305](https://github.com/tuna-os/tromso/issues/305). Refer to #301 and
  explain any remaining remediation. Do not claim designer approval or
  promise a deadline without an agreed owner.
- Maintainers should choose the replacement identity and approve the design
  collaboration brief before outreach to KDE VDG or community designers.
  Record contributor names, consent to credit, asset provenance and usage
  terms before publication of accepted artwork. This audit records no outreach
  or permission grant.

[#373](https://github.com/tuna-os/tromso/issues/373) remains open for those
implementation, publication and community outcomes; #301 alone does not
establish all of its success metrics.
