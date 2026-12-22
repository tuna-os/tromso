#!/usr/bin/env bash
# Boot proof of an image that is not published: build the live ISO from the
# image in root's podman storage, boot it, install it with and without LUKS and
# boot both installs. build-final.yml runs this after the export when
# boot_proof is set. Why: the ISO and install workflows test the published
# image, so they cannot prove a branch.
#
#   boot-proof.sh kvm           stop early on a machine without KVM
#   boot-proof.sh deps          install the packages the tests need
#   boot-proof.sh run <image>   build the ISO and run every test
#
# <image> must be a localhost/ name. With any other name a missing local image
# would be pulled, and the proof would be about the published one.
# Logs and screenshots go to BOOT_PROOF_OUT (logs/boot-proof).
set -euo pipefail

target=tromso
out=${BOOT_PROOF_OUT:-logs/boot-proof}
iso_dir=${BOOT_PROOF_ISO_DIR:-/var/iso-build}
tmp=${BOOT_PROOF_TMP:-/tmp}

# The live system must be ready and show the brand tunaos.toml gives it, as
# build-iso.yml requires. The install test leaves both on the serial log.
check_live() {
  local log=$1
  sudo grep -qaE 'TROMSO_LIVE_READY|Finished live-ready\.service' "$log" \
    || { echo "::error::the live system did not reach the ready state"; return 1; }
  check_brand "$log"
}

check_brand() {
  local verdict
  verdict=$(sudo grep -aoE 'TUNAOS_BRANDING_(OK|FAIL)' "$1" | tail -1 || true)
  [ "$verdict" = TUNAOS_BRANDING_OK ] \
    || { echo "::error::branding verdict in $1: ${verdict:-absent}"; return 1; }
}

# The install recipes leave the installed VM running, and every VM uses the
# same SSH port.
stop_vms() {
  local socket
  for socket in "$tmp"/tromso-qemu-*.sock; do
    [ -S "$socket" ] || continue
    echo quit | sudo socat - "UNIX-CONNECT:$socket" >/dev/null 2>&1 || true
  done
  sleep 3
}

collect() {
  mkdir -p "$out"
  sudo cp "$tmp"/tromso-qemu-*.log "$tmp"/luks-screenshot-*.ppm "$tmp"/plain-screenshot-*.ppm "$out/" 2>/dev/null || true
  sudo chown -R "$(id -u):$(id -g)" "$out"
}

run() {
  local image=$1 failed=0 rc name
  case $image in
    localhost/*) ;;
    *) echo "::error::$image is not a localhost/ image"; return 2 ;;
  esac
  sudo podman image exists "$image" || { echo "::error::$image is not in root's podman storage"; return 1; }
  echo "$image" > "$target/payload_ref"

  sudo mkdir -p "$iso_dir"
  # debug=1 turns on SSH in the live session; the install tests need it.
  sudo "$(command -v just)" debug=1 installer_channel=stable output_dir="$iso_dir" iso-sd-boot "$target"
  # sudo keeps XDG_RUNTIME_DIR, so root's just leaves a tempdir there that the
  # unprivileged recipes cannot write into.
  sudo rm -rf "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/just"
  # The install recipes call `just` again without output_dir, so they look for
  # the ISO in its default.
  mkdir -p output
  sudo mv "$iso_dir/$target-live.iso" "output/$target-live.iso"
  sudo chown "$(id -u):$(id -g)" "output/$target-live.iso"

  trap 'stop_vms; collect' EXIT
  result() {
    local icon=✅
    [ "$2" = 0 ] || { icon=❌; failed=1; }
    echo "- $icon $1" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
  }
  # Every test runs, so one failure does not hide the next.
  for name in plain luks; do
    echo "::group::$name install"
    rc=0
    just "$name-test-qemu" "$target" stable || rc=$?
    stop_vms
    echo "::endgroup::"
    result "$name install and boot" "$rc"
  done
  rc=0; check_live "$tmp/tromso-qemu-plain-live-serial.log" || rc=$?
  result "live ISO ready and branded" "$rc"
  rc=0; check_brand "$tmp/tromso-qemu-plain-installed-serial.log" || rc=$?
  result "installed system branded" "$rc"
  return "$failed"
}

case ${1:-} in
  kvm)
    [ -e /dev/kvm ] || sudo modprobe kvm_intel || sudo modprobe kvm_amd || true
    # The recipes fall back to emulation, which is too slow for their limits.
    [ -c /dev/kvm ] || { echo "::error::no /dev/kvm on this machine"; exit 1; }
    ls -l /dev/kvm
    ;;
  deps)
    # Recipes call `just` again under sudo, whose path lacks the tool cache.
    sudo ln -sf "$(command -v just)" /usr/local/bin/just
    sudo apt-get update -qq
    sudo apt-get install -y -qq podman buildah skopeo mtools xorriso squashfs-tools \
      qemu-system-x86 qemu-utils ovmf socat sshpass imagemagick jq
    ;;
  run) run "${2:?image}" ;;
  *)
    echo "usage: $0 kvm|deps|run <localhost/image>" >&2
    exit 2
    ;;
esac
