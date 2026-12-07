"""kwin vs. newer KDE Frameworks headers (run 47727272506).

kwin tracks master, but its pinned commit 36a51bdf calls
qmlRegisterAnonymousType() in the virtual keyboard KCM without including
qqml.h. Newer KDE Frameworks headers stopped pulling it in, so core stopped
with "qmlRegisterAnonymousType was not declared in this scope". kwin master
includes qqml.h itself; drop the patch once the tracked ref has that fix,
because the patch then no longer applies.

Pure source inspection: stdlib only.
"""

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KWIN = (REPO / "elements/kde/plasma/kwin.bst").read_text()
PATCH = "patches/kwin/0002-kcm-virtualkeyboard-include-qqml.patch"


def test_kwin_patch_adds_the_qqml_include():
    assert f"path: {PATCH}" in KWIN
    patch = (REPO / PATCH).read_text()
    assert "+++ b/src/kcms/virtualkeyboard/kcmvirtualkeyboard.cpp" in patch
    assert "+#include <qqml.h>" in patch


def test_patch_follows_the_tracked_source():
    """The patch source must come after the git_repo source it patches."""
    sources = KWIN[KWIN.index("sources:"):]
    assert sources.index("kind: git_repo") < sources.index(PATCH)


def test_kwin_patch_links_qtqml():
    """Without Qt::Qml the KCM can't find qqml.h (run 47842703803)."""
    patch = (REPO / PATCH).read_text()
    assert "+++ b/src/kcms/virtualkeyboard/CMakeLists.txt" in patch
    assert "+    Qt::Qml" in patch
