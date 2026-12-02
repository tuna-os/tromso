#!/usr/bin/env bash
# Fail when Qt in IMAGE finds no font (tuna-os/tromso#600).
#
# A Qt built without fontconfig reads fonts only from QT_QPA_FONTDIR
# (default /usr/lib/fonts). The image has fonts in /usr/share/fonts, so
# Qt.fontFamilies() was empty and SDDM drew every glyph as an empty box.
# fc-list cannot catch this: fontconfig itself works. Ask Qt.
#
# Usage: check-image-qt-fonts.sh IMAGE   (run as a user that sees IMAGE)
set -euo pipefail

image=${1:?usage: $0 IMAGE}
checks=$(cd "$(dirname "$0")/image-checks" && pwd)

out=$(timeout 120 podman run --rm --network none \
    -v "${checks}:/checks:ro" \
    -e QT_QPA_PLATFORM=offscreen -e LANG=C.UTF-8 -e XDG_RUNTIME_DIR=/tmp \
    "$image" qml /checks/qt-fonts.qml 2>&1) || {
    echo "$out" >&2
    echo "error: qml did not run in $image" >&2
    exit 1
}
line=$(printf '%s\n' "$out" | grep -o 'QT_FONT_FAMILIES [0-9]*.*' | head -1 || true)
count=$(printf '%s\n' "$line" | awk '{print $2}')
if [ -z "$count" ]; then
    echo "$out" >&2
    echo "error: no QT_FONT_FAMILIES line from qml" >&2
    exit 1
fi
echo "$line"
if [ "$count" -eq 0 ]; then
    echo "error: Qt finds no font family in $image; every glyph draws as an empty box" >&2
    exit 1
fi
