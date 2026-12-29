#!/usr/bin/env bash
# VM test of the shipped update policy (tromso#659): install the published
# image, put this checkout's policy files on it, and check that bootc refuses
# an update without a key signature and stages a key-signed one.
#
# Usage: update-policy-test.sh <output dir>
#
# Only `bootc switch` runs: the new source is a digest ref, so a later
# `bootc upgrade` has nothing to fetch and would not test the policy.
#
# Needs root, KVM, OVMF, podman, skopeo, jq, python3-yaml and 40 GB of disk.
set -euo pipefail

OUT=${1:?usage: update-policy-test.sh OUTPUT_DIR}
IMAGE=ghcr.io/tuna-os/tromso
# Published before and after key signing started.
REFUSED_TAG=nightly-20261202
ACCEPTED_TAG=nightly-20261224
# containers/image reports this for an image with no signature it can read.
NO_SIGNATURE="A signature was required, but no signature exists"
PORT=2323
SCRIPTS=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT"
OUT=$(realpath "$OUT")
WORK=$(mktemp -d -p "${BOOT_TEST_DIR:-/var/tmp}" update-policy.XXXXXX)
QEMU_PID=
cleanup() {
	[[ -z "$QEMU_PID" ]] || kill "$QEMU_PID" 2>/dev/null || true
	rm -rf "$WORK"
}
trap cleanup EXIT

fail() {
	echo "::error::$*" >&2
	exit 1
}

echo "== resolve digests"
tags=$(skopeo list-tags "docker://$IMAGE" | jq -r '.Tags[]')
resolve() {
	local digest
	grep -qxF "$1" <<<"$tags" || fail "tag $1 is missing from $IMAGE"
	digest=$(skopeo inspect --format '{{.Digest}}' "docker://$IMAGE:$1")
	[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]] || fail "tag $1 has no usable digest: $digest"
	echo "$digest"
}
has_signature() { grep -qxF "${1/:/-}.sig" <<<"$tags"; }
latest=$(resolve latest)
refused=$(resolve "$REFUSED_TAG")
accepted=$(resolve "$ACCEPTED_TAG")
# On this composefs install, the imageDigest of `bootc status` is the config
# digest of an image, not the manifest digest that a ref or a .sig tag names.
accepted_config=$(skopeo inspect --raw "docker://$IMAGE@$accepted" | jq -r '.config.digest // "none"')
[[ "$accepted_config" =~ ^sha256:[a-f0-9]{64}$ ]] ||
	fail "$ACCEPTED_TAG has no usable config digest: $accepted_config"
printf 'latest (installed): %s\n%s (refused): %s\n%s (accepted): %s, config %s\n' \
	"$latest" "$REFUSED_TAG" "$refused" "$ACCEPTED_TAG" "$accepted" "$accepted_config"
! has_signature "$refused" || fail "$REFUSED_TAG has a key signature, so it cannot test a refusal"
has_signature "$accepted" || fail "$ACCEPTED_TAG has no key signature"
[[ "$accepted" != "$latest" ]] || fail "$ACCEPTED_TAG has the same digest as :latest, so there is no update to test"

echo "== install"
# As in ogc-boot-test.sh: install from an OCI layout, as the live medium does.
podman pull "$IMAGE@$latest"
podman tag "$IMAGE@$latest" localhost/tromso-update-policy:installed
skopeo copy containers-storage:localhost/tromso-update-policy:installed "oci:$WORK/oci"
truncate -s 40G "$WORK/disk.raw"
podman run --rm --privileged --pid=host --security-opt label=type:unconfined_t \
	-v /dev:/dev -v "$WORK:/data" \
	localhost/tromso-update-policy:installed \
	bootc install to-disk --via-loopback /data/disk.raw --source-imgref oci:/data/oci \
	--target-imgref "$IMAGE:latest" \
	--composefs-backend --bootloader systemd --filesystem btrfs --generic-image --wipe \
	--karg console=tty0 --karg console=ttyS0 \
	--karg systemd.firstboot=no --karg systemd.journald.forward_to_console=1

ssh-keygen -q -t ed25519 -N '' -f "$WORK/key"
code='' vars=''
for d in ${OVMF_DIRS:-/usr/share/OVMF /usr/share/edk2/ovmf}; do
	for s in _4M ''; do
		if [[ -z "$code" && -f "$d/OVMF_CODE$s.fd" ]]; then
			code=$d/OVMF_CODE$s.fd vars=$d/OVMF_VARS$s.fd
		fi
	done
done
[[ -n "$code" ]] || fail "no OVMF firmware found"
cp "$vars" "$WORK/vars.fd"

# SSH for this VM only, through SMBIOS credentials; the disk is not changed.
credentials=$(bash "$SCRIPTS/signed-update-ssh-credentials.sh" "$WORK/key.pub")
SMBIOS=()
while read -r value; do SMBIOS+=(-smbios "$value"); done <<<"$credentials"

echo "== boot"
qemu-system-x86_64 -machine q35,accel=kvm -cpu host -m 6G -smp 4 \
	-drive "if=pflash,format=raw,readonly=on,file=$code" \
	-drive "if=pflash,format=raw,file=$WORK/vars.fd" \
	-drive "file=$WORK/disk.raw,format=raw,if=virtio,cache=unsafe" \
	-device virtio-vga -display none \
	-netdev "user,id=n,hostfwd=tcp:127.0.0.1:$PORT-:22" -device virtio-net-pci,netdev=n \
	"${SMBIOS[@]}" \
	-serial "file:$OUT/serial.log" &
QEMU_PID=$!

guest() {
	# The dynamic parts of each command are validated digests.
	# shellcheck disable=SC2029
	ssh -i "$WORK/key" -p "$PORT" -o BatchMode=yes -o StrictHostKeyChecking=no \
		-o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=5 root@127.0.0.1 "$@"
}
for attempt in $(seq 1 120); do
	guest true 2>/dev/null && break
	if [[ "$attempt" -eq 120 ]] || ! kill -0 "$QEMU_PID" 2>/dev/null; then
		tail -n 60 "$OUT/serial.log" || true
		fail "the installed VM did not accept SSH"
	fi
	sleep 5
done

deployment() {
	guest bootc status --format json | jq -r ".status.$1.image.imageDigest // \"none\""
}
booted=$(deployment booted)
echo "booted: $booted"
[[ "$booted" =~ ^sha256:[a-f0-9]{64}$ ]] || fail "no image digest for the booted deployment: $booted"
[[ "$booted" != "$accepted_config" ]] || fail "$ACCEPTED_TAG is the booted image, so there is no update to test"

echo "== put the policy of this checkout on the VM"
python3 "$SCRIPTS/stage-container-policy.py" "$(dirname "$SCRIPTS")" "$WORK/context"
tar -C "$WORK/context" -cf - sources commands |
	guest 'rm -rf /tmp/policy && mkdir /tmp/policy && tar -C /tmp/policy --no-same-owner -xf -'
guest bash -s <<'REMOTE'
set -euo pipefail
bootc usr-overlay
# Not -a: the directories of the image keep their owner and mode.
cp -r /tmp/policy/sources/. /
for c in /tmp/policy/commands/*.sh; do sed 's|/install-root||g' "$c" | sh -e; done
cat /etc/containers/policy.json /etc/containers/registries.d/tuna-os-tromso.yaml
REMOTE

switch() {
	local status=0
	guest bootc switch "$IMAGE@$1" >"$OUT/$2.stdout" 2>"$OUT/$2.stderr" || status=$?
	echo "-- stdout"
	cat "$OUT/$2.stdout"
	echo "-- stderr"
	cat "$OUT/$2.stderr"
	echo "-- exit $status"
	return "$status"
}

echo "== bootc must refuse $REFUSED_TAG"
staged=$(deployment staged)
[[ "$staged" == none ]] || fail "a deployment is already staged: $staged"
! switch "$refused" refused || fail "bootc accepted an image without a key signature"
grep -qF "$NO_SIGNATURE" "$OUT/refused.stderr" ||
	fail "bootc failed for a reason that is not a missing signature"
staged=$(deployment staged)
[[ "$staged" == none ]] || fail "the refused switch staged a deployment: $staged"

echo "== bootc must accept $ACCEPTED_TAG"
switch "$accepted" accepted || fail "bootc refused the key-signed image"
staged=$(deployment staged)
[[ "$staged" == "$accepted_config" ]] ||
	fail "$accepted (config $accepted_config) is not staged (staged: $staged)"
guest bootc status

echo "update-policy-test: pass"
