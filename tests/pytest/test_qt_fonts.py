"""Qt must find the image's fonts (tuna-os/tromso#600).

qt6-qtbase had no fontconfig in its sandbox, so Qt's configure turned the
feature off without an error. Qt then read fonts only from QT_QPA_FONTDIR
(/usr/lib/fonts), which does not exist, and SDDM drew every glyph as an
empty box. Turning the features on explicitly makes configure fail if a
dependency goes missing again. build-final.yml asks Qt in the exported
image for its font families.

Pure source inspection: stdlib only.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
QTBASE = (REPO / "elements/kde/qt6/qt6-qtbase.bst").read_text()
BUILD_FINAL = (REPO / ".github/workflows/build-final.yml").read_text()
CHECK = REPO / "scripts/check-image-qt-fonts.sh"


def _depends(text):
    block = re.search(r"^depends:\n((?:- .*\n|#.*\n)+)", text, re.MULTILINE)[1]
    return re.findall(r"^- (\S+)", block, re.MULTILINE)


def test_qtbase_depends_on_the_font_stack():
    deps = _depends(QTBASE)
    for component in ("fontconfig", "freetype", "harfbuzz"):
        assert f"freedesktop-sdk.bst:components/{component}.bst" in deps, component


def test_qtbase_requires_fontconfig_at_configure_time():
    for feature in ("fontconfig", "system_freetype", "system_harfbuzz"):
        assert f"-DQT_FEATURE_{feature}=ON" in QTBASE, feature


def test_build_final_asks_qt_for_fonts():
    assert CHECK.stat().st_mode & 0o111
    assert (REPO / "scripts/image-checks/qt-fonts.qml").is_file()
    assert 'scripts/check-image-qt-fonts.sh "localhost/${IMAGE_REF}"' in BUILD_FINAL
    check = BUILD_FINAL.index("check-image-qt-fonts.sh")
    assert BUILD_FINAL.index("just export") < check < BUILD_FINAL.index("name: Stage unsigned image in GHCR")
