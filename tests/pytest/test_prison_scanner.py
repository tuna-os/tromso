"""prison without ZXing (nightly run 47242483323).

prison master gained a WITH_MULTIMEDIA option, ON by default, that installs
the KF6PrisonScanner CMake export. The scanner targets are only created when
ZXing is also found (src/CMakeLists.txt), so with -DWITH_ZXING=OFF and
WITH_MULTIMEDIA left ON, CMake fails with:

  INSTALL(EXPORT) given unknown export "KF6PrisonScannerTargets"

Tromso builds prison without ZXing, so it must turn the scanner off too.

Pure source inspection: stdlib only.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PRISON = (REPO / "elements/kde/frameworks/prison.bst").read_text()


def _cmake_flags():
    match = re.search(r"^\s*cmake-local:\s*(.+)$", PRISON, re.MULTILINE)
    assert match, "prison.bst has no cmake-local flags"
    return match.group(1).split()


def test_scanner_is_off_when_zxing_is_off():
    flags = _cmake_flags()
    if "-DWITH_ZXING=OFF" in flags:
        assert "-DWITH_MULTIMEDIA=OFF" in flags


def test_no_multimedia_build_dependency_without_the_scanner():
    if "-DWITH_MULTIMEDIA=OFF" in _cmake_flags():
        # Any provider: a local element or kde-buildstream.bst:qt/.
        assert "qtmultimedia.bst" not in PRISON
