"""Qt must find the image's fonts (tuna-os/tromso#600).

The upstream qt/qtbase.bst (kde-buildstream) had fontconfig, freetype and
harfbuzz in its dependencies but did not force the features. Tromso's
patches/kde-buildstream/0001-qt-Tromso-runtime-layout-and-feature-set.patch
turns QT_FEATURE_fontconfig, QT_FEATURE_system_freetype and
QT_FEATURE_system_harfbuzz on explicitly, so Qt's configure fails instead of
silently disabling them. Without the feature, Qt read fonts only from
QT_QPA_FONTDIR (/usr/lib/fonts), which does not exist, and SDDM drew every
glyph as an empty box. build-final.yml asks Qt in the exported image for its
font families.

Pure source inspection: stdlib only.
"""

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PATCH_DIR = REPO / "patches/kde-buildstream"
QTBASE_PATCH = PATCH_DIR / "0001-qt-Tromso-runtime-layout-and-feature-set.patch"
JUNCTION = (REPO / "elements/kde-buildstream.bst").read_text()
BUILD_FINAL = (REPO / ".github/workflows/build-final.yml").read_text()
CHECK = REPO / "scripts/check-image-qt-fonts.sh"


def test_junction_carries_the_font_feature_patch():
    assert "path: patches/kde-buildstream" in JUNCTION
    patch = QTBASE_PATCH.read_text()
    for component in ("fontconfig", "freetype", "harfbuzz"):
        assert f"QT_FEATURE_system_{component}=ON" in patch or (
            component == "fontconfig" and "QT_FEATURE_fontconfig=ON" in patch
        ), component


def test_build_final_asks_qt_for_fonts():
    assert CHECK.stat().st_mode & 0o111
    assert (REPO / "scripts/image-checks/qt-fonts.qml").is_file()
    assert 'scripts/check-image-qt-fonts.sh "localhost/${IMAGE_REF}"' in BUILD_FINAL
    check = BUILD_FINAL.index("check-image-qt-fonts.sh")
    assert BUILD_FINAL.index("just export") < check < BUILD_FINAL.index("name: Stage unsigned image in GHCR")
