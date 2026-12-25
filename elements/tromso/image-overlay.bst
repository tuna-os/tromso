kind: manual
description: Image overlay payload vendored from ublue-os/aurora system_files/shared (functional files only)

sources:
- kind: git_repo
  url: github:ublue-os/aurora.git
  track: main
  ref: stable-20261117.1-132-g7f20cc7ef0839d809742bf6a060ce38342fcece5
- kind: local
  path: files/tromso/aurora-common.paths
  directory: reviewed
- kind: local
  path: files/tromso/upstream-payload.allowed
  directory: reviewed

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

# The artwork guard below uses `find`, but `manual` elements build in a
# minimal sandbox without findutils (nightly multi-runner red since
# 2026-09-26: `sh: find: command not found`, exit 127). Same pattern as
# elements/kde-linux-deps/microcode.bst.
# The payload guards below use `grep`, which the minimal sandbox lacks: every
# reviewed path was reported as unreviewed, and the passwordless-sudo check
# found nothing (tuna-os/tromso#735).
build-depends:
- freedesktop-sdk.bst:public-stacks/runtime-gnu.bst
- freedesktop-sdk.bst:components/findutils.bst
- freedesktop-sdk.bst:components/grep.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  # Artwork guard. This element tracks ublue-os/aurora's main branch and
  # track-bst-sources.yml automerges ref bumps, so an upstream commit could
  # otherwise re-introduce Aurora artwork into the image without review
  # (tuna-os/tromso#300). Drop any image assets before staging; only functional
  # files are wanted from this payload.
  - |
    find system_files -type f \( \
        -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.jxl' \
        -o -iname '*.svg' -o -iname '*.svgz' -o -iname '*.webp' -o -iname '*.gif' \
      \) -print -delete
  - |
    if [ -d system_files/shared/usr ]; then
      cp -r system_files/shared/usr/./ "%{install-root}%{prefix}/"
    fi
    if [ -d system_files/shared/etc ]; then
      mkdir -p "%{install-root}%{sysconfdir}"
      cp -r system_files/shared/etc/./ "%{install-root}%{sysconfdir}/"
      # containers-config.bst owns the container policy. This element stages
      # after it (name order) and overlaps are not fatal (project.conf), so a
      # policy.json in Aurora's tree would otherwise replace the reviewed one.
      rm -f "%{install-root}%{sysconfdir}/containers/policy.json"
      # Upstream zsh (kde-linux-deps/zsh.bst) owns /etc/zsh. This payload
      # follows an upstream main branch with automerged bumps, and overlaps are
      # not fatal, so a file here could silently replace zsh's own.
      rm -rf "%{install-root}%{sysconfdir}/zsh"
    fi
  # Aurora's bootc install config is not Tromso's: elements/oci/integration/
  # bootc-config.bst owns /usr/lib/bootc/install. Aurora's 20-aurora.toml sets
  # `enforce-container-sigpolicy`, which the bootc that Tromso ships (v1.15.1)
  # rejects, so every `bootc install` from the image fails to parse its config
  # (tunaOS run 46584398102).
  - rm -f "%{install-root}%{prefix}/lib/bootc/install/20-aurora.toml"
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
