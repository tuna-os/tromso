#!/usr/bin/env bash
# The element cache around a whole build on one machine: build-final.yml runs
# this instead of the multi-runner jobs. Why: tuna-os/ci
# docs/buildstream-cache-aws.md.
#
#   one-machine-build.sh prepare   settings a fresh AWS machine lacks
#   one-machine-build.sh pull      fetch every element GHCR already has
#   one-machine-build.sh watch     push each element as soon as it is built
#   one-machine-build.sh finish    one last push, then stop
#
# Needs FINAL_TARGET, IMAGE_NAME, GITHUB_REPOSITORY and RUNNER_TEMP. A cache
# problem costs build time, never correctness, so it does not stop the build.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
cache=${HOME}/.cache/buildstream
commit=$(sed -n 's/^BST_CI_COMMIT=//p' "$here/cas-restore-stream.sh")
bst_ci=${HOME}/.cache/bst-ci/restore-${commit}
script=$bst_ci/scripts/element_cache.py
plan=$RUNNER_TEMP/plan-keys.txt
stop=$RUNNER_TEMP/element-cache.stop
log=$RUNNER_TEMP/element-cache.log
pid_file=$RUNNER_TEMP/element-cache.pid

base() { python3 "$script" ref "$GITHUB_REPOSITORY" "$IMAGE_NAME" ""; }

case ${1:-} in
  prepare)
    # Ubuntu's default stops rootless podman; GitHub's own images turn it off.
    sudo sysctl -e -w kernel.apparmor_restrict_unprivileged_userns=0
    [ -e /dev/fuse ] || sudo modprobe fuse
    df -h "$HOME" "$PWD"
    ;;
  pull)
    if [ ! -f "$script" ]; then
      rm -rf "$bst_ci"
      git init -q "$bst_ci"
      git -C "$bst_ci" fetch -q --depth 1 https://github.com/tuna-os/bst-ci "$commit"
      git -C "$bst_ci" checkout -q FETCH_HEAD
    fi
    mkdir -p "$cache"
    # The whole graph, so no planning job is needed.
    # It fetches the junctions first, and their servers fail now and then
    # (invent.kde.org answered 500 in run 51067082379).
    for wait in ${RETRY_WAITS:-30 120 300} last; do
      if just bst show --deps all --format '%{name}=%{full-key}' "$FINAL_TARGET" > "$plan.all"; then break; fi
      [ "$wait" != last ] || { echo "::error::cannot read the build graph"; exit 1; }
      echo "::warning::cannot read the build graph; trying again in $wait seconds"
      sleep "$wait"
    done
    grep -E '^[^ ]+=[0-9a-f]{64}$' "$plan.all" > "$plan"
    python3 "$script" pull "$cache" "$(base)" --plan-keys "$plan" \
      --missing "$RUNNER_TEMP/missing.txt" \
      || { echo "::warning::the element cache could not be read"; cp "$plan" "$RUNNER_TEMP/missing.txt"; }
    echo "one machine: $(wc -l < "$plan") elements, $(wc -l < "$RUNNER_TEMP/missing.txt") not in GHCR" \
      | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
    ;;
  watch)
    rm -f "$stop"
    nohup python3 "$script" watch "$cache" "$(base)" --plan-keys "$plan" \
      --state "$RUNNER_TEMP/element-cache.state" --stop-file "$stop" > "$log" 2>&1 &
    echo $! > "$pid_file"
    ;;
  finish)
    [ -f "$pid_file" ] || exit 0
    pid=$(cat "$pid_file")
    touch "$stop"
    for _ in $(seq 1 360); do kill -0 "$pid" 2>/dev/null || break; sleep 5; done
    kill "$pid" 2>/dev/null || true
    tail -n 20 "$log"
    ;;
  *)
    echo "usage: $0 prepare|pull|watch|finish" >&2
    exit 2
    ;;
esac
