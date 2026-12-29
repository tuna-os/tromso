#!/usr/bin/env bash
# Print QEMU -smbios values that open root SSH on an installed test VM.
#
# Installed images ship sshd off and hold no host keys. systemd reads system
# credentials from SMBIOS type 11 strings, so the test needs no change on the
# installed disk:
#   tmpfiles.extra                          writes the key where sshd reads it
#   systemd.unit-dropin.multi-user.target   starts sshd.service, whose
#                                           ExecStartPre creates the host keys
# The ssh.listen credential does not work here: its socket runs `sshd -i`,
# which exits when there are no host keys. tunaOS's installer-e2e harness
# (scripts/installer-e2e/run_e2e.py) uses the same two credentials.
#
# Usage: signed-update-ssh-credentials.sh <public-key-file>
set -euo pipefail

KEY=$(<"${1:?usage: signed-update-ssh-credentials.sh PUBLIC_KEY_FILE}")
[[ -n "$KEY" && "$KEY" != *$'\n'* ]] || {
	echo "ERROR: $1 must hold exactly one public key" >&2
	exit 1
}

credential() {
	printf 'type=11,value=io.systemd.credential.binary:%s=%s\n' "$1" "$(base64 -w0)"
}

credential tmpfiles.extra <<EOT
f+ /etc/ssh/signed-update_authorized_keys 0644 root root - ${KEY}
f+ /etc/ssh/sshd_config.d/00-signed-update.conf 0600 root root - AuthorizedKeysFile /etc/ssh/signed-update_authorized_keys
EOT
credential systemd.unit-dropin.multi-user.target <<'EOT'
[Unit]
Wants=sshd.service
EOT
