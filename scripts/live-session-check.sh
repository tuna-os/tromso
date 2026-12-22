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

# Both processes must be the same ones in two looks 10 seconds apart, so a
# session that crashes and restarts does not pass.
LAST=""
for _ in $(seq 1 "${SESSION_ATTEMPTS:-24}"); do
  # shellcheck disable=SC2016 # expands in the VM
  NOW="$(guest 'k=$(pgrep -u liveuser -o -x kwin_wayland) && p=$(pgrep -u liveuser -o -x plasmashell) && echo "kwin_wayland=$k plasmashell=$p"' || true)"
  if [[ -n "${NOW}" && "${NOW}" == "${LAST}" ]]; then
    echo "LIVE_SESSION_OK: ${NOW}"
    exit 0
  fi
  LAST="${NOW}"
  sleep "${SESSION_DELAY:-10}"
done

echo "ERROR: the live Plasma session did not come up (last seen: ${LAST:-nothing})" >&2
# shellcheck disable=SC2016 # expands in the VM
guest 'ps -u liveuser -o pid=,comm=; journalctl -b --no-pager -n 100 _UID=$(id -u)' >&2 || true
exit 1
