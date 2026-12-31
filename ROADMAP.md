# Tromsø Roadmap

**Last updated**: 2026-12-31 | **Status**: Alpha

Part of the [TunaOS](https://tunaos.org) ecosystem. BuildStream-based KDE Linux distribution.

## Current foundation

- KDE Plasma desktop images built from source with BuildStream
- OCI/bootc images published through the multi-runner pipeline
- Live ISO assembly and boot tests in CI, maintained directly in this repository
- Nightly and stable channels, including promotion and rollback workflows

The scheduled multi-runner pipeline publishes an image on `main` each day.
No stable release exists yet.

## First stable release

The first stable release is the first successful run of
`promote-stable.yml`. [#801](https://github.com/tuna-os/tromso/issues/801)
tracks it. It needs all of these for one candidate, which is one commit and the
image digest that its build pushed:

1. The scheduled build of the commit passed.
2. `Qualify release candidate` passed: ISO boot, plain install and encrypted
   install.
3. `Image installer (tromso:kde)` passed all seven stages while `:latest` had
   the candidate digest, and the maintainer looked at its desktop screenshots.
4. A `Rollback :stable` dry run on the commit passed.
5. The release notes link install, update and recovery steps, support status
   and known limitations.
6. The maintainer approves. Then the maintainer enables `Promote main to
   stable` and dispatches it. It was disabled by hand on 2026-10-15. When it
   is enabled, its weekly schedule also promotes each candidate that passes.

The promotion runs the gates of item 2 again and copies the digest only if they
pass.

## Alpha → Beta

Beta is an evidence-based release decision, not a date. The maintainer records
the decision after every required gate below is demonstrated on one promotion
candidate. Until then, Tromsø remains Alpha even when individual workflows or
nightly images are available.

**Gates currently satisfied for a single promotion candidate: 2 of 5.**
That candidate, `ef5be47`, is superseded: see
[Release readiness](#release-readiness).

Component runs on different commits are progress, but do not establish a common
candidate commit and immutable digest.

Each gate records whether its evidence has been produced, not whether the
machinery that would produce it exists. A row is only green when a run,
identified by URL, has passed.

| Gate | Required evidence | Current evidence (2026-12-31) |
|---|---|---|
| Build reliability | A successful scheduled multi-runner build whose commit is used by the candidate ISO | Passing: [scheduled run 52699100294](https://github.com/tuna-os/tromso/actions/runs/52699100294) built `ef5be47` as `sha256:a0fae113ba086ee09dbacfba0942e12e1d22f02178908d83dfe30edaef221123`. The daily builds from 12-26 to 12-30 passed |
| Install validation | Successful ISO boot, plain-install, and encrypted-install runs for the same candidate | Passing: [qualification run 52908469972](https://github.com/tuna-os/tromso/actions/runs/52908469972) passed ISO boot, plain install and encrypted install on `ef5be47`, the commit of the build above, at `sha256:a0fae113ba086ee09dbacfba0942e12e1d22f02178908d83dfe30edaef221123` |
| Release operations | One non-forced promotion to `stable`, followed by a successful rollback dry run against a known-good digest | Partial: rollback dry [run 52906458025](https://github.com/tuna-os/tromso/actions/runs/52906458025) on `ef5be47` passed. No promotion has succeeded; the last attempt, [promotion run 38431625178](https://github.com/tuna-os/tromso/actions/runs/38431625178), failed |
| User readiness | Installation, update, recovery, support status, and known-limitations guidance linked from the release | Partial: the [user guide](docs/user-guide.md), [install guide](docs/INSTALL.md) and [draft release notes](docs/releases/first-stable.md) exist. No release links them yet, and no public builder installs Tromsø |
| Desktop experience | The installed system reaches a Plasma session with no untracked failed unit, the release notes name the Plasma version, and the preconfigured Flatpaks are present | Partial: [installer run 52908521932](https://github.com/tuna-os/tromso/actions/runs/52908521932) passed all seven stages as CD and as USB disk at `sha256:a0fae113…`, with no failed system unit shortly after boot, and the [draft release notes](docs/releases/first-stable.md) name the version (Plasma 6.7 Dev). The maintainer has not reviewed the screenshots. That image has no `uupd`, so it has no working automatic updater. Later builds include `uupd`; it is not tested on a running system. The switch stage changed from the medium's build to the candidate, not from an older release. No check for the Flatpaks exists |

### Release readiness

The `ef5be47` candidate is superseded, because it lacks a working automatic
updater. Its runs above stay as evidence for that commit only. The remaining
sequence has evidence-based exit conditions:

1. The next candidate is the first scheduled build that contains `uupd` and the
   `ujust update` fix ([#808](https://github.com/tuna-os/tromso/issues/808)).
2. `Qualify release candidate`, `Image installer (tromso:kde)` and a
   `Rollback :stable` dry run pass on it, and the maintainer reviews its
   screenshots.
3. The maintainer approves and dispatches the promotion, and the release notes
   link the install guide. The promotion takes the newest successful build. If
   that is newer than the tested candidate, run the installer test and the
   rollback dry run on it first.

No calendar date is committed for these gates: each depends on the preceding
candidate evidence. Tromsø remains Alpha until the complete record exists.

The daily `Build Staleness Check` fails when no successful `main` build is
available within 48 hours and maintains an alert issue. While that alert stays
open, Tromsø is **not Beta-eligible**. Freshness is a prerequisite, not a
substitute for the five gates or approval to promote.

### First Beta decision record

The first Beta promotion should publish a short decision record in the GitHub
Release notes with:

- the candidate commit and immutable OCI digest;
- links to the build, ISO boot, plain-install, and encrypted-install evidence;
- the architectures and hardware/VM configurations actually tested;
- known limitations, support expectations, and rollback instructions; and
- the maintainer approving the promotion.

[#801](https://github.com/tuna-os/tromso/issues/801) tracks the first stable
candidate. The release decision must not be inferred from nightly freshness,
from a moving `latest` tag, or from the closure of a tracker.

### Keeping this file honest

Two rules apply to every change here:

1. A gate row cites run evidence — a passing run, or an explicit "never green"
   with the counts behind it. The existence of a workflow is not evidence that
   the gate is satisfied.
2. When an issue cited by a gate row is closed, that row is revisited in the
   same change that closes it. This file must never name a closed issue as a
   canonical tracker.

See [CI & ISO pipeline](docs/ci-and-iso-pipeline.md) for the implemented build,
publishing, promotion, and rollback architecture.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).
