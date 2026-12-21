#!/usr/bin/env bash
set -euo pipefail

UNSIGNED_DIGEST=${1:?usage: signed-update-qemu.sh UNSIGNED_DIGEST SIGNED_DIGEST}
SIGNED_DIGEST=${2:?usage: signed-update-qemu.sh UNSIGNED_DIGEST SIGNED_DIGEST}
SSH_PORT=${SIGNED_UPDATE_SSH_PORT:-2222}
SSH_KEY=${SIGNED_UPDATE_SSH_KEY:?SIGNED_UPDATE_SSH_KEY is required}
[[ "$UNSIGNED_DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]] || {
	echo "ERROR: invalid unsigned image digest: ${UNSIGNED_DIGEST}" >&2
	exit 1
}
[[ "$SIGNED_DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]] || {
	echo "ERROR: invalid signed image digest: ${SIGNED_DIGEST}" >&2
	exit 1
}
SSH_OPTS=(
	-i "$SSH_KEY"
	-p "$SSH_PORT"
	-o BatchMode=yes
	-o StrictHostKeyChecking=no
	-o UserKnownHostsFile=/dev/null
	-o LogLevel=ERROR
	-o ConnectTimeout=5
)
# containers/image reports this for an image with no signature it can read.
# A looser match would also accept errors that have nothing to do with it.
NO_SIGNATURE="A signature was required, but no signature exists"
UNSIGNED_RESULT="not run"
SIGNED_RESULT="not run"

write_summary() {
	local exit_code=$?
	if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
		{
			echo "## bootc signature policy update test"
			echo
			echo "| Image digest | Result |"
			echo "| --- | --- |"
			echo "| \`${UNSIGNED_DIGEST}\` | ${UNSIGNED_RESULT} |"
			echo "| \`${SIGNED_DIGEST}\` | ${SIGNED_RESULT} |"
			echo
			echo "Overall result: $([[ "$exit_code" -eq 0 ]] && echo PASS || echo FAIL)"
		} >> "$GITHUB_STEP_SUMMARY"
	fi
}
trap write_summary EXIT

guest() {
	# ssh sends remote command text; dynamic inputs are validated digests only.
	# shellcheck disable=SC2029
	ssh "${SSH_OPTS[@]}" "root@127.0.0.1" "$@"
}

echo "Waiting for SSH on installed VM..."
for attempt in $(seq 1 60); do
	if guest true 2>/dev/null; then
		break
	fi
	if [[ "$attempt" -eq 60 ]]; then
		echo "ERROR: installed VM did not accept SSH on port ${SSH_PORT}" >&2
		exit 1
	fi
	sleep 5
done

echo "Checking that the installed image has PR #731's signature policy..."
if ! guest python3 - <<'PY'
import json

with open("/etc/containers/policy.json", encoding="utf-8") as policy_file:
    policy = json.load(policy_file)
rules = (
    policy.get("transports", {})
    .get("docker", {})
    .get("ghcr.io/tuna-os/tromso", [])
)
if not any(
    rule.get("type") == "sigstoreSigned"
    and rule.get("keyPath") == "/usr/lib/pki/containers/tromso.pub"
    for rule in rules
):
    raise SystemExit(
        "ERROR: installed image lacks PR #731's sigstoreSigned policy "
        "for ghcr.io/tuna-os/tromso with keyPath "
        "/usr/lib/pki/containers/tromso.pub"
    )
PY
then
	echo "ERROR: installed image lacks PR #731's policy" >&2
	exit 1
fi

guest bash -s <<'REMOTE'
set -euo pipefail
mkdir -p /etc/containers/registries.conf.d
cat > /etc/containers/registries.conf.d/99-signed-update-test.conf <<'EOF'
[[registry]]
prefix = "ghcr.io/tuna-os/tromso"
location = "10.0.2.2:5000/tromso"
insecure = true
EOF
REMOTE

# No --enforce-container-sigpolicy: installed systems update without it. The
# flag asks for a `default` policy that requires signatures, which is not what
# the scoped rule under test gives.
echo "Checking that bootc rejects the unsigned image..."
set +e
UNSIGNED_OUTPUT=$(guest bootc switch "ghcr.io/tuna-os/tromso@${UNSIGNED_DIGEST}" 2>&1)
UNSIGNED_STATUS=$?
set -e
printf '%s\n' "$UNSIGNED_OUTPUT"
if [[ "$UNSIGNED_STATUS" -eq 0 ]]; then
	UNSIGNED_RESULT="FAIL - accepted (exit 0)"
	echo "ERROR: bootc switch accepted an unsigned image" >&2
	exit 1
fi
if ! grep -qF "$NO_SIGNATURE" <<<"$UNSIGNED_OUTPUT"; then
	UNSIGNED_RESULT="FAIL - rejected for a non-policy error (exit ${UNSIGNED_STATUS})"
	echo "ERROR: unsigned image failed for a reason other than a missing signature" >&2
	exit 1
fi
UNSIGNED_RESULT="PASS - rejected (exit ${UNSIGNED_STATUS}; no signature)"

guest rm -f /etc/containers/registries.conf.d/99-signed-update-test.conf

echo "Checking that bootc accepts the CI-signed image..."
if SIGNED_OUTPUT=$(guest bootc switch "ghcr.io/tuna-os/tromso@${SIGNED_DIGEST}" 2>&1); then
	printf '%s\n' "$SIGNED_OUTPUT"
	SIGNED_RESULT="PASS - accepted"
else
	SIGNED_STATUS=$?
	printf '%s\n' "$SIGNED_OUTPUT"
	SIGNED_RESULT="FAIL - rejected (exit ${SIGNED_STATUS})"
	echo "ERROR: bootc switch rejected the signed image" >&2
	if grep -qF "$NO_SIGNATURE" <<<"$SIGNED_OUTPUT"; then
		echo "ERROR: the guest found no signature it can read. It looks only for the tag" \
			"${SIGNED_DIGEST/:/-}.sig; it does not read sigstore bundles, which cosign 3 writes by default" >&2
	fi
	exit 1
fi

echo "Unsigned result: ${UNSIGNED_RESULT}"
echo "Signed result: ${SIGNED_RESULT}"
