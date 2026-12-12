"""The kconfig Qt 6.10 compatibility patch is gone with the Qt 6.12 switch.

kconfig master (since 1a24c0c4, "Expose choices as Enum map") calls
QQmlPropertyMap::create(), which Qt added in 6.11. It still declared
REQUIRED_QT_VERSION 6.10.0, so Tromso carried
patches/kconfig/0001-kconfigpropertymap-build-with-qt-6.10.patch while it
pinned Qt 6.10.3. Step 11 of docs/UPSTREAM-ALIGNMENT.md moved Qt to 6.12
(tuna-os/tromso#534), and the patch was removed with it.

Pure source inspection: stdlib only.
"""

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KCONFIG = (REPO / "elements/kde/frameworks/kconfig.bst").read_text()
JUNCTION = (REPO / "elements/kde-buildstream.bst").read_text()
PATCH = "patches/kconfig/0001-kconfigpropertymap-build-with-qt-6.10.patch"


def test_kconfig_uses_the_upstream_qt6_elements():
    for module in ("qtbase", "qtdeclarative", "qtshadertools", "qttools"):
        assert f"kde-buildstream.bst:qt/{module}.bst" in KCONFIG, module
    assert "kde/qt6/qt6-" not in KCONFIG


def test_obsolete_qt610_patch_is_gone():
    assert PATCH not in KCONFIG
    assert not (REPO / PATCH).exists()


def test_junction_serves_qt_612():
    assert "version: 6.12.0" not in JUNCTION  # pins are in the upstream repo
    assert "qt/qtbase.bst" in KCONFIG
