# CI & ISO pipeline

How Tromsø gets from `.bst` elements to a bootable, installable live ISO —
and how to debug it when it breaks. (Same architecture as tuna-os/brussels;
patterns originate in projectbluefin/dakota and dakota-iso.)

## Secure Boot key guard

OCI builds for both architectures and ISO builds check signature inputs before
the build and publication. They use `files/boot-keys/check-release-keys.py --release`.
Public snakeoil modes/identities and malformed certificates fail the job.
Never trust these development keys.

The pipeline signs artifacts with cosign keyless, not the legacy Secure Boot Makefile. Read
[the key policy](../files/boot-keys/README.md) before you enable Secure Boot.
This guard prevents the regression in #219 that accepted public keys as
signature inputs. It does not audit signatures inside existing artifacts.

## Secure Boot layer and the image installer

The publish path of `build-final.yml` adds the Secure Boot files to the image
as one layer, before the push. BuildStream does not sign, and the key guard
above does not change. Read [Secure Boot](secure-boot.md) for the chain, the
limits and the test state.

`image-installer.yml` calls the 7-stage installer workflow of tuna-os/tunaOS
for the cell `tromso:kde`. It is dispatch-only, and it does not publish by
default. The ISO workflows below stay the release path
([#516](https://github.com/tuna-os/tromso/issues/516)).

## Secure Boot boot test

With `boot_test=true`, the `boot_test` job boots the installed plain disk once
more with Secure Boot on (`scripts/secure-boot-test.sh`). The script makes a
key for the run, signs the EFI binaries of the disk with it and enrols it in
the firmware of the VM. It checks that the kernel enforces module signatures,
loads its own modules and refuses an unsigned one. It covers no shim, no
MokManager and not the tunaOS key. The logs are in
`tromso-qemu-secureboot-*.log` in the job's artifact.

## Boot gate

`boot-gate.yml` installs the signed image from staging to a disk on ext4 and
boots it with the boot gate harness of tuna-os/tunaOS, before
`publish` moves `latest`. A failure stops `publish`, so no tag moves. The image
decides the verdict itself: `files/boot-contract/` runs only with the kernel
argument `tunaos.e2e`. It checks that SDDM
is the display manager, that the greeter runs and stays, and that the session
file is there. The branding check must pass too.

The gate stops at the login screen and does not log in. It runs for the signed
x86_64 image of `main` only. The aarch64 image has no gate, and `tromso-ogc`
has its own boot test (`scripts/ogc-boot-test.sh`).

A pull request that changes the contract or the workflow tests its contract on
the published `latest`. To test a digest that is already on GHCR, dispatch
`boot-gate.yml` with it. Neither moves a tag. The serial log and the
screenshots are in the artifact `boot-gate-*`.

## Build chain

```
elements/**  ──►  Build Tromso (Multi-Runner)  ──►  ghcr.io/tuna-os/tromso:latest
                        │ (workflow_run)
                        ▼
              Build local ISO → UEFI boot gate → (manual dispatch on main only) sign → Actions artifacts
                        │
                        ▼ (boot gate: TROMSO_LIVE_READY on serial + screenshot)
              LUKS Install End-to-End Test (PR round-robin / weekly / dispatch)
```

### OGC variant (`build-tromso-ogc.yml`)

On `main`, a scheduled or dispatched run publishes
`ghcr.io/tuna-os/tromso-ogc` after its own boot gate ([OGC.md](OGC.md)). The
job `publish` calls `build-final.yml` with `skip_cas_merge`, and the job
`sign_final` makes the two signatures. The keyless identity of `tromso-ogc` is
`build-tromso-ogc.yml`. No stable promotion includes this image.

### Multi-runner build (`build-tromso-multirunner.yml`)

The plan, core, and parallel dependency chunks (steps 1-3) use the shared
[tuna-os/bst-ci](https://github.com/tuna-os/bst-ci) reusable workflow. Each
BuildStream desktop repository uses this workflow, with different image names,
targets, and chunk counts. Step 4 uses the `build-final.yml` workflow of this
repository. Both architectures use this one copy of the steps (#314).

The `sign_final` jobs of `build-tromso-multirunner.yml` sign the pushed
digest. The first signature uses cosign without a key. The Fulcio certificate
thus keeps the identity of `build-tromso-multirunner.yml`. The verification
instructions in README.md use that identity. `build-final.yml` has no
`id-token` permission.

The second signature uses the private key that matches `cosign.pub`. The jobs
get it from the `COSIGN_PRIVATE_KEY` secret of the `release` environment
(#618). The `Sign image (cosign key)` step in each `sign_final` job fails the
job when the secret is unset, so no unsigned image reaches the signing record
unnoticed. The step turns off the cosign 3 bundle format and writes the
`sha256-<digest>.sig` tag, because the container tools on installed machines
read only that tag (#741). The container policy requires a key signature for
`ghcr.io/tuna-os/tromso` and `ghcr.io/tuna-os/tromso-ogc`. Images built from
`main` after PR #731 carry the `tromso` rule (the `tromso-ogc` rule came later,
#550), and a machine gets a rule only when it updates to such an image. A
machine with this policy refuses a
registry update or rollback to an image published before key signing, including
a `:stable` rolled back to such a digest. `promote-stable.yml` and
`rollback-stable.yml` therefore do not move `:stable` to a digest without the
key signature. In the VM test of [run 51750901756](https://github.com/tuna-os/tromso/actions/runs/51750901756),
`bootc switch` refused a digest with no key signature and staged a key-signed
one, with the policy files of the checkout on an overlay of a published image.
The run did not test `bootc upgrade`, or an image built with the policy. See
[Update policy test](#update-policy-test-test-update-policyyml).

**On one AWS machine.** With the repository variable `BST_RUNNER=runs-on`, or
a dispatch with `runner=runs-on`, `build_final` builds the whole x86_64 image
on the 16-CPU pool `bst-amd64` of
[tuna-os/ci](https://github.com/tuna-os/ci/blob/main/docs/buildstream-cache-aws.md).
`scripts/one-machine-build.sh` pulls each element GHCR has, and pushes each new
one as soon as it is built. Steps 1-3 below do not run. Signing and publishing
stay on GitHub's runners. To go back, delete the variable or dispatch with
`runner=hosted`.

**On GitHub's runners.** They can't hold the whole KDE build, so it's split:

1. **plan** — The `scripts/ci-build-matrix.py` script from bst-ci runs
   `bst show`. It splits uncached elements into a core set (first `CORE_SPLIT`)
   and `NUM_CHUNKS` round-robin chunks. Each chunk has a composite cache key.
   The job checks out the script from bst-ci at run time. This repository no
   longer contains a copy.
2. **build_core** — builds the bootstrap set, pushes the CAS as
   `ghcr.io/…/cache-tromso-core:latest` (zstd tarball via oras). A branch
   other than `main` pushes its archives under a tag of its own.
3. **build_deps** (matrix) — each chunk restores core + its own previous CAS,
   builds, pushes `cache-tromso-<chunk>:{latest,<cache-key>}`. The job skips a
   chunk when GHCR already has its exact cache key.
4. **build_final** — merges all chunk CAS tarballs, builds the final target,
   `just export` (squash + OCI labels + chunkify), `just lint`
   (`bootc container lint`, then `scripts/check-empty-passwords.sh`,
   `scripts/check-sudo-rules.sh` and `scripts/check-autologin.sh`),
   pushes `latest` + date + sha tags (main only).
   `scripts/resolve-image-tags.sh` sets the tags. Only x86_64 gets the
   `latest`, `nightly` and `stable` tags without a suffix. Other
   architectures must use a suffix, for example `latest-aarch64`. The
   aarch64 path is manual only. It does not use remote execution. It does
   not run the x86_64 checks for kwin capabilities and overlay whiteouts.
   `just verify-image` runs the same image checks on a local build:
   `just lint`, `scripts/check-image-invariants.sh`,
   `scripts/check-image-qt-fonts.sh` and `scripts/check-layer-tar-eof.py`.

BuildStream settings CI uses live in the checked-in `buildstream-ci.conf`.

#### Local builds from the CI cache

The cache packages `cache-tromso-core` and `cache-tromso-<chunk>` are public.
`just/local-cache.just` uses them for local builds:

| Recipe | What it does |
|---|---|
| `just cache-list [stages]` | Shows the size, date and digest of the published archives |
| `just bootstrap-cache [stages]` | Downloads, verifies and extracts archives into the local cache |
| `just cache-status [target]` | Counts the cached elements of a target |
| `just build-local [target]` | Builds a target and prints the cached and built counts |

The recipes run the `cas_bootstrap.py` script of tuna-os/bst-ci. They get it at
the commit in `bst_ci_rev` and check its SHA-256 before they run it, as the
dashboard recipes do. This repository keeps no copy of the script.
`tests/pytest/test_local_cache_pinned.py` holds the pin and the read-only
rule.

- The default stage is `core`. It contains the shared spine: the bootstrap,
  LLVM, Rust, Qt, and the KDE Frameworks that `kio` needs.
- A chunk stage has a name from the planner, for example `chunk0-cmake`. The
  log of the `planning` job of a nightly run shows the names.
- Since [#596](https://github.com/tuna-os/tromso/pull/596), CI writes each chunk archive as a delta
  (`delta_chunk_archives` in `build-tromso-multirunner.yml`). A delta holds
  only the objects that the chunk built, not the objects of `core`. Thus,
  put `core` first when you add a chunk stage, for example
  `just bootstrap-cache core chunk0-cmake`. A chunk archive from before that
  change is a full snapshot, and it is much larger.
- The archives do not contain sources. BuildStream fetches the sources of the
  elements that it must build.
- The cache keys match only with the pinned `bst2` image and without a run of
  `just generate-image-version`.
- Set `BST_CACHE_DIR` to use a cache directory that is not
  `~/.cache/buildstream`. `just bst` and the recipes above obey it.
- The recipes cannot push. The script has no push command, and `project.conf`
  has no server with `push: true`.

Measured on 2026-11-25 on a machine with 12 cores:

| Step | Result |
|---|---|
| Core archive | 13.6 GiB to download, 40 GB on disk |
| Download without a login | 6 minutes 23 seconds at 36 MiB/s |
| `just cache-status`, empty cache | 0 of 1216 elements for `oci/tromso.bst` |
| `just cache-status`, after `just bootstrap-cache` | 541 of 1216 elements (44%) |
| `just build-local kde/frameworks/kio.bst` | 332 of 333 elements from the cache, 1 built, 177 seconds |
| Second `just bootstrap-cache` | skips the stage in 1 second |

The extraction writes many small files, so its time depends on
the disk. It took 41 minutes on that machine while other jobs used the disk.
Keep 60 GB free for the core stage. The other 675 elements are in the chunk
archives.

A stray file in a `local` source directory changes cache keys (#539).
`just cache-status` and `just build-local` stop when they find one, and the
test suite does not write bytecode.

#### Remote execution (tromso#311)

The whole plan, core, chunk and merge design exists because this repository
has no remote executor. Other repositories with one finish the same work in
18 to 22 minutes. `RazorfinOS-org/cosmic-build-meta` is the clearest proof,
because it is one repository before and after the change.

`build_final` now takes its config from
`.github/actions/generate-bst-ci-config`, a port of razorfin's action. The
action reads two credentials:

| name | kind | purpose |
| --- | --- | --- |
| `CASD_CLIENT_CERT` | repository variable | mTLS identity for `cache.projectbluefin.io:11002` |
| `CASD_CLIENT_KEY` | repository secret | the matching private key |

Neither exists yet, and nobody in this repository can create them. Someone
must ask the Bluefin maintainers for a client certificate. Until then the
action writes the committed `buildstream-ci.conf` byte for byte, so the build
behaves as it did before. `tests/pytest/test_bst_ci_config.py` asserts that
equality on every pull request.

Two rules protect the change:

- The action stops the job when a caller asks for remote execution and the
  credentials are absent.
- The build step greps the console for the `Remote Execution Configuration`
  banner. A green cache hit does not prove that BuildStream loaded the
  executor. A quiet fall back to local builds looks like a slow success.

Two steps remain. First, get the certificate. Second, keep the junction pins
near the pins of the other repositories. Cache keys are a function of the ref,
the patch queue, the options and the overrides.

This repository uses the freedesktop-sdk and gnome-build-meta junctions of
Dakota, with the same refs, patch queues and options (tuna-os/bst-ci#142).
Thus, the junction elements have the cache keys of Dakota, and the build
gets them from `cache.projectbluefin.io`. Do not move a pin ahead of Dakota.
The `follow-junctions.yml` workflow of `tuna-os/bst-ci` keeps the pins equal.

A local element never has the cache key of a Dakota element. BuildStream puts
the project name in the key. Thus, keep the overrides of junction elements
to a minimum. Tromsø's own freedesktop-sdk patches are in
`patches/freedesktop-sdk-tromso`, after the queues of Dakota.

Delete the chunk machinery from the caller only after a remote build passes.

**Cache-key invalidation warning:** a change to the cache key of every element
causes a full world rebuild. A change to `name:` in `project.conf` is one example.
Expect chunk jobs to run for hours or reach their six-hour limit once. They
recover after they refresh the GHCR caches.

### Live ISO (`iso.justfile` + `tromso/`)

`just iso-sd-boot tromso` (see `iso.justfile`, imported from `Justfile`):

1. `just container tromso` — 3-stage `tromso/Containerfile`:
   ghcr payload (kernel modules) → Debian stage builds a dmsquash-live
   initramfs (incl. the `95tromso-isofile` Ventoy dracut module) → final
   stage installs flatpaks (`src/install-flatpaks.sh`) and configures the
   live env (`src/configure-live.sh`). `iso-sd-boot` gives this recipe the
   `tromso/payload_ref` image. Thus the live kernel and the install payload
   come from one image.
2. The recipe squashes the payload image and puts it in the squashfs as an
   OCI layout. `/etc/bootc-installer/media-input.json` binds fisherman to
   this layout for the offline installation.
3. `tromso/src/build-iso.sh` assembles a systemd-boot UEFI ISO.

The live session automatically logs in to Plasma as `liveuser`. It starts
`org.tunaos.InstallerKde`.

The ISO build installs this installer from the Flatpak OCI
bundle `ghcr.io/tuna-os/bootc-installer:kde-x86_64`. The manifest digest
(`INSTALLER_OCI_DIGEST`) pins the bundle. The Containerfile stage
`installer-flatpak` gets the bundle with skopeo and imports it with
`flatpak build-import-bundle --oci`. Then `install-flatpaks.sh` installs
it from a temporary `file://` remote and deletes the remote. The build
uses no TunaOS Flatpak remote.

A symbolic
link at `/usr/local/bin/fisherman` points to fisherman. It uses the shared
`org.tunaos.Installer.install` polkit action. See INSTALLER-FRONTENDS.md in the
organization workspace.

The workflow uploads nothing to an object store. Do not add R2 or another
paid store. The ISO and its checksum stay in the run artifacts. User media is
the signed `ghcr.io/tuna-os/tromso-installer` image. The tunaOS
`image-installer.yml` workflow builds, tests and publishes it by digest
(tunaOS ADR 0018). The browser builder and Escape Hatch fetch that image.

The signature fails closed: the local candidate must pass the UEFI ready-token
assertion before the workflow signs. A separate `publish` job signs the ISO.
It starts only after the build job boots the ISO. It has no checkout, so it
runs no repository code. Only this job has OIDC.

Only a manual dispatch signs. The `publish` job and its sign step need
`github.event_name == 'workflow_dispatch'` on `main` with `skip_upload` off,
and `skip_upload` defaults to true. A push to `main` or the `workflow_run`
after a multi-runner build builds and boots the ISO, but does not sign it. A
reusable-workflow call keeps the event of its caller, so `promote-stable.yml`
signs only when someone dispatches it.

The job keeps the signature, certificate and checksum as a run artifact only
after a good boot and a good signature. Checkout uses an immutable action pin
and does not persist credentials. The signer identity remains unchanged.

### LUKS end-to-end test (`test-luks-install.yml`)

Local equivalent:

```bash
just debug=1 iso-sd-boot tromso     # debug=1 enables SSH (liveuser/live)
just luks-test-qemu tromso          # boot → fisherman LUKS install → reboot → unlock
```

`tromso/src/luks-unlock.py` drives the QEMU monitor. It checks screen dumps
until Plymouth appears, types the passphrase with `sendkey`, and verifies the
installed system boot. Screenshots and serial logs remain in Actions artifacts.
The install jobs use read-only tokens and do not write screenshot branches
or PR comments.

### Signed update end-to-end test (`test-signed-update.yml`)

This manual QEMU test (#737) checks the container policy on an installed
system: `bootc switch` must refuse an unsigned `ghcr.io/tuna-os/tromso` digest
from a local registry, then accept a key-signed one from GHCR. It publishes
nothing. The job summary shows both digests and results, and the artifact holds
the serial logs.

Run it before a policy change merges, with the policy branch in `ref`. Branch
builds are not published, so the job runs the commands of that branch's
`elements/tromso/containers-config.bst` on a published image and installs the
result. The branch does not need to contain this workflow. This does not test
how BuildStream packs the files. For that, run it again when an image with the
policy is published: turn off `policy_from_ref`, and set `image` and
`signed_image` to two different builds.

The accept step needs a signature that the installed skopeo can read: the tag
`sha256-<digest>.sig`. Skopeo 1.24 does not read the sigstore bundles that
cosign 3 writes by default. `signed_image` must therefore be a build
published after PR #742. If the `.sig` tag is missing, the job stops with a
clear error before it downloads an image or starts a VM.

### Update policy test (`test-update-policy.yml`)

The `Test` workflow runs this QEMU test on a pull request that changes the
container policy, the signing key element, `cosign.pub`, the test script, one of
the two scripts it calls (`stage-container-policy.py`,
`signed-update-ssh-credentials.sh`) or the test workflow (#659).
`scripts/update-policy-test.sh` installs the published
`ghcr.io/tuna-os/tromso:latest` image with `bootc install to-disk`. In the VM it
puts the policy files of the checkout on a transient `/usr` overlay. Then
`bootc switch` must refuse the digest of `nightly-20261202`, which has no key
signature, and stage the digest of `nightly-20261224`, which has one. It needs
no ISO build and no local registry, unlike the manual test above. The job log
shows the digests and the command output, and the artifact holds the serial log.

## Source updates

- **Renovate** (`renovate.json`) — GitHub Actions, container tags. Automerge
  on green CI, majors included.
- **`track-bst-sources.yml`** — Renovate can't parse `.bst`; this runs
  `bst source track` daily across the repo-local element groups (`elements/tromso`, and
  `elements/kde/frameworks` without automerge). The workflow
  uses its matrix to split updates into focused PRs. It excludes orphaned
  elements that cannot build in the offline sandbox of BuildStream. There is no
  `kde-build-meta.bst` junction or separate junction-update PR. PRs made with
  the default `GITHUB_TOKEN` don't trigger CI — set a `BOT_TOKEN` secret to
  fix that.

- **`track-junctions.yml`** — manual `bst source track` for the
  `kde-buildstream` junction. It does not track `freedesktop-sdk` and
  `gnome-build-meta`, because these pins follow Dakota. The PR is never
  automerged. PR checks do not build the image, so each new pin needs a
  `build-tromso-multirunner.yml` run on the PR branch with `push_image=false`
  and `boot_test=true` before it merges. That run replaces a `next` branch.
  Same `BOT_TOKEN` note as above.

## Troubleshooting log (symptom → root cause → fix)

| Date | Symptom | Root cause | Fix |
|---|---|---|---|
| 2027-01-02 | `Track BuildStream Sources` → `Track elements` → `Track sources` exits 255 at head 2f7a59f (#818); `Track kde-frameworks` had failed the same way on 2026-12-26 and 12-27 and recovered on its own | Not reproduced. The run log needs sign-in, and a local `bst source track` of every `elements/tromso` target (minus `TRACK_EXCLUDE`) and every `git_repo` ref lookup succeed. Each day's run tracks a whole group in one `bst` call, so one transient fetch error against GitHub or invent.kde.org fails the group with 255 | The step retries the call up to 3 times (30 s apart), prints a `::warning::` with the exit code per attempt, and exits with bst's code plus an `::error::` when all attempts fail. `test_track_sources_retries_and_still_fails`. If it stays red, the per-attempt bst log names the element |
| 2026-12-28 | `scripts/cas-pack-artifacts.py` treats a truncated fixed32/fixed64 field as valid, and a digest followed by a newline as a 64-character hash (#785) | `fields()` bounds-checked only length-delimited fields, and `HASH` ended in `$`, which matches before a trailing newline | Check `pos + 8` and `pos + 4`, use `fullmatch`; `test_cas_pack_fuzz.py` fuzzes `fields()` and `digests()` with Hypothesis; `test_python_ci_installs_hypothesis` keeps the install in the Python Tests job |
| 2026-12-31 | `Python Tests` fails on the grouped Renovate PR #771 (`test_every_cas_restore_has_oras_and_packages_read`) | The test named the setup-oras v2.0.4 commit, so the v2.0.5 bump failed it although the workflow and `actions.lock` moved together | The test requires a SHA pin that `actions.lock` records, not one release; `test_the_oras_pin_follows_the_lockfile_not_one_release` |
| 2026-12-24 | The OGC job `Compose, test and boot the full OGC image` stops with `ogc-image.log timed out after 240 minutes` and builds Qt and KDE from source (run 51481275313) | The WirePlumber patch in `patches/freedesktop-sdk-ogc` gave `wireplumber.bst` a new cache key. `qtbase` reaches it through `sdk.bst` and `xdg-desktop-portal`, so no element of the default build had the same key | The junction queue has no WirePlumber patch; `elements/ogc/wpctl.bst` installs the patched `wpctl`; `test_the_ogc_junction_patches_leave_the_keys_of_qt_alone` |
| 2026-12-22 | The `tromso:kde` image-installer wrapper runs an old tunaOS installer (#600) | `image-installer.yml` pins a fixed tunaOS commit, and the pin was not moved. The old pin lacks the fix for `bootc switch` on an encrypted composefs install (tuna-os/tunaOS#5780) | Move `uses:` and `tunaos_ref` together to a current tunaOS main commit; `test_image_installer_pins_one_tunaos_commit` |
| 2026-12-21 | With Secure Boot on, the default kernel can refuse its own modules (#552); not reproduced by a boot test before the fix | The kernel had `IMA_ARCH_POLICY=y` and `MODULE_SIG` off, so it asked for IMA signatures that no module has. With `MODULE_SIG=y` it enforces module signatures, and BuildStream's post-install strip removes an appended signature from every `*.ko` | `patches/freedesktop-sdk-tromso` signs the modules with a new key for each build and sets `strip-binaries: ''` in `linux.bst`; `test_default_kernel_signs_modules_for_ima_arch_policy` |
| 2026-12-13 | The live ISO boot gate fails `hostname` (`FAIL: [hostname] hostname 'localhost' is a default or an upstream name`, the only failing check in main run 48949507654, seen after #669 made the verifier lines visible; other checks `ok`; tracked in #667) | `configure-live.sh` wrote `/etc/hostname` with a tmpfiles `f` rule. systemd PID 1 reads the file before `systemd-tmpfiles-setup` runs, so the kernel hostname stays `localhost` | Stage `/etc/hostname` in `scripts/stage-iso-branding.sh` for `COPY` into the image and remove the tmpfiles rule; `test_live_hostname_written_at_build_time` |
| 2026-11-25 | A manual run on a branch named `stable` gets the Secure Boot key and pushes `:stable` | `build-final.yml` trusted `refs/heads/stable` like `main`. The branch does not exist, no ruleset covers the name, and the steps before the signing step run the code of that branch | The Secure Boot steps run only for `refs/heads/main`, and the channel owner pushes only from `main`; `test_a_branch_named_stable_gets_no_key_and_no_bare_channel_tag` |
| 2026-11-25 | A cache restore in `build_core` or a chunk job stops with `stream error: stream ID 1; PROTOCOL_ERROR` and `tar: Unexpected EOF in archive` (brussels nightly runs since 2026-11-02) | GHCR cuts the download of a large blob, and `oras blob fetch` cannot continue it | tuna-os/bst-ci#130: the restore continues with HTTP `Range` and checks the SHA-256 of the stream; the workflow pin moves to that commit |
| 2026-11-24 | The publishing job checked out `coreos/chunkah` at its moving default branch into the build context | The checkout was unused and `actions.lock` does not pin the `repository:` input | Removed the step; `test_no_checkout_of_an_outside_repository_at_a_moving_ref` rejects unpinned outside checkouts |
| 2026-11-24 | A manual run of `build-iso.yml` on a different branch signs the ISO and replaces `tromso-live-latest.iso` | The `publish` job had no condition on the ref, and `skip_upload` is `false` by default | The `publish` job runs only for `refs/heads/main`. Its self-check uses the README pattern; `test_iso_is_signed_and_published_only_from_main` |
| 2026-11-24 | Two pushes to main evicted each other's in-progress checks, which reported `cancelled` | The concurrency group collapsed main pushes to one key with `cancel-in-progress: true` | Cancellation now applies only to pull requests and manual ISO dispatch; `test_push_runs_keep_their_checks` |
| 2026-11-13 | `Sign ISO` stops with exit code 137 after `Using payload from` (run 43385946786) | cosign 3 reads the whole ISO into memory. The 9 GB Tromsø ISO peaks above the 16 GB of runner RAM, so the kernel stops the job | Add a 16 GB swap file before signing; `test_iso_signing_has_swap_for_whole_iso_reads` |
| 2026-11-13 | ISO signing fails on every run: `must specify --bundle with --new-bundle-format` (run 43353984640) | cosign-installer v4.1.3 installs cosign 3, which writes bundles by default and rejects the detached `--output-signature`/`--output-certificate` flags | Select cosign's legacy detached mode (`--use-signing-config=false --new-bundle-format=false`), require nonempty `.sig`/`.cert`, and run the README `cosign verify-blob` command before any upload; `test_iso_signing_preserves_detached_outputs_with_cosign3` |
| 2026-11-03 | Python Tests fails with `No module named 'yaml'` (#449) | The workflow guard test imports PyYAML, but CI installs only pytest | Install PyYAML in the Python Tests job; `test_python_ci_installs_workflow_parser` checks this dependency |
| 2026-11-03 | Public development signing keys could be selected for release inputs (#219) | Legacy key helper had no release policy or complete-import check | Reject public modes and snakeoil certificate identities before build/publish; workflow coverage in `test_release_workflows_enforce_guard` |
| 2026-11-02 | STE fails with 493 findings against a zero budget (#428) | Seven existing documents contain long sentences, passive voice, gerunds, and noun clusters | Rewrite the flagged prose; preserve code examples and the zero budget |
| 2026-10-24 | Unverified ISO could replace public latest (#334) | Upload preceded boot verification and ignored R2 failures | Boot gate precedes publication; immutable dated set completes before latest aliases; upload failures fail the job |
| 2026-10-25 | Stale publication alert could coexist with a green staleness workflow | Alert creation succeeded even without a fresh build | Fail the check after maintaining the alert; an open stale-build alert excludes Beta eligibility (#278) |
| 2026-10-24 | CI executes Actions and reusable workflows through mutable tags/branches (#375) | Moving references can change executable code without a repository review | Pin remote `uses:` to full commit SHAs and Docker Actions to SHA-256 digests; `test_github_actions_use_immutable_references` prevents regressions |
| 2026-10-24 | Build workflows store GITHUB_TOKEN in plaintext `.git/config` during build jobs (#382) | `actions/checkout` defaults to `persist-credentials: true`, writing tokens readable by subsequent steps and containers | Add `persist-credentials: false` to all `actions/checkout` steps in `build-iso.yml` and `build-tromso-multirunner.yml`; enforced by `test_iso_invariants.py` |
| 2026-10-24 | Four workflows inherited repository token defaults (#321) | Job-level permissions did not constrain other jobs | Add top-level `contents: read`; retain job overrides and require explicit workflow permissions in the invariant tests |
| 2026-10-24 | Main publish stops in WebKitGTK CMake configuration (run 40064106136, #392) | WebKit 2.53.1 expands unset `_linked_into` into missing `if()` arguments in `_WEBKIT_TARGET_LINK_FRAMEWORK` | Backport the exact condition from WebKitGTK 2.54.1 used by gnome-build-meta; keep variable names unexpanded so CMake handles the unset value |
| 2026-07-19 | Every `just` call in CI fails: "multiple candidate justfiles" | `justfile` + `Justfile` both at root; just ≥1.30 hard-errors | ISO recipes moved to `iso.justfile`, imported from `Justfile` |
| 2026-07-19 | `just iso-sd-boot tromso` in build-iso.yml never worked | recipe + `tromso/Containerfile` + dracut module never existed in this repo | ported from brussels/dakota-iso (PR #74) |
| 2026-07-19 | `tromso/Containerfile` missing from git after commit | `.gitignore` had unanchored `Containerfile` rule | anchored to `/Containerfile` |
| 2026-07-19 | All 10 chunk jobs building for 5+ h | `project.conf` `name:` aurora→tromso changed every cache key → world rebuild | expected one-time cost; caches repopulate |
| 2026-07-19 | Installer flatpak never launched in live session | ISO baked `org.bootcinstaller.Installer` but autostart/symlink pointed elsewhere | both sides now use `org.tunaos.InstallerKde` |

| 2026-07-19 | Multi-runner never went green since May; every run "cancelled" at ~6.5 h | chunk jobs killed by job-level `timeout-minutes` — a cancelled job never reaches the CAS-push step, so 6 h × 10 chunks of build work was discarded daily (≈720 runner-hours; zero chunk cache packages ever existed on GHCR) | build bounded *inside* the step (`timeout 270m`), push steps `if: always()` — partial CAS salvaged, builds converge across days |
| 2026-07-19 | Failed chunks could publish their exact-cache-key tag and be skipped forever | `for i in 1 2 3 … done` retry loop exits 0 on total failure (status of last `sleep`) | retry loop removed (bst retry-failed/network-retries already cover it); rc propagated |
| 2026-10-03 | `build_final` (run 37069338183) fails integrating `oci/kde-linux/filesystem.bst` and `oci/layers/tromso-runtime.bst`: `setcap cap_sys_nice+ep /usr/bin/kwin_wayland` exit 1 | `oci/kde-linux/stack.bst` ran `setcap` as a public integration command; BuildStream's sandbox cannot write `security.capability` xattrs, so every compose that stages the stack failed. Present since May, first hit once chunks stopped timing out | setcap moved to the fakecap-preloaded OCI assembly scripts (`oci/kde-linux/image.bst`, already in `oci/tromso.bst`), the freedesktop-sdk pattern (see its `components/shadow.bst`); build_final now `getcap`s kwin_wayland in the exported image |
| 2026-10-03 | `build_final` (run 37102603548) fails in `oci/kde-linux/image.bst`: `glib-compile-schemas` exit 127 | the element never declared `components/glib.bst`; first reached once the setcap fix let the compose elements integrate | `freedesktop-sdk.bst:components/glib.bst` added to its build-depends (as `oci/tromso.bst` already has) |
| 2026-10-04 | First published `tromso:latest` breaks the ISO/E2E `container` recipe: `buildah commit --squash` fails with `lstat /etc/alsa/conf.d/50-arcam-av-ctl.conf: no such file or directory`; 65 `c?????????` entries in the mounted image | freedesktop-sdk build-oci `analyze_lowers()` dropped only the directory entry on a `.wh.<dir>` whiteout, not its descendants. The kde-linux layer whites out `/etc/alsa` (and `/etc/fonts`, `/usr/share/licenses/freedesktop-sdk`); the tromso layer recreates them and build-oci then emitted whiteouts for files that no longer exist. Over a whiteout the recreated directory is not merged, so overlayfs lists those whiteouts as unstattable char devices | `patches/freedesktop-sdk/0012` fixes `analyze_lowers()`; build_final fails on any char device in the exported image; `.gitignore` no longer swallows new `patches/` files |

| 2026-07-20 | Multi-runner `build_deps` chunk jobs queued for 20+ min when `tromso` and `brussels` built simultaneously | Simultaneous schedule triggers and push builds across repos reached free-tier org concurrency cap (~20 jobs) | Removed push triggers; staggered daily crons (xfce-linux at 23:30 UTC, tromso at 00:30 UTC) and accepted residual manual-dispatch contention as free-runner trade-off (tromso#93) |
| 2026-08-12 | Daily `chore(deps): track element sources` PR red on `Build changed elements` (`tromso/glow.bst`: `go: download go1.26.5 … lookup proxy.golang.org … connection refused`) | `glow.bst`/`gum.bst` run `go mod download` in build-commands, but the BuildStream sandbox has no network; they are orphaned (absent from `tromso/deps.bst`), so the world build never built them and only a ref bump touching the file exposes it. glow v3.0.0 additionally wants a Go toolchain newer than freedesktop-sdk 25.08 ships | Both excluded from `track-bst-sources.yml` via `TRACK_EXCLUDE` so a broken element can't block buildable ref bumps. #180 merged red, so glow stays at v3.0.0 on main: reverting the ref would touch the file and trip the same gate. Re-include (and repair the ref) once they vendor modules (`-mod=vendor`, as `uupd.bst` and `kde-linux-deps/toolbox.bst` do) |
| 2026-07-20 | Runner agent process crashes mid-build (`System.IO.IOException: No space left on device`) on heavy chunks (`util-linux-full`, `cryptsetup`, `pwquality`), bypassing `if: always()` CAS salvage | `ublue-os/remove-unwanted-software@v9` freed insufficient disk space compared to `jlumbroso/free-disk-space` (which removes tool-cache), leaving ~25GB instead of ~45GB free | Upstreamed `jlumbroso/free-disk-space@v5` (`tool-cache: true`) to `build_core` in `tuna-os/bst-ci` (matching `build_deps` and `build_final`), increasing free disk space for heavy dependency closures (tromso#96) |
| 2026-12-23 | `boot_test` (run 51273140026) fails at the start of the LUKS test: `Could not set up host forwarding rule 'tcp::2222-:22'` | `plain-test-qemu` leaves its installed VM running, and that VM still held host port 2222 | `just plain-stop-qemu` stops the VM between the two tests; `test_boot_test.py` checks the order |

Add rows to this table as you change CI. See the organization `ci-fix-loop`
skill. The
[failure catalog](https://github.com/tuna-os/tunaos/blob/main/docs/ci-troubleshooting/failure-catalog.md)
in tuna-os/tunaos shows the format.

## Channels: nightly (main) and stable

- **main** is the nightly trunk: the daily scheduled multi-runner build
  publishes `:latest`, `:nightly`, `:nightly-YYYYMMDD`, `:<sha>`. It does not
  upload an ISO. A manual dispatch of `build-iso.yml` on `main` with
  `skip_upload` off signs the ISO and keeps it in the run artifacts.
- **stable** is a release bookmark branch. A weekly schedule or manual dispatch
  starts `promote-stable.yml`. It selects one candidate from main.
  The candidate has an immutable digest. See the next section. The `:stable`
  tag gets the digest of that candidate. Only a dispatched promotion also
  signs a stable ISO that embeds that digest. It keeps the ISO in the run
  artifacts.
- Update PRs from source trackers or Renovate target only main. Stable moves
  only through promotion.

## Candidate-bound promotion (tromso#309)

Each x86_64 build that pushes and signs an image also uploads a
`release-candidate` artifact. This artifact is `release-candidate.json` with
the commit SHA and the pushed digest. It stays for 30 days.

`promote-stable.yml` calls `qualify-candidate.yml`, then promotes. You can also
dispatch `qualify-candidate.yml` (`Qualify release candidate`) by itself. It
publishes nothing, so it tells you if the newest build is releasable.

1. `candidate` selects the newest successful main run of
   `build-tromso-multirunner.yml` and downloads its `release-candidate`
   artifact. The SHA must be the head SHA of the run. The digest must be
   `sha256:` with 64 hex characters. If the artifact is missing, expired, or
   not correct, the run stops. Start a new main build to get a new
   candidate.
2. `iso`, `plain`, and `luks` call `build-iso.yml`, `test-plain-install.yml`,
   and `test-luks-install.yml` with `candidate_sha` and `candidate_digest`.
   Each checks out the candidate SHA. `scripts/pin-candidate-payload.sh`
   writes `ghcr.io/tuna-os/tromso@sha256:...` to `tromso/payload_ref`. The
   script stops if the checkout is not the candidate or the digest is not
   correct. The `iso` call sets `skip_upload`, so it does not sign or publish.
3. `promote` runs only if `qualify` succeeds. It checks that the
   candidate is on main and that `stable` can fast-forward to it. Then it
   copies the digest to `:stable` with `skopeo copy --preserve-digests`. Then
   it moves `stable` through the GitHub API with `force=false`, or creates the
   branch if this is the first promotion. There is no force input.
4. `publish-stable-iso` calls `build-iso.yml` again with `release_channel:
   stable`. It builds and boots the ISO from the same candidate. Then the
   `publish` job of `build-iso.yml` signs it. When the weekly schedule starts
   the promotion, GitHub
   skips the `publish` job. That job runs only for `workflow_dispatch`.
5. `alert` runs only if a job fails or times out. It opens one tracking issue,
   or adds a comment to it if it is open. Close the issue after a promotion
   succeeds.

Only `promote` can write to the repository and the registry. `alert` can only
write issues. These two jobs have no checkout. The jobs that run
candidate code have read-only tokens and get no secrets. The `iso` caller
gives `id-token: write` only because GitHub needs it for the `publish` job of
`build-iso.yml`. The `qualify` call passes it on. That job does not run when `skip_upload` is true.

When the payload ref names a digest, `scripts/embed-oci-payload.sh` writes
that ref as `image` in `media-input.json`. It also writes it to both installer
catalogs and to `recipe.json`, because fisherman uses the media only when the
recipe asks for that image. The catalogs keep only the entry of that image
([OGC.md](OGC.md)). `targetImgref` keeps the ref from the shipped entry for
updates after installation.

The registry copy and the branch update are two steps. If the branch update
fails, `:stable` already has the new digest. Run the promotion again, or use
`rollback-stable.yml`. The aarch64 images are not part of this gate.

`tests/pytest/test_release_candidate.py` runs the selection and promotion
shell with fake `gh` and `skopeo` commands. `tests/pytest/test_media_input.py`
runs the embed script on a real OCI archive. It needs `skopeo` and `jq`.

## Release-linked sources

Local elements use upstream **release tags** (globs such as `v[0-9]*`) instead
of development branches. Thus, the daily `bst source track` selects releases.
Some content repositories use branches, such as aurora common, docs,
wallpapers, and the xfwl4 development repositories. Junctions also use a fixed
branch. Do not set `track:` to one exact tag, because the tracker cannot move it.

## Guard rails (what stops a bad commit)

Branch protection on main needs pre-merge checks. These checks include
shellcheck, yamllint, actionlint, BATS, pytest, the 52-test luks-unlock suite,
and `test_iso_invariants.py`. Each invariant represents a class of defect that
reached a release. The BuildStream graph gate runs `bst show --deps all` on the
release target with resolved junctions.

`Just Parse` is also a gate. Add the multi-runner result to branch protection
after the world rebuild converges (tromso#80). The scheduled or manual
multi-runner workflow is the only path to build and publish an image. This
design gives one shared CAS and one final signer.

Post-merge: salvage-enabled nightly world build → ISO boot gate
(ready-marker + screenshot artifact) → weekly LUKS install e2e
(screenshots and serial logs in Actions artifacts). A cloud
routine ("tromso + brussels CI babysitter", every 3 h) diagnoses
completed failures from logs and pushes fixes.

**Rules that keep this healthy:** do not add `paths:` filters to workflows
with required checks. If a required check does not report, automerge cannot
continue. If you rename a required job, update the branch-protection contexts
in the same PR. Do not wrap a gate in `|| echo`; this error hid failures in
bst-validate and pytest for months.

### Pull request CI (`test.yml`)

All pre-merge checks are in one workflow, `test.yml`. Its `changes` job lists
the changed files and starts only the jobs that those files can affect. A
skipped job reports success, so each required check always reports. If the
`changes` job fails, all checks run. A change to `test.yml` runs all checks.

| Job | Runs when the change touches |
|-----|------------------------------|
| shellcheck | `*.sh`, `*.bash` |
| yamllint | `*.yml`, `*.yaml` |
| actionlint | `.github/workflows/`, `.github/actions/` |
| Renovate Config Validate | `renovate.json` |
| lint .bst files | `*.bst` |
| BuildStream Validate | a file outside docs, tests, scripts, `tromso/`, `.github/` and the justfiles |
| BATS Unit Tests | `tests/bats/`, `tromso/src/` |
| Python Tests | a file that is not `*.md` or `LICENSE*` |
| Just Parse | `Justfile`, `iso.justfile`, `just/` |
| ruff | `*.py`, `ruff.toml` |

The plain and LUKS install tests build the same ISO and use different install
paths. A change to their shared inputs (`tromso/`, the justfiles,
`scripts/lib-install-qemu.sh`, `scripts/fisherman-install.sh`) runs one of
the two tests. The run number selects the test. Set the repository variable
`E2E_ROUND_ROBIN_SIZE` to 2 to run both. A change to the install script or
workflow of one test always runs that test. The two tests run fully on their
weekly schedules and on manual dispatch.

Both install tests run PR-supplied recipes with read-only repository tokens
(tromso#270). Checkout does not persist credentials. They do not log
in to GHCR: the payload image is public. Screenshots, serial logs, and job
summaries remain available in Actions. No privileged job reports results,
and no write boundary connects the untrusted artifacts to the repository.
Any future change to reports needs its own review and behavioral security tests.

## Rollback

`rollback-stable.yml` runs only after a manual dispatch, and `dry_run` defaults
to true. It reverses a promotion. The workflow verifies that the target
`:<sha>` image exists and uses `cosign verify` on its digest. Only an image that
the main build signed, and that has the `cosign.pub` key signature, can pass,
also in a dry run. Then,
`skopeo copy --preserve-digests` puts that digest on `:stable` and a dated
`stable-rollback-*` tag. It force-pushes the stable branch to the same commit, so the branch and tag cannot diverge. It shares the
concurrency group for promotion and cannot run at the same time.

If `:stable-aarch64` exists, the workflow also moves it to the
`:<sha>-aarch64` image. If the target has no aarch64 image, the workflow shows a
warning and does not move that tag. If the workflow cannot read or verify the
aarch64 image, it still moves the x86_64 image and the branch, but the run fails
at the end. The
[rollback runbook](../runbooks/rollback-a-bad-stable-release.md) gives the
manual steps for other artifacts and the final verification.
