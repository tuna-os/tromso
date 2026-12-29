kind: manual
description: Bluefin common shared payload imported for upstream layering parity

sources:
- kind: git_repo
  url: github:projectbluefin/common.git
  track: main
  ref: v2026.11-178-gc887a76b0c3eff6540d264305eb3083615b9f2e1
- kind: local
  path: files/tromso/aurora-common.paths
  directory: reviewed
- kind: local
  path: files/tromso/upstream-payload.allowed
  directory: reviewed

# The payload guards below use `grep`, which the minimal sandbox lacks: every
# reviewed path was reported as unreviewed, and the passwordless-sudo check
# found nothing (tuna-os/tromso#735).
build-depends:
- freedesktop-sdk.bst:public-stacks/runtime-gnu.bst
- freedesktop-sdk.bst:components/grep.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    if [ -d system_files/shared/usr ]; then
      cp -r system_files/shared/usr/./ "%{install-root}%{prefix}/"
    fi
    if [ -d system_files/shared/etc ]; then
      mkdir -p "%{install-root}%{sysconfdir}"
      cp -r system_files/shared/etc/./ "%{install-root}%{sysconfdir}/"
      rm -f "%{install-root}%{sysconfdir}/containers/policy.json"
      # Upstream zsh (kde-linux-deps/zsh.bst) owns /etc/zsh. This payload
      # follows an upstream main branch with automerged bumps, and overlaps are
      # not fatal, so a file here could silently replace zsh's own.
      rm -rf "%{install-root}%{sysconfdir}/zsh"
      # Upstream's 001-bootc grants %wheel passwordless `bootc upgrade`, which
      # tuna-os/tromso#475 forbids; the guard below would fail the build on it.
      rm -f "%{install-root}%{sysconfdir}/sudoers.d/001-bootc"
    fi
  # Guards for the upstream payload (tuna-os/tromso#487). This element tracks
  # an upstream main branch and track-bst-sources.yml automerges ref bumps.
  - |
    # 1. The reviewed copy (files/tromso/aurora-common) always wins: drop any
    #    upstream file at a path it also ships. Overlaps are not fatal
    #    (project.conf), so otherwise the staging order would pick the winner.
    while IFS= read -r path; do
      [ -n "$path" ] || continue
      if [ -e "%{install-root}$path" ] || [ -L "%{install-root}$path" ]; then
        echo "reviewed copy wins: $path"
        rm -rf "%{install-root}$path"
      fi
    done < reviewed/aurora-common.paths

    walk() {
      for entry in "$1"/* "$1"/.[!.]*; do
        if [ -L "$entry" ] || [ -f "$entry" ]; then
          echo "$entry"
        elif [ -d "$entry" ]; then
          walk "$entry"
        fi
      done
    }

    # A missing grep must stop the build: check 2 would pass without looking.
    command -v grep >/dev/null || { echo "payload guard: grep is missing"; exit 1; }

    # 2. No passwordless sudo (tuna-os/tromso#475).
    bad=0
    for entry in "%{install-root}%{sysconfdir}/sudoers" "%{install-root}%{sysconfdir}/sudoers.d"; do
      [ -e "$entry" ] || continue
      if grep -rn "NOPASS""WD" "$entry"; then
        echo "passwordless sudo grant in upstream payload: $entry"
        bad=1
      fi
    done
    [ "$bad" = 0 ] || exit 1

    # 3. Paths that can grant privilege or run as root must be on the reviewed
    #    list (files/tromso/upstream-payload.allowed); anything else fails.
    bad=0
    for entry in $(walk "%{install-root}"); do
      rel="${entry#%{install-root}}"
      case "$rel" in
        /etc/sudoers*|/etc/polkit-1/*|/usr/share/polkit-1/*|/usr/lib/systemd/system/*|/usr/share/ublue-os/*-setup.hooks.d/*|/usr/bin/*)
          echo "sensitive upstream path: $rel"
          if ! grep -qxF "$rel" reviewed/upstream-payload.allowed; then
            echo "unreviewed upstream path: $rel (add it to files/tromso/upstream-payload.allowed after review)"
            bad=1
          fi ;;
      esac
    done
    [ "$bad" = 0 ] || exit 1
  - "%{install-extra}"
