"""What the upstream Qt elements put in the image (tuna-os/tromso#534).

The upstream elements in kde-buildstream.bst:qt/ mark their programs as
``devel`` in the split rules, and the image layers exclude ``devel``. They
also name build tools as runtime dependencies, which the image then ships.
The patches in patches/kde-buildstream correct both.

Pure source inspection of the patches: no BuildStream, no network, stdlib only.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PATCHES = REPO / "patches/kde-buildstream"
SPLIT_PATCH = PATCHES / "0003-qtdeclarative-keep-the-qml-program-in-the-image.patch"
DEPS_PATCH = PATCHES / "0005-qt-do-not-ship-cmake-and-llvm-in-the-image.patch"
FONT_CHECK = REPO / "scripts/check-image-qt-fonts.sh"
RUNTIME_LAYER = REPO / "elements/oci/layers/tromso-runtime.bst"


def _hunks(patch):
    """{target file: (lines before, lines after)} of the patch's hunks."""
    files = {}
    for part in re.split(r"^diff --git ", patch.read_text(), flags=re.MULTILINE)[1:]:
        name = re.search(r"^\+\+\+ b/(\S+)$", part, re.MULTILINE).group(1)
        before, after = [], []
        for hunk in re.split(r"^@@.*$", part, flags=re.MULTILINE)[1:]:
            for line in hunk.split("\n-- \n")[0].splitlines():
                if line[:1] in (" ", "-"):
                    before.append(line[1:])
                if line[:1] in (" ", "+"):
                    after.append(line[1:])
        files[name] = (before, after)
    return files


def _matches(globs, path):
    """BuildStream split-rule matching: ``*`` and ``?`` stop at a slash."""
    tokens = {"**": ".*", "*": "[^/]*", "?": "[^/]"}
    for glob in globs:
        parts = re.split(r"(\*\*|\*|\?)", glob.replace("%{prefix}", "/usr"))
        if re.fullmatch("".join(tokens.get(p, re.escape(p)) for p in parts), path):
            return True
    return False


def _devel_globs(lines):
    return re.findall(r"^\s*- '([^']+)'$", "\n".join(lines), re.MULTILINE)


def test_image_keeps_the_qt_program_that_the_font_check_runs():
    # The rule below matters only because the image drops the devel domain.
    assert re.search(r"^\s*- devel$", RUNTIME_LAYER.read_text(), re.MULTILINE)
    program = re.search(r'"\$image" (\S+) /checks/', FONT_CHECK.read_text()).group(1)
    assert program == "qml"

    before, after = _hunks(SPLIT_PATCH)["elements/qt/qtdeclarative.bst"]
    path = f"/usr/bin/{program}"
    assert _matches(_devel_globs(before), path), "the patch is not needed any more"
    assert not _matches(_devel_globs(after), path)
    assert not _matches(_devel_globs(after), "/usr/bin")


def test_qml_developer_tools_stay_out_of_the_image():
    _, after = _hunks(SPLIT_PATCH)["elements/qt/qtdeclarative.bst"]
    globs = _devel_globs(after)
    # Every program that qtdeclarative 6.12.0 installs in bin/, except qml.
    for tool in (
        "qmlcontextpropertydump", "qmldom", "qmleasing", "qmlformat", "qmllint",
        "qmlls", "qmlplugindump", "qmlpreview", "qmlprofiler", "qmlscene",
        "qmltc", "qmltestrunner", "qmltime", "svgtoqml",
    ):
        assert _matches(globs, f"/usr/bin/{tool}"), tool


def _section_of(lines, dependency):
    section = None
    for line in lines:
        if re.fullmatch(r"[a-z-]+:", line):
            section = line[:-1]
        if line == f"- freedesktop-sdk.bst:components/{dependency}.bst":
            return section
    return None


def test_qt_build_tools_are_not_runtime_dependencies():
    hunks = _hunks(DEPS_PATCH)
    for element, tool in (
        ("qtbase", "cmake"), ("qtimageformats", "cmake"), ("qttools", "llvm"),
    ):
        before, after = hunks[f"elements/qt/{element}.bst"]
        assert _section_of(before, tool) == "depends", element
        assert _section_of(after, tool) != "depends", element
