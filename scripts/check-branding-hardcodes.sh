#!/usr/bin/env bash
# Fail when this repository writes a brand value by hand.
#
# The brand comes from tunaos.toml through scripts/render-branding.sh, into
# files/branding/generated/. A value that also appears as a literal elsewhere
# (the accent, "part of <project>", an os-release key, a splash selection, an
# About-page file) would not follow a change of tunaos.toml. The literals are
# taken from the rendered branding.env, so this check follows the config too.
#
# Not scanned: the generated files, docs, tests, and upstream trees vendored
# for elements that are not in the image graph (listed with the reason below).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
# shellcheck source=../files/branding/generated/branding.env
. files/branding/generated/branding.env

excluded() {
	case "$1" in
	files/branding/generated/* | docs/* | tests/* | runbooks/* | *.md) return 0 ;;
	# Script and doc of this check name the patterns.
	scripts/check-branding-hardcodes.sh | scripts/render-branding.sh | branding/tunaos.pin) return 0 ;;
	# gnome-build-meta's os-release templates (elements/sdk/os-release.bst,
	# elements/kde-linux-system/os-release.bst). oci/os-release.bst and
	# tromso/branding.bst stage after them in oci/tromso.bst, so the image
	# shows the generated files (bst show --deps all order).
	files/os-release/*) return 0 ;;
	# KDE Linux's own system image (proto-installer, sysupdate), not Tromso's.
	files/kde-linux-system/*) return 0 ;;
	esac
	return 1
}

rgb_semi="${SIBLING_ACCENT_RGB//,/;}"
accent="${SIBLING_ACCENT#\#}"
# Each pattern with the reason a match is a hand-written brand.
patterns=(
	"${accent}|the accent, tunaos.toml branding.accent"
	"${rgb_semi}|the accent as an ANSI colour"
	"${SIBLING_ACCENT_RGB}|the accent as RGB"
	"part of ${TUNAOS_PROJECT_NAME}|the attribution line, [project] name"
	"^[[:space:]\"']*(PRETTY_NAME|DEFAULT_HOSTNAME|ANSI_COLOR|LOGO|HOME_URL|BUG_REPORT_URL|SUPPORT_URL|DOCUMENTATION_URL|CPE_NAME|VENDOR_NAME|VARIANT)=|an os-release branding key"
	"^[[:space:]]*Theme=|a plymouth theme selection, branding.plymouth"
	"${SIBLING_NAME} (Live|Installer|KDE Linux)|a product name, the record id"
)

found=0
while IFS= read -r -d '' file; do
	excluded "$file" && continue
	[[ -f "$file" && ! -L "$file" ]] || continue
	grep -Iq . "$file" 2>/dev/null || continue
	for entry in "${patterns[@]}"; do
		pattern="${entry%|*}"
		why="${entry##*|}"
		if [[ "$why" == "the accent"* ]]; then
			hits="$(grep -n -i -F -e "$pattern" "$file" || true)"
		else
			hits="$(grep -n -E -e "$pattern" "$file" || true)"
		fi
		# Workflow and job names are CI identifiers (required checks), not
		# what the image shows.
		[[ "$why" == "a product name"* && "$file" == .github/* ]] && hits=""
		[[ -n "$hits" ]] || continue
		while IFS= read -r hit; do
			echo "${file}:${hit%%:*}: ${why}: ${hit#*:}"
		done <<<"$hits"
		found=1
	done
done < <(git ls-files -z)

for about in $(git ls-files | grep -E '(^|/)kcm-about-distrorc$' || true); do
	excluded "$about" && continue
	echo "${about}: KDE's About page file; files/branding/generated/ renders it"
	found=1
done

if [[ $found -ne 0 ]]; then
	echo "Hand-written branding found. Take the value from files/branding/generated/ (scripts/render-branding.sh) instead." >&2
	exit 1
fi
echo "No hand-written branding outside files/branding/generated/"
