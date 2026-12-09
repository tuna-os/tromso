#!/usr/bin/env bash
# Render this image's branding from tunaos.toml at the pinned tunaOS commit.
#
#   scripts/render-branding.sh           write files/branding/generated/
#   scripts/render-branding.sh --check   fail when the checked-in files differ
#
# branding/tunaos.pin names the commit and the [[sibling_images]] id. The
# renderer is tunaOS's own scripts/branding/render-sibling-branding.py at that
# commit, so this repository holds no brand value of its own: a fork changes
# tunaos.toml, moves the pin and runs this script. TUNAOS_ROOT=<checkout>
# renders from a local tunaOS tree instead of fetching the pinned commit.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${REPO_ROOT}/files/branding/generated"
# shellcheck source=../branding/tunaos.pin
. "${REPO_ROOT}/branding/tunaos.pin"
: "${TUNAOS_REPO:?}" "${TUNAOS_COMMIT:?}" "${SIBLING_ID:?}"

mode="write"
case "${1:-}" in
--check) mode=check ;;
"") ;;
*)
	echo "usage: $0 [--check]" >&2
	exit 2
	;;
esac

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

src="${TUNAOS_ROOT:-}"
if [[ -z "$src" ]]; then
	# A sparse, blobless fetch of the pinned commit: the config, its library,
	# the renderer and the assets it may copy, not the whole repository.
	src="${work}/tunaOS"
	git init -q "$src"
	git -C "$src" remote add origin "$TUNAOS_REPO"
	git -C "$src" sparse-checkout set --no-cone \
		/tunaos.toml /requirements-branding.txt /requirements-config.txt \
		/scripts/lib/ /scripts/branding/ /system_files/usr/share/pixmaps/ \
		"/system_files/usr/share/backgrounds/*/*-default.jpg" \
		"/system_files/usr/share/backgrounds/*/${SIBLING_ID}.jpg"
	git -C "$src" fetch -q --depth 1 --filter=blob:none origin "$TUNAOS_COMMIT"
	git -C "$src" -c advice.detachedHead=false checkout -q FETCH_HEAD
	# The splash theme is copied only when tunaOS draws it.
	theme="$(sed -n "/^id = \"${SIBLING_ID}\"/,/^\\[/s/.*plymouth = \"\\([a-z0-9-]*\\)\".*/\\1/p" "$src/tunaos.toml" | head -1)"
	theme="${theme:-$(sed -n '/^\[defaults.branding\]/,/^\[/s/^plymouth = "\(.*\)"/\1/p' "$src/tunaos.toml")}"
	[[ -z "$theme" ]] || git -C "$src" sparse-checkout add "/system_files/usr/share/plymouth/themes/${theme}/"
fi

# The lettermark needs pyfiglet at tunaOS's pinned version.
python="${PYTHON:-python3}"
pin="$(sed -n 's/^\(pyfiglet==[^[:space:]]*\).*/\1/p' "$src/requirements-branding.txt")"
if ! "$python" -c "import importlib.metadata as m, sys; sys.exit(m.version('pyfiglet') != '${pin#pyfiglet==}')" 2>/dev/null; then
	"$python" -m venv "${work}/venv"
	"${work}/venv/bin/pip" install -q --disable-pip-version-check "$pin"
	python="${work}/venv/bin/python"
fi

"$python" "$src/scripts/branding/render-sibling-branding.py" \
	--root "$src" --sibling "$SIBLING_ID" --out "${work}/generated" >/dev/null

if [[ "$mode" == check ]]; then
	if ! git diff --no-index --stat --exit-code "$OUT" "${work}/generated"; then
		echo "files/branding/generated/ differs from tunaos.toml at ${TUNAOS_COMMIT}." >&2
		echo "Run scripts/render-branding.sh and commit the result." >&2
		exit 1
	fi
	echo "files/branding/generated/ matches tunaos.toml at ${TUNAOS_COMMIT} ([[sibling_images]] ${SIBLING_ID})"
else
	rm -rf "$OUT"
	mkdir -p "$(dirname "$OUT")"
	cp -a "${work}/generated" "$OUT"
	echo "Rendered ${OUT#"${REPO_ROOT}/"} from tunaos.toml at ${TUNAOS_COMMIT}"
fi
