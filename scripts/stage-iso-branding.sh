#!/usr/bin/env bash
# Stage the brand in this checkout for the live-ISO build.
#
# `just container` builds the live image on the published OCI payload
# (<target>/payload_ref), which can predate the branding in this checkout.
# The live ISO must still show the brand in files/branding/generated/, so
# the build copies that tree over the payload. This script stages the tree
# in the container build context and writes the live /usr/lib/os-release (the
# generated branding keys plus the technical keys the image's
# include/branding-os-release.yml adds) and /etc/hostname (staged here for COPY
# because Podman bind-mounts /etc/hostname during RUN and discards writes).
#
# Usage: stage-iso-branding.sh <destination>
set -euo pipefail

DEST=${1:?usage: stage-iso-branding.sh DESTINATION}
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GENERATED="${REPO_ROOT}/files/branding/generated"

# shellcheck source=../files/branding/generated/branding.env
. "${GENERATED}/branding.env"
: "${SIBLING_ID:?}" "${SIBLING_IMAGE:?}" "${SIBLING_IMAGE_VENDOR:?}" "${SIBLING_LIVE_HOSTNAME:?}"

rm -rf "${DEST}"
mkdir -p "${DEST}/usr/lib" "${DEST}/etc"
cp -a "${GENERATED}/rootfs/." "${DEST}/"

{
	cat "${GENERATED}/os-release"
	cat <<EOS
ID_LIKE=fedora
VERSION="latest"
VERSION_ID="latest"
OSTREE_VERSION="latest"
BOOTC_IMAGE=1
IMAGE_ID="${SIBLING_ID}"
IMAGE_NAME="${SIBLING_ID}"
IMAGE_VENDOR="${SIBLING_IMAGE_VENDOR}"
IMAGE_REF="ostree-image-signed:docker://${SIBLING_IMAGE}"
IMAGE_FLAVOR="main"
IMAGE_TAG="latest"
IMAGE_VERSION="latest"
EOS
} >"${DEST}/usr/lib/os-release"
ln -sfn ../usr/lib/os-release "${DEST}/etc/os-release"
printf '%s\n' "${SIBLING_LIVE_HOSTNAME}" >"${DEST}/etc/hostname"
chmod 0644 "${DEST}/etc/hostname"
