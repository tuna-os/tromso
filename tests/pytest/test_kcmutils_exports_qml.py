"""KCMUtilsQuick must hand its users the QML headers again.

kcmutils 6.32 made Qt6::Qml private to KCMUtilsQuick and dropped
<QQmlComponent> from kquickconfigmodule.h. The Plasma refs Tromso pins
still relied on that, so KCMs failed one after another in core: kwin's
virtual keyboard and Xwayland KCMs (runs 47842703803 and 47881853585)
and plasma-workspace's look-and-feel KCM (run 47905291053, moc
"Undefined interface"). One kcmutils patch restores what 6.20 exported.
Drop it once the pinned Plasma refs include the upstream fixes; it also
stops applying if kcmutils changes these lines.

Pure source inspection: stdlib only.
"""

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ELEMENT = (REPO / "elements/kde/frameworks/kcmutils.bst").read_text()
PATCH = "patches/kcmutils/0001-export-qt6qml-include-qqmlcomponent.patch"


def test_kcmutils_applies_the_patch_after_its_source():
    assert f"path: {PATCH}" in ELEMENT
    sources = ELEMENT[ELEMENT.index("sources:"):]
    assert sources.index("kind: git_repo") < sources.index(PATCH)


def test_patch_exports_qml_to_users():
    patch = (REPO / PATCH).read_text()
    assert "+#include <QQmlComponent>" in patch
    assert "+++ b/src/quick/CMakeLists.txt" in patch
    assert "-    Qt6::Qml" in patch and "+    Qt6::Qml" in patch
    assert '+find_dependency(Qt6Qml "@REQUIRED_QT_VERSION@")' in patch
