#!/usr/bin/env bash
# Fail when the exported IMAGE breaks an invariant the build cannot
# guarantee by itself.
#
# - /usr/bin/kwin_wayland must keep cap_sys_nice. It is set under fakecap
#   during OCI assembly (the bst sandbox cannot setcap), and it must survive
#   build-oci, the podman import and the export re-tag.
# - The merged tree must hold no character device. A whiteout that build-oci
#   emits under a directory a lower layer already whited out shows up as a
#   character device that cannot be stat'ed, and buildah commit (the ISO
#   pipeline's squash) stops on it. The image ships no device nodes.
# - /usr/bin/ps and /usr/bin/pgrep must exist. They come from procps, which no
#   other element pulls in (#754).
# - The initramfs modules must be signed by the key built into the kernel, the
#   same one as the image's modules (check-initramfs-signers.py, #789).
#
# Usage: check-image-invariants.sh IMAGE   (as root: podman image mount)
set -euo pipefail

scripts=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
image=${1:?usage: $0 IMAGE}

mnt=$(podman image mount "$image")
trap 'podman image umount "$image" >/dev/null' EXIT
caps=$(getcap "$mnt/usr/bin/kwin_wayland" || true)
leaked=$(find "$mnt" -xdev -type c 2>/dev/null | sed "s|^$mnt||" || true)

if [ -n "$leaked" ]; then
    echo "$leaked" | head -50
    echo "::error::$(echo "$leaked" | wc -l) leaked overlay whiteouts in the exported image"
    exit 1
fi
missing=0
for tool in /usr/bin/ps /usr/bin/pgrep; do
    if [ ! -x "$mnt$tool" ]; then
        echo "::error::$tool is missing from the exported image"
        missing=1
    fi
done
[ "$missing" -eq 0 ] || exit 1
echo "getcap: ${caps:-<none>}"
case "$caps" in
    *cap_sys_nice*) ;;
    *) echo "::error::/usr/bin/kwin_wayland lacks cap_sys_nice in the exported image"; exit 1 ;;
esac
python3 "$scripts/check-initramfs-signers.py" "$mnt"
