# Secure Boot

Issue: [#516](https://github.com/tuna-os/tromso/issues/516). Policy:
[tuna-os/tunaOS#4955](https://github.com/tuna-os/tunaOS/issues/4955). The
full design, with sources, is `installer-medium/docs/SECURE-BOOT.md` in
tuna-os/tunaOS.

This page tells you what the publish job signs, what it does not sign, and
what no test has shown yet.

## The chain

Tromsø is a `tunaos-key` image. The boot chain is:

1. The firmware starts shim. Microsoft signed that shim for Fedora.
2. shim starts systemd-boot. The file name is `grubx64.efi`, because shim
   looks for that name. The tunaOS key signed it.
3. systemd-boot starts the kernel. shim checks the kernel against the tunaOS
   certificate.

A PC does not know the tunaOS certificate. The owner of the PC adds it one
time, in MokManager, from the file `tunaos-secure-boot.cer` on the ESP. A
virtual machine with no keys gets the key bundle from systemd-boot with no
prompt.

## What the publish job does

BuildStream does not sign. BuildStream keeps each source in its cache, and
CI publishes that cache to GHCR. A key in the build becomes public.

The reusable `build-final.yml` workflow separates the work into three jobs:

1. `build` builds and validates the unsigned image, then pushes it by digest
   to a staging package. It has no Secure Boot key.
2. `secure_boot_sign` runs only on `main` for x86_64. It checks out only the
   pinned `installer-medium/secure-boot` tooling from tuna-os/tunaOS, pulls
   the staged digest, runs `image/sign-image.sh`, and pushes the signed image
   back to staging by digest. It does not check out Tromsø or run its build
   tools, and it never starts the image.
3. `publish` has no key. It pulls the signed digest, checks it with
   `image/verify-image.sh`, then pushes public tags. For non-x86_64 images it
   publishes the unsigned digest, as there is no aarch64 Secure Boot layer.
   The job removes this run's staging versions after publication.

A main x86_64 publish cannot proceed unless signing succeeds. The public
tags, cosign signature and promotion therefore refer to the signed digest.

The layer holds these files:

| File | Content |
|---|---|
| `/usr/lib/systemd/boot/efi/systemd-bootx64.efi.signed` | systemd-boot with the tunaOS signature |
| `/usr/lib/systemd/boot/efi/systemd-bootx64.efi` | systemd-boot with no signature |
| `/usr/lib/modules/<version>/vmlinuz` | the kernel with the tunaOS signature |
| `/usr/lib/tunaos/secure-boot/shimx64.efi`, `mmx64.efi` | the Fedora shim and MokManager |
| `/usr/lib/tunaos/secure-boot/tunaos-secure-boot.cer` | the public certificate |
| `/usr/lib/tunaos/secure-boot/keys/auto/` | the key bundle for systemd-boot |
| `/usr/lib/tunaos/secure-boot/mode` | the text `tunaos-key` |
| `/usr/lib/tunaos/secure-boot/provenance.toml` | the pin of the shim |
| `/usr/bin/tuna-secure-boot` | the helper for the installer |

## The shim

tunaOS builds no shim. The layer holds `shim-x64-16.1-7` from Fedora, byte
for byte. Dakota uses the same file. The pin is `image/shim.toml` in the
tunaOS repository: the Koji URL, the sha256, the source package and the
licence (BSD-3-Clause). The upstream is `rhboot/shim`.

## What has no signature

Be exact about the limits.

- **The initramfs and the kernel command line.** The image has no UKI. The
  boot entry names a kernel, an initramfs and a command line. Only the
  kernel has a signature. The command line holds the composefs digest of
  the root. A person who can write to the ESP can change the initramfs or
  the digest. Secure Boot does not stop that.
- **Kernel modules.** The tunaOS key does not sign them. The build of the
  default kernel signs its modules with a new RSA key, and the kernel trusts
  that key. The private key is only in the sandbox's `/tmp`, and the build
  deletes it, so the kernel is not reproducible. With Secure Boot on,
  `CONFIG_IMA_ARCH_POLICY=y` makes the kernel call
  `set_module_sig_enforced()`. The module loader then checks the signature
  at the end of each module against the built-in key. It refuses a module
  that has no valid signature: an unsigned one, one that another key
  signed, or one whose signature a strip removed. For the last case,
  `linux.bst` sets `strip-binaries: ''`. CI has a boot test with Secure Boot
  on (`scripts/secure-boot-test.sh`), which the `boot_test` job runs when the
  `boot_test` input is true (step 4 of #516). It passed for the default x86_64
  image in [run 52597994930](https://github.com/tuna-os/tromso/actions/runs/52597994930)
  of `build-tromso-multirunner.yml`, on the head of #738
  (`b2181f33ceec9dd3ae056fcd636d3ffd45496160`), not on a published image. The
  script fails unless Secure Boot is on, `sig_enforce` is `Y`, the test modules
  load, no module is rejected and an unsigned copy of a module is refused. The
  run used a throwaway key, not the tunaOS key, with no shim and no
  MokManager.

  The initramfs holds copies of some modules, and it has its own cache entry.
  `scripts/check-image-invariants.sh` runs
  `scripts/check-initramfs-signers.py` on the exported image. It fails when a
  module below `kernel/` in the initramfs has no signature, has another
  signer than the same module in the image, or has a key that is not built
  into `vmlinuz`. It compares the certificate serial number or key id, not the
  CN, which is the same on every build. It has not yet run against a real
  image.
- **The aarch64 image.** It has no layer.
- **The live ISO.** `tromso/src/build-iso.sh` copies the systemd-boot with
  no signature. The ISO boots with Secure Boot off, as before.
- **The installed ESP.** bootc copies the signed systemd-boot only. A
  system from the old installer has no shim on its ESP. It boots with
  Secure Boot off, or with the tunaOS key in the firmware. The new
  installer daemon must copy shim (tuna-os/fisherman#521).

## Who can use the key

The key is the secret `TUNAOS_SB_KEY`. The certificate is the secret
`TUNAOS_SB_CERT`. Only the `secure_boot_sign` job in `build-final.yml` names
the `secure-boot-signing` environment, and only its `Sign image` step reads
them. A pull request from a fork gets no secret.

### The target

The two secrets belong to the GitHub environment `secure-boot-signing` of
this repository. GitHub gives an environment secret only to a job that names
the environment. The branch policy of the environment admits `main`
only, and GitHub rejects a job that names the environment on any
other branch. A workflow on a branch thus cannot read the key.

The `secure_boot_sign` job is gated to `main`, x86_64 and a publishing run.
The environment branch policy also admits `main` only.
`tests/pytest/test_secure_boot_environment.py` fails if another job names the
environment, if the signing job adds a step outside its allowlist, or if a
workflow reads the two secrets elsewhere.

### The state on 2026-11-25

- The environment exists in tuna-os/tunaOS, tuna-os/tromso and
  tuna-os/brussels, with the branch policy `main`.
- The environment holds no secret yet. `TUNAOS_SB_KEY` and `TUNAOS_SB_CERT`
  are still organisation secrets, and the three repositories can read them.
- A person with write access can still add a workflow on a branch. That
  workflow can read the key until the owner moves it.

Until the owner moves the key, `build-tromso-multirunner.yml` passes the two
organisation secrets by name to `build-final.yml`, where only the
`secure_boot_sign` job reads them. This is the same key that Brussels uses. An
environment secret has priority over a passed secret. If neither exists, a
main x86_64 publish fails at signing and does not update public image tags.

### What the owner must do

GitHub does not give a secret back, so only a person who has the key file
can move it. The owner runs `tunaos-secure-boot-lockdown.sh` with the key
file from the backup. For each of the three repositories the script sets
the two secrets in the environment. Then it deletes the two organisation
secrets.

### The limits that stay

- The Secure Boot signing job does not run on `stable`. No workflow starts a
  build on `stable`: `promote-stable.yml` copies the tested digest. Do not
  admit `stable` in the environment. No ruleset protects that name, so a
  person with write access could create it and start another workflow.
- The environment has no required reviewers. A change that merges to `main`
  can use the key with no second approval.
- The same key signs systemd-boot and the kernel. On a machine that gets
  the key bundle, that key is also the platform key. The key has no offline
  root.

## What a test has shown

| Claim | State |
|---|---|
| `sign-image.sh` and `verify-image.sh` work on the published Tromsø image | Shown with a throwaway key, on a local machine. `bootc container lint` gives the same result before and after. See tuna-os/tunaOS#4963. |
| The publish job signs with the real key | Not shown. The nightly build must pass first. |
| The image boots with Secure Boot on, and the kernel loads its modules | Shown for the default x86_64 image in run 52597994930, with a throwaway key and no shim (step 4 of #516). Not shown with shim and the tunaOS key, or on hardware. |
| MokManager accepts the certificate on a PC | Not shown. |

`files/boot-keys/` is a different thing. It holds the old key Makefile from
the GNOME OS recipe. The image does not use it, and
`check-release-keys.py` still rejects its test keys.
