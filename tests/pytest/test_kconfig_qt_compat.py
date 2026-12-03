"""kconfig master vs. Tromso's pinned Qt (nightly run 46978908522).

kconfig tracks master. Since 1a24c0c4 it calls QQmlPropertyMap::create(),
which Qt added in 6.11, but it still declares REQUIRED_QT_VERSION 6.10.0.
Tromso pins Qt 6.10.3, so kconfig.bst carries a patch that falls back to
the constructor. The patch is guarded by QT_VERSION, so it is harmless on
6.11; this test asks for its removal once Qt is bumped.

Pure source inspection: stdlib only.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KCONFIG = (REPO / "elements/kde/frameworks/kconfig.bst").read_text()
QTDECLARATIVE = (REPO / "elements/kde/qt6/qt6-qtdeclarative.bst").read_text()
PATCH = "patches/kconfig/0001-kconfigpropertymap-build-with-qt-6.10.patch"


def _qt_version():
    match = re.search(r"qtdeclarative-everywhere-src-(\d+)\.(\d+)\.(\d+)\.tar", QTDECLARATIVE)
    assert match, "cannot read the Qt Declarative version"
    return tuple(int(part) for part in match.groups())


def test_kconfig_builds_against_the_pinned_qt():
    if _qt_version() >= (6, 11, 0):
        assert PATCH not in KCONFIG, "Qt is 6.11 or later: drop the kconfig patch"
        return
    assert f"path: {PATCH}" in KCONFIG
    patch = (REPO / PATCH).read_text()
    assert "QQmlPropertyMap::create(q)" in patch
    assert "#if QT_VERSION >= QT_VERSION_CHECK(6, 11, 0)" in patch
    assert "new QQmlPropertyMap(q)" in patch


def test_patch_follows_the_tracked_source():
    """The patch source must come after the git_repo source it patches."""
    sources = KCONFIG[KCONFIG.index("sources:"):]
    if PATCH in sources:
        assert sources.index("kind: git_repo") < sources.index(PATCH)
