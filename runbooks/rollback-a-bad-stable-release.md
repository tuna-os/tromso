# Runbook: roll back a bad `stable` release

**Applies to:** `ghcr.io/tuna-os/tromso` stable tags and the `stable` git
branch. This repository publishes no ISO: `build-iso.yml` keeps it only as a
run artifact. User media is the signed `ghcr.io/tuna-os/tromso-installer`
image, which the tunaOS `image-installer.yml` workflow publishes by digest
(tunaOS ADR 0018).

**Scope note:** as of this writing the stable channel has never been cut —
there is no `stable` branch, `Build and Publish Tromsø Live ISO` has no
successful run, and `Promote main to stable` has failed on every weekly cron
since 2026-08-04. This runbook is written for the first release and after,
and it documents the surfaces automation does *not* currently restore.

## 1. What a stable release publishes

One promotion (`promote-stable.yml`) moves these surfaces. It does not
rebuild the image. It copies the digest of one tested main build to `:stable`.

| Surface | Ref | Moved by |
| --- | --- | --- |
| x86_64 image | `ghcr.io/tuna-os/tromso:stable` (same digest as the main build's `:<sha>`) | `promote-stable.yml` `promote` job |
| aarch64 image | `:stable-aarch64`, `:stable-YYYYMMDD-aarch64`, `:<sha>-aarch64` | multirunner aarch64 job (manual dispatch only) |
| Live ISO | Run artifact only (ISO, `-CHECKSUM`, `.sig`, `.cert`); nothing is uploaded | `build-iso.yml`, called by a manually dispatched `promote-stable.yml` |
| Git bookmark | branch `stable` | `promote-stable.yml` `promote` job |

`rollback-stable.yml` restores the `:stable` tag and the git branch. It also
restores `:stable-aarch64`, but only if the target commit has a signed aarch64
image — section 4.

## 2. Decide what is actually broken

The stable ISO embeds the promoted digest, `ghcr.io/tuna-os/tromso@sha256:...`,
as its payload (`scripts/pin-candidate-payload.sh` writes `tromso/payload_ref`), so the two
failure modes need different responses:

- **Installed system is bad** (bad package, broken boot after install):
  the image rollback in section 3 is sufficient. The published ISO keeps
  working because it resolves `:stable` at install time.
- **Live environment is bad** (ISO does not boot, installer does not launch,
  no `TROMSO_LIVE_READY` marker): the image rollback fixes nothing for
  installer media. See section 5.

## 3. Contain first

Pause the promotion cron before anything else, or the next Tuesday 09:00 UTC
run can promote straight back over your rollback:

```
gh workflow disable "Promote main to stable" --repo tuna-os/tromso
```

Re-enable it only after the cause is fixed on `main`.

## 4. Roll back the image and the branch

Find a candidate commit that has a published image:

```
gh run list --repo tuna-os/tromso \
  --workflow "Build Tromso (Multi-Runner)" --branch main --status success
gh api "orgs/tuna-os/packages/container/tromso/versions" \
  --jq '.[] | {updated_at, tags: .metadata.container.tags}'
```

Dry-run first (the workflow defaults to `dry_run: true` — leave it true on
the first pass and read the digests it prints):

```
gh workflow run "Rollback :stable" --repo tuna-os/tromso \
  -f target_sha=<full-sha> -f reason="<incident link>" -f dry_run=true
```

Then re-run with `dry_run=false`. It `skopeo copy --preserve-digests` the
target onto `:stable` plus a dated `stable-rollback-*` tag, and force-pushes
`stable` to the same commit.

The workflow runs `cosign verify` on the target digest before it moves
anything, also in a dry run. It stops if the main build did not sign that
digest. To check the result yourself:

```
cosign verify ghcr.io/tuna-os/tromso:stable \
  --certificate-identity-regexp '^https://github\.com/tuna-os/tromso/\.github/workflows/build-tromso-multirunner\.yml@refs/heads/main$' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

### aarch64 can stay behind

aarch64 images are built only on request, so the target commit can have none.
Then the workflow shows a warning, and `:stable-aarch64` still points at the
bad build. Choose a different commit that has an aarch64 image, verify its
signature with the command above, and restore the tag manually:

```
skopeo copy --preserve-digests \
  docker://ghcr.io/tuna-os/tromso:<other-sha>-aarch64 \
  docker://ghcr.io/tuna-os/tromso:stable-aarch64
```

## 5. Installer media

This repository does not publish an ISO, so it has no ISO to restore. User
media is the `ghcr.io/tuna-os/tromso-installer` image. The tunaOS
`image-installer.yml` workflow builds it, tests it and publishes it by digest.
The browser builder and Escape Hatch fetch it by digest. To withdraw a bad
installer image, open an issue in tuna-os/tunaOS.

## 6. Verify the rollback

```
skopeo inspect docker://ghcr.io/tuna-os/tromso:stable --format '{{.Digest}}'
skopeo inspect docker://ghcr.io/tuna-os/tromso:stable-aarch64 --format '{{.Digest}}'
git ls-remote --heads https://github.com/tuna-os/tromso stable
```

All three digests/refs must name the target commit. `:stable-aarch64` names a
different commit if you restored it manually.

An existing user's machine only picks up the rolled-back image on its next
`bootc upgrade`; `bootc rollback` on the host is the per-machine lever and is
independent of this procedure.

## 7. Close out

- Record the incident and the restored refs in
  `docs/ci-and-iso-pipeline.md`'s troubleshooting table.
- Re-enable the promotion cron:
  `gh workflow enable "Promote main to stable" --repo tuna-os/tromso`.
- Land the fix on `main` and let a normal promotion move `stable` forward;
  do not hand-edit the `stable` branch.
