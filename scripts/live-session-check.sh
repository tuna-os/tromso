#!/usr/bin/bash
# scripts/live-session-check.sh
# Wait until the Plasma session of the live user runs in the live QEMU VM.
# TROMSO_LIVE_READY only proves that SDDM started: a KWin or plasmashell that
# crashes leaves the user at a black screen or back at SDDM.
# Needs a debug=1 ISO, which has SSH.

set -euo pipefail

SSH_PORT="${1:?usage: live-session-check.sh <ssh_port>}"
SSH_OPTS="-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=5 -o PreferredAuthentications=password"

# shellcheck disable=SC2086 # SSH_OPTS is a list of options
guest() { sshpass -p live ssh $SSH_OPTS -p "${SSH_PORT}" liveuser@127.0.0.1 "$@"; }

# The image has no procps, so read /proc: print "<name>=<pid>" for the oldest
# process of the live user with each name.
# shellcheck disable=SC2016 # expands in the VM
LOOK='for name in kwin_wayland plasmashell; do
  for dir in $(ls -d /proc/[0-9]* 2>/dev/null | sort -t/ -k3 -n); do
    [ -O "$dir" ] && [ "$(cat "$dir/comm" 2>/dev/null)" = "$name" ] && { echo "$name=${dir#/proc/}"; continue 2; }
  done
  exit 1
done'

# Both processes must be the same ones in two looks 10 seconds apart, so a
# session that crashes and restarts does not pass.
LAST=""
for _ in $(seq 1 "${SESSION_ATTEMPTS:-24}"); do
  NOW="$(guest "${LOOK}" | tr '\n' ' ' || true)"
  if [[ "${NOW}" == *plasmashell=* && "${NOW}" == "${LAST}" ]]; then
    echo "LIVE_SESSION_OK: ${NOW}"
    exit 0
  fi
  LAST="${NOW}"
  sleep "${SESSION_DELAY:-10}"
done

echo "ERROR: the live Plasma session did not come up (last seen: ${LAST:-nothing})" >&2
# shellcheck disable=SC2016 # expands in the VM
guest 'cat /proc/[0-9]*/comm 2>/dev/null | sort | uniq -c; sudo journalctl -b --no-pager -n 100 _UID=$(id -u) + -u sddm.service' >&2 || true
exit 1
