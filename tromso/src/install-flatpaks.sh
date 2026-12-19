#!/usr/bin/bash
# Pre-install flatpaks into the live squashfs.
#
# Uses --mount=type=cache,target=/var/cache/flatpak-dl to persist the flatpak
# ostree repo across builds.  On each run the script:
#   1. Seeds /var/lib/flatpak/repo from the build cache (warm start)
#   2. Reconciles to match /tmp/flatpaks-list (only deltas downloaded)
#   3. Saves the repo back to the cache for next build
#
# /tmp/flatpaks-list is COPYd by the Containerfile so it's always current.
# Requires network at build time; CAP_SYS_ADMIN for dbus.

set -exo pipefail

FLATPAK_CACHE="/var/cache/flatpak-dl"

mkdir -p "${FLATPAK_CACHE}/tmp"
export TMPDIR="${FLATPAK_CACHE}/tmp"
mkdir -p /run/dbus
# flatpak's OCI token fetch opens /var/tmp, which the build container lacks
# ("Failed to get tokens for ref: opendir(/var/tmp)").
mkdir -p -m 1777 "$(readlink -f /var/tmp)"

# The system dbus-daemon refuses to start without a valid machine-id. Minimal
# build containers don't have one populated, so generate it on demand.
if [ ! -s /etc/machine-id ]; then
    systemd-machine-id-setup || dbus-uuidgen --ensure=/etc/machine-id
fi

dbus-daemon --system --fork --nopidfile
sleep 1

if [ -d "${FLATPAK_CACHE}/repo/refs" ]; then
    echo "Seeding flatpak repo from build cache..."
    rsync -a --ignore-existing "${FLATPAK_CACHE}/repo/" /var/lib/flatpak/repo/ || true
    echo "Cache seed complete"
fi

flatpak remote-add --system --if-not-exists flathub \
    https://dl.flathub.org/repo/flathub.flatpakrepo

# TunaOS installer frontend (fisherman backend bundled at /app/bin/fisherman),
# built into the ISO from the digest-pinned OCI bundle (Containerfile, stage
# installer-flatpak); see INSTALLER-FRONTENDS.md. No Flatpak remote of TunaOS
# is used: the tuna-os remote is deleted in case an older build cache still
# names it, and the local remote exists only for this install, so neither the
# live system nor an installed target carries a remote pointing at the build.
# INSTALLER_CHANNEL is accepted for CLI compat; the digest pin is the channel.
INSTALLER_APP_ID="org.tunaos.InstallerKde"
flatpak remote-delete --system --force tuna-os 2>/dev/null || true
flatpak remote-add --system --if-not-exists --no-gpg-verify installer-local \
    file:///installer-repo
flatpak install --system --noninteractive --reinstall --no-related \
    installer-local "${INSTALLER_APP_ID}"
flatpak remote-delete --system --force installer-local
flatpak info --system "${INSTALLER_APP_ID}" >/dev/null

flatpak override --system --filesystem=/etc:ro "${INSTALLER_APP_ID}"

readarray -t WANTED < <(grep -v '^[[:space:]]*#' /tmp/flatpaks-list | grep -v '^[[:space:]]*$')

flatpak install --system --noninteractive --no-related --or-update flathub "${WANTED[@]}"

readarray -t INSTALLED < <(flatpak list --app --system --columns=application 2>/dev/null || true)
for app in "${INSTALLED[@]}"; do
    [[ "$app" == "org.tunaos.InstallerKde" ]] && continue
    if [[ ! " ${WANTED[*]} " =~ " ${app} " ]]; then
        echo "Removing dropped flatpak: $app"
        flatpak uninstall --system --noninteractive "$app" || true
    fi
done

flatpak uninstall --system --noninteractive --unused || true

echo "Saving flatpak repo to build cache..."
mkdir -p "${FLATPAK_CACHE}"
rsync -a --delete /var/lib/flatpak/repo/ "${FLATPAK_CACHE}/repo/"
echo "Cache updated"
