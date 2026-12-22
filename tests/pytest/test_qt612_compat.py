"""KDE elements must carry the fixes that the move to Qt 6.12 needs.

Step 11 of docs/UPSTREAM-ALIGNMENT.md moved Qt to 6.12 (tuna-os/tromso#534).
Three pinned sources use private Qt API that 6.12 changed. The tests for them
keep each fix in place until the pin moves past it. Two elements must not build
their manuals, because the Qt tools do not bring LLVM at run time.
"""

import re
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]


def _element(name):
    return yaml.safe_load((REPO / "elements" / name).read_text())


def _applied_patch(element, path):
    """Return the text of a patch, after checking that the element applies it."""
    applied = [s["path"] for s in _element(element)["sources"] if s["kind"] == "patch"]
    assert path in applied, f"{element} does not apply {path}"
    return (REPO / path).read_text()


def test_gammaray_does_not_link_unexported_qtqml_symbols():
    # QV4::IdentifierHash is no longer exported. GammaRay 3.4.1 is the first
    # release that leaves out its user, QmlContextPropertyAdaptor, on Qt 6.12.
    url = _element("kde/apps/gammaray.bst")["sources"][0]["url"]
    version = re.search(r"gammaray-(\d+)\.(\d+)\.(\d+)\.tar\.gz$", url)
    assert version, url
    assert tuple(map(int, version.groups())) >= (3, 4, 1)


def test_plasma_workspace_uses_the_upstream_input_device_fix():
    # QWaylandDisplay::setLastInputDevice takes a QWaylandSurface* in 6.12.
    element = "kde/plasma/plasma-workspace.bst"
    patch = _applied_patch(
        element, "patches/plasma-workspace/0008-appmenu-compile-with-qt-6.12.patch"
    )
    assert "setLastInputDevice(device, 1, waylandWindow->waylandSurface())" in patch
    # The upstream commit replaces the earlier sed; both would conflict.
    assert "setLastInputDevice" not in str(_element(element).get("config", ""))


def test_libplasma_styles_attached_tooltips_on_qt_612():
    # Qt 6.12 reads the shared tooltip from a renamed engine property.
    patch = _applied_patch(
        "kde/plasma/libplasma.bst",
        "patches/libplasma/0005-style-attached-tooltips-with-qt-6.12.patch",
    )
    assert '"_q_shared_QQuickToolTip"' in patch


@pytest.mark.parametrize(
    ("element", "flag"),
    [
        ("kde/frameworks/kuserfeedback.bst", "-DENABLE_DOCS=OFF"),
        ("kde/apps/gammaray.bst", "-DGAMMARAY_BUILD_DOCS=OFF"),
    ],
)
def test_element_does_not_build_its_manual(element, flag):
    # The manual needs qdoc, and qdoc needs libclang. Patch 0005 of
    # patches/kde-buildstream keeps LLVM out of the runtime dependencies of
    # qttools, so qdoc cannot start in the sandbox of these elements.
    flags = _element(element)["variables"]["cmake-local"]
    assert flag in flags.split()
