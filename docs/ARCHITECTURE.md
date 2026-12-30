# Tromso Architecture: Reproducible Desktop Images with BuildStream

This document describes **Tromso**, a KDE Plasma 6 operating system that uses BuildStream and freedesktop-sdk. It covers the build graph, sandbox rules, OCI composition, and CI pipeline. The output is a bootable OCI image that uses `bootc`.

Tromso applies **BuildStream 2** and **freedesktop-sdk** to desktop delivery from source.

---

## 1. Context & Motivation

Desktop operating systems must balance development speed, reproducibility, and immutable deployments:

1. **RPM/DEB distributions**: Package updates can cause installations to diverge. Dependencies can conflict, and rollback can be difficult.
2. **Containerfiles**: These builds depend on pre-built packages, package-manager resolution, and network state. These inputs can prevent reproducible output.
3. **Systems composed from source**: These systems build verified sources into content-addressed artifacts. They package the result as immutable OCI/bootc images.

Tromso adopts the third approach:
- **BuildStream 2.5+**: Manages the dependency graph (DAG), isolated sandboxes, content-addressable storage (CAS), and artifact caches.
- **freedesktop-sdk**: Serves as the upstream base runtime, toolchain, and base libraries.
- **bootc**: Provides OS distribution through images and atomic upgrades on target hardware.

---

## 2. High-Level Architecture

BuildStream uses verified tarballs and Git sources to create a bootable desktop image:

```
Upstream Sources (KDE, freedesktop-sdk, system utilities)
               │
               ▼
┌────────────────────────────────────────────────────────┐
│               BuildStream Dependency DAG               │
│                                                        │
│   freedesktop-sdk.bst (Base SDK & Toolchain Junction)  │
│                           │                            │
│   kde-linux-deps/ & core-deps/ (Mesa, Audio, Plumbing) │
│                           │                            │
│   kde-buildstream.bst:qt/ (Qt 6 Junction)              │
│                           │                            │
│   kde/ (Frameworks, Libs, Plasma 6, Apps)              │
│                           │                            │
│   kde-linux-system/ (Initramfs, Kernel modules, Repart)│
│                           │                            │
│   tromso/ (Configuration, Branding, Desktop Overlays)  │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│                  OCI Layer Assembly                    │
│                                                        │
│               elements/oci/tromso.bst                  │
│   (fakecap, ldconfig overlay, sysusers, build-oci)     │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│             Published OCI Container Image              │
│               ghcr.io/tuna-os/tromso:latest            │
│               (Signed keyless via Cosign OIDC)         │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│                Deployment & Live Media                 │
│                                                        │
│   Live UEFI ISO (systemd-boot + dmsquash + fisherman)  │
│   Bare-metal / VM target via `bootc install to-disk`   │
└────────────────────────────────────────────────────────┘
```

---

## 3. The Single-Repository Model

Earlier versions of Tromso kept definitions of elements in a separate `kde-build-meta` repository. A junction connected it to the image repository.

Nested junctions made desktop updates more complex:
- **Cache invalidation**: A change to a junction reference or tarball invalidated subtrees of the downstream cache.
- **Separate repositories**: Updates to packages needed commits and reviews across repositories.
- **Nested junctions**: Multiple levels made path resolution and source updates more complex in BuildStream.

### Current Design: Unified `elements/` Hierarchy
Tromso consolidated all KDE, Plasma, and desktop elements directly into this repository (`elements/`). Two external junctions give the base. Their refs, patch queues and options are the same as in `projectbluefin/dakota`, so their elements come from the Dakota cache:
- **`elements/freedesktop-sdk.bst`**: Points to upstream `freedesktop-sdk` (`gitlab.com/freedesktop-sdk/freedesktop-sdk.git`).
- **`elements/gnome-build-meta.bst`**: Points to upstream `gnome-build-meta` (`gitlab.gnome.org/GNOME/gnome-build-meta.git`). It supplies the GNOME SDK libraries, systemd and other shared dependencies, and its nested `freedesktop-sdk-extra` junction.

---

## 4. Element Hierarchy & Package Layout

The repository has definitions of elements for these functional domains:

```
elements/
├── freedesktop-sdk.bst      # External upstream junction to freedesktop-sdk
├── gnome-build-meta.bst     # External upstream junction to gnome-build-meta
├── kde-buildstream.bst      # External upstream junction to the KDE recipes (Qt 6, some components)
├── core/ & core-deps/       # The few local overrides that the junctions do not supply
├── kde/                     # KDE software stack (Frameworks 6, Plasma 6, Apps)
│   ├── qt6/                 # QtSpeech only; the other Qt modules come from kde-buildstream.bst
│   ├── frameworks/          # KDE Frameworks 6 (~70 elements)
│   ├── libs/                # Shared KDE libraries (~17 elements)
│   ├── plasma/              # KDE Plasma desktop shell and services (~41 elements)
│   └── apps/                # Essential KDE desktop applications (~9 elements)
├── kde-linux-deps/          # Graphics (Mesa, DRM), audio (PipeWire, WirePlumber), Wayland
├── kde-linux-system/        # Boot assets, dracut modules, systemd repart configuration
├── tromso/                  # Tromso desktop customization, session configuration, flatpaks
└── oci/tromso.bst           # Final composition element generating the bootc OCI image
```

For the elements that make up a working Plasma session and greeter, and the ISO pieces worth reusing in other images, see [KDE desktop: what Tromso assembles](kde-desktop-for-templates.md).

### Key Build Patterns
1. **CMake Frameworks**: KDE Frameworks need CMake detection at build time. Dependencies that provide CMake find modules must appear in `build-depends:`, even if they also appear in `depends:`. This makes them available inside the sandbox during configuration.
2. **Options & Flags**: KDE CMake elements use `cmake-local` for architecture-specific flags. Do not use `cmake-options`. This preserves upstream defaults.
3. **Base Modules**: Use SDK components such as `linux-pam-base`, `polkit`, and `networkmanager` directly through the junction. Do not redefine them.

---

## 5. Sandboxing Policies & Upstream Standards

Tromso follows the upstream sandbox rules from freedesktop-sdk (see [ADR 0004](adr/0004-freedesktop-sdk-upstream-practices.md)):

### Fatal Warnings
`project.conf` sets:
```yaml
fatal-warnings:
  - unaliased-url
  - unstaged-files
```
- **`unaliased-url`**: Hardcoded URLs prevent mirror redirection and can corrupt cache keys. Every source must use an alias from `include/aliases.yml`.
- **`unstaged-files`**: Stops a build if an element leaves files outside its target installation tree.

### Source Mirroring & Offline Verification
`include/mirrors.yml` lists fallback mirrors for many aliases, but `project.conf` does not include that file. Two mirrors are active in `project.conf`, and both point at `https://github.com/KDE/`: a prefix mirror for `kde_packaging`, and the local plugin `plugins/kde_github_mirror.py` for `kde`. The plugin removes the group (`plasma/`, `frameworks/`) from the path, because GitHub has no groups. BuildStream tries GitHub first, and `invent.kde.org` stays the fallback. Catch-all aliases such as `tar_https` have no mirror by design. The offline tests in `tests/pytest/test_source_aliases.py` check that every source URL uses an alias defined in `include/aliases.yml`, and that no new GitHub tarball uses `tar_https`. They do not check that a source has an active mirror.

### Controlled System Root Assembly (`elements/oci/tromso.bst`)
During final image composition:
- **`fakecap`**: Sets POSIX capabilities (e.g. `cap_sys_nice` on `kwin_wayland`, `cap_setuid` on `newuidmap`) inside unprivileged user namespaces.
- **Linker cache (`ldconfig`)**: An overlay combines `/parent` and `/layer`. The element runs `ldconfig` against the full library tree. This lets SDDM resolve Qt 6 libraries on first boot.
- **`systemd-sysusers`**: Populates system users and groups deterministically in `/layer/etc` and `/usr/share/factory/etc`.

---

## 6. Container & Bootable Image Delivery (bootc)

Tromso builds bootable OCI images. It does not assemble disk partitions with tools such as `genimage` inside the sandbox.

1. **`build-oci`**: The final element produces an OCI layout with gzip-compressed layers (`gzip: gzip`).
2. **Bootc Annotations**: The OCI image manifest includes `containers.bootc: '1'` and standard OCI annotations.
3. **Composefs Backend**: The installer runs `bootc` with `--composefs-backend`. This enables dm-verity and composefs deduplication without local `bootupd` binaries in the image.
4. **Live Media**: `iso.justfile` builds a UEFI live ISO. Its squashfs contains the OCI image as an OCI layout, and `/etc/bootc-installer/media-input.json` binds the installer to it. The `tuna-installer` tool uses this payload for offline installation.

---

## 7. Distributed Multi-Runner CI Orchestration

A full KDE Plasma build has over 200 elements, plus SDK dependencies. This exceeds the compute and time limits of free CI runners. Tromso uses a multi-runner pipeline (`.github/workflows/build-tromso-multirunner.yml`):

1. **Plan**: The job runs `bst artifact show --deps all` with `buildstream-ci.conf`. It plans only the elements that no remote cache has (`plan_from_remotes`). With `plan_strategy: single_owner`, core gets the elements that two or more chunks need. Each other element goes to the one chunk that needs it.
2. **Core**: The job builds the bootstrap SDK and core dependencies. It pushes the CAS archive to GHCR as an ORAS artifact.
3. **Chunks**: Matrix jobs fetch the core CAS and build their assigned elements in parallel. Each job publishes a CAS tarball with a composite cache key. The tarball does not contain the objects that the job restored from core (`delta_chunk_archives`), so restore core before a chunk.
4. **Final Assembly**: The final runner downloads and merges the CAS archives. It builds `oci/tromso.bst`, exports the OCI container, and signs the image with Cosign.

---

## 8. Cryptographic Supply Chain Integrity

Tromso checks integrity from source to distribution:
- **Reproducible Elements**: All elements use pinned Git revisions or SHA256 checksums for tarballs.
- **Image Signatures**: Cosign signs each published OCI image without a key through GitHub Actions OIDC (`https://token.actions.githubusercontent.com`). It records provenance in the Rekor transparency log. `sign_final` also signs the image with the key that matches `cosign.pub`; the job fails if the `release` environment has no `COSIGN_PRIVATE_KEY` secret. Images built from `main` after PR #731 carry a policy that requires that key signature for `ghcr.io/tuna-os/tromso`, and the rule for `tromso-ogc` came later (#550); a machine gets a rule only when it updates to such an image. In a VM test ([run 51750901756](https://github.com/tuna-os/tromso/actions/runs/51750901756)), `bootc switch` refused a digest with no key signature and staged a key-signed one, with the policy files of the checkout on an overlay of a published image. The run did not test `bootc upgrade`, or an image built with the policy.
- **Live ISO Signatures**: A manual run of `build-iso.yml` on `main` signs the ISO without a key. The ISO and its signature stay in the run artifacts for tests. No workflow uploads the ISO to R2.

The [README](../README.md#verifying-signatures) contains verification instructions.

## 9. Mandatory Access Control

The image ships no SELinux policy and no enforcing MAC. This is the documented state (issue [#790](https://github.com/tuna-os/tromso/issues/790)). Do not count on SELinux or AppArmor to confine a process on an installed system.

### What was measured
image-installer run 52193493155 in `tuna-os/tunaos` measured an installed `tromso:kde` system on USB and CD: SELinux mode `Disabled`, LSM list `capability,landlock,selinux,bpf,ima`.

### Why SELinux is `Disabled`
The kernel has SELinux, but nothing loads a policy:

- **No policy**: no element here adds an SELinux policy or an SELinux configuration file, and the pinned freedesktop-sdk (26.08.4) has no policy element. `elements/oci/kde-linux/stack.bst` names the `libselinux` library, not a policy.
- **No loader**: systemd comes from `gnome-build-meta` (`core-deps/systemd-base.bst`), which builds it with `-Dselinux=disabled`. It does not load a policy at boot.
- **No SELinux support around it**: freedesktop-sdk also builds PAM (`components/linux-pam-base.bst`) and D-Bus (`components/_private/dbus-base.bst`) with `-Dselinux=disabled`, and shadow (`components/shadow.bst`) with `--without-selinux`.

### Why AppArmor does not take its place
freedesktop-sdk enables both SELinux and AppArmor in the kernel configuration (its `fdsdk-config.sh`), and systemd is built with AppArmor support. But the measured LSM list has no `apparmor`: the kernel did not start it. SELinux and AppArmor are not active together, and the installed system gets no `security=` or `lsm=` kernel argument that selects AppArmor. `elements/kde-linux-system/signed-boot.bst` puts `security=apparmor` in a UKI add-on for the GNOME OS style disk images. `elements/oci/kde-linux/stack.bst` does not include that element, so the bootc image does not get the argument.

### Why it stays this way for now
The base is shared with `projectbluefin/dakota` so that junction elements come from its cache (section 3). An SELinux system needs changed base elements, and AppArmor needs profiles that are tested against the Plasma session. Neither is done.

### What an enforcing MAC would need
- **AppArmor** (the smaller step): a `security=apparmor` argument in `/usr/lib/bootc/kargs.d`, the parser, profiles and `apparmor.service` in the image and enabled, and a boot test that reads the profiles in enforce mode. Only processes that have a profile are confined.
- **SELinux**: a policy and its configuration file; systemd, PAM, shadow and D-Bus built with SELinux; file labels that survive the OCI image and composefs; and a boot test that reads `Enforcing`.

---

## References

- [BuildStream Documentation](https://docs.buildstream.build/)
- [freedesktop-sdk](https://freedesktop-sdk.io/)
- [Project Bluefin Dakota](https://github.com/projectbluefin/dakota)
- [gnome-build-meta](https://gitlab.gnome.org/GNOME/gnome-build-meta)
- [CI & ISO Pipeline](ci-and-iso-pipeline.md)
- [ADR 0004: freedesktop-sdk practices adopted](adr/0004-freedesktop-sdk-upstream-practices.md)
