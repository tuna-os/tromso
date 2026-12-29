"""The kde-buildstream junction must stay pinned, aliased and deliberate.

``elements/kde-buildstream.bst`` pins the official KDE BuildStream project
(tuna-os/tromso#521, docs/UPSTREAM-ALIGNMENT.md). Each step of the upstream
alignment plan opens the junction to one more element group. Step 10
(tuna-os/tromso#533) switched Qt-free leaf components to
``kde-buildstream.bst:components/``, and step 11 (tuna-os/tromso#534) points Qt
at ``kde-buildstream.bst:qt/``. Only the elements in ``ALLOWED_USERS`` may
reference it, because every new reference changes what the image ships.

A step that needs another user must update ``ALLOWED_USERS`` below in the same
pull request, with CI green and a boot proof. That keeps "referenced a
junction" from silently becoming "changed the published image".

Pure source inspection: no BuildStream, no network.
"""

import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
ELEMENTS = REPO / "elements"
JUNCTION = ELEMENTS / "kde-buildstream.bst"
WORKFLOW = REPO / ".github" / "workflows" / "track-bst-sources.yml"
TRACKER = REPO / ".github" / "workflows" / "track-junctions.yml"
MAINTAINING = REPO / "docs" / "MAINTAINING.md"

# Step 10 (tuna-os/tromso#533) switched the Qt-free leaf components (groups 1
# to 3). They are referenced from kde/deps.bst, from a small local element that
# adds Tromsø's own files, links or integration commands, or from a local
# element that needs the component (group 3: openvpn, python-pyudev, fprintd).
COMPONENT_USERS = frozenset({
    "kde/deps.bst",
    "kde-linux-deps/NetworkManager-openvpn.bst",
    "kde-linux-deps/btrfsmaintenance.bst",
    "kde-linux-deps/jxrlib.bst",
    "kde-linux-deps/kmscon.bst",
    "kde-linux-deps/openrazer-daemon.bst",
    "kde-linux-deps/zsh.bst",
    "tromso/hardware-enablement.bst",
})

# Elements (relative to elements/) that may reference the junction.
#
# Step 11 (tuna-os/tromso#534): the 29 Qt modules come from
# kde-buildstream:qt/. qt6-qtspeech.bst stays local (it needs
# freedesktop-sdk-extra, step 8). Everything else that uses the junction is a
# KDE element whose Qt build-dependency moved to the junction.
ALLOWED_USERS = COMPONENT_USERS | {
    "kde/org.kde.Sdk.bst",
    "kde/qt6/qt6-qtspeech.bst",
} | {
    p.relative_to(ELEMENTS).as_posix()
    for p in (ELEMENTS / "kde").rglob("*.bst")
    if p.parent.name in ("apps", "frameworks", "libs", "plasma")
} | {
    # OGC variant (#719) elements that use the step 11 Qt from the junction.
    "ogc/kcgroups-dmemcg.bst",
    "ogc/plasma-foreground-booster-dmemcg.bst",
    "tromso/kcm_ublue.bst",
    "tromso/krunner-bazaar.bst",
}

REFERENCE = re.compile(r"\bkde-buildstream\.bst\b")
QT_REFERENCE = re.compile(r"kde-buildstream\.bst:qt/([a-z0-9]+)\.bst")
COMPONENTS_REFERENCE = re.compile(r"kde-buildstream\.bst:components/([a-z0-9-]+)\.bst")

# The Qt-free leaf components step 10 (#533) moved to
# kde-buildstream:components/.
UPSTREAM_COMPONENTS = frozenset({
    "acsccid", "android-tools", "appmenu-gtk-module", "btrfsmaintenance",
    "bup", "catdoc", "cpupower", "cups-browsed", "drm-info", "efibootmgr",
    "fastfetch", "fatresize", "fprintd", "gocryptfs", "gutenprint", "inotify-tools", "ipp-usb", "iw",
    "jxrlib", "kmscon", "leptonica", "libopusenc", "libratbag", "lrzip",
    "lshw", "lsof", "lzop", "openexr", "openvpn", "opus-tools", "pam-u2f",
    "powertop", "python-pyudev", "quota-tools", "switcheroo-control", "tesseract", "thermald", "tree",
    "udftools", "ufw", "unrar", "wireguard-tools", "xdg-desktop-portal-gtk",
    "ydotool", "yubikey-manager", "zsh", "zsh-autosuggestions",
    "zsh-completions", "zsh-history-substring-search",
    "zsh-syntax-highlighting",
})

# The Qt modules step 11 moved to kde-buildstream:qt/.
UPSTREAM_QT = frozenset({
    "qt3d", "qt5compat", "qtbase", "qtcharts", "qtconnectivity",
    "qtdeclarative", "qthttpserver", "qtimageformats", "qtlanguageserver",
    "qtlocation", "qtmultimedia", "qtnetworkauth", "qtpositioning",
    "qtquick3d", "qtquick3dphysics", "qtquickeffectmaker", "qtquicktimeline",
    "qtremoteobjects", "qtscxml", "qtsensors", "qtserialport",
    "qtshadertools", "qtsvg", "qttools", "qttranslations",
    "qtvirtualkeyboard", "qtwayland", "qtwebchannel", "qtwebsockets",
})
LOCAL_QT = frozenset({"qt6-qtspeech.bst"})


def _text(path):
    return path.read_text(encoding="utf-8")


def _yaml(path):
    """File text without comments, the same way the old inert test read it."""
    return "\n".join(
        line.split(" #", 1)[0]
        for line in _text(path).splitlines()
        if not line.lstrip().startswith("#")
    )


def test_junction_is_pinned_to_a_commit():
    text = _text(JUNCTION)
    assert re.search(r"^kind:\s*junction\s*$", text, re.MULTILINE)
    refs = re.findall(r"^\s*ref:\s*(\S+)\s*$", text, re.MULTILINE)
    assert len(refs) == 1, f"expected exactly one ref, found {refs}"
    # Do not compare with the current pin: track-junctions.yml changes only the
    # junction file, so its pull requests would fail here.
    assert re.fullmatch(r"[0-9a-f]{40}", refs[0]), (
        "kde-buildstream has no tags; pin a full commit id, not a branch"
    )


def test_junction_url_is_aliased_to_the_official_project():
    urls = re.findall(r"^\s*url:\s*(\S+)\s*$", _text(JUNCTION), re.MULTILINE)
    assert urls == ["kde_packaging:kde-buildstream.git"], urls
    aliases = _text(REPO / "include/aliases.yml")
    assert "\n  kde_packaging: https://invent.kde.org/packaging/\n" in aliases


def test_junction_has_a_mirror():
    # invent.kde.org refuses some CI addresses with a 403. Each job loads this
    # junction, so without a mirror that stops the whole graph. BuildStream
    # reads mirrors only from project.conf and the files that it includes;
    # include/mirrors.yml is not one of them.
    text = _text(REPO / "project.conf")
    # BuildStream rejects a repeated key; yaml.safe_load keeps the last one.
    assert len(re.findall(r"^mirrors:", text, re.MULTILINE)) == 1
    project = yaml.safe_load(text)
    mirrors = list(project.get("mirrors", []))
    for include in project["(@)"]:
        if ":" not in include:
            mirrors += yaml.safe_load(_text(REPO / include)).get("mirrors", [])
    urls = [u for m in mirrors for u in m.get("aliases", {}).get("kde_packaging", [])]
    assert urls == ["https://github.com/KDE/"], urls


def test_junction_overrides_the_nested_freedesktop_sdk():
    text = _yaml(JUNCTION)
    assert "freedesktop-sdk.bst: freedesktop-sdk.bst" in text
    # The upstream queue patches kernel/systemd for KDE Linux's boot chain;
    # the override must not re-add it.
    assert "patches/freedesktop-sdk" not in text


def test_junction_carries_the_tromso_qt_patch_queue():
    assert "path: patches/kde-buildstream" in _yaml(JUNCTION)
    patches = sorted(p.name for p in (REPO / "patches/kde-buildstream").glob("*.patch"))
    assert patches == [
        "0001-qt-Tromso-runtime-layout-and-feature-set.patch",
        "0002-qttools-break-qtdiag-hardlinks-before-the-stripper.patch",
        "0003-qtdeclarative-keep-the-qml-program-in-the-image.patch",
        "0004-project-put-the-qt-libdirs-on-the-loader-path.patch",
        "0005-qt-do-not-ship-cmake-and-llvm-in-the-image.patch",
    ], patches


def test_qt_host_tools_find_libqt6core_in_the_sandbox():
    # Qt is built without rpath; qtdeclarative's qlalr/qtpaths failed with
    # "libQt6Core.so.6: cannot open shared object file" (run 50486656481).
    patch = (REPO / "patches/kde-buildstream/0004-project-put-the-qt-libdirs-on-the-loader-path.patch").read_text()
    assert "+  LD_LIBRARY_PATH: /usr/lib:" in patch


def test_only_allowed_elements_use_the_junction():
    users = set()
    for path in ELEMENTS.rglob("*.bst"):
        if path == JUNCTION:
            continue
        # Comments may name the junction; only YAML content counts.
        if REFERENCE.search(_yaml(path)):
            users.add(path.relative_to(ELEMENTS).as_posix())
    unexpected = users - ALLOWED_USERS
    assert not unexpected, (
        "These elements use kde-buildstream.bst outside the approved step-10/step-11 "
        "scope. Update ALLOWED_USERS in the same pull request, with a full build "
        f"and a boot proof (docs/UPSTREAM-ALIGNMENT.md): {sorted(unexpected)}"
    )
    assert users, "no element uses the junction: step 10/11 must point at it"


def test_only_step_10_elements_use_upstream_components():
    offenders = []
    for path in sorted(ELEMENTS.rglob("*.bst")):
        if path == JUNCTION:
            continue
        rel = path.relative_to(ELEMENTS).as_posix()
        found = set(COMPONENTS_REFERENCE.findall(_yaml(path)))
        if rel in COMPONENT_USERS:
            found -= UPSTREAM_COMPONENTS
        if found:
            offenders.append(f"{rel}: {sorted(found)}")
    assert not offenders, (
        "Only the step 10 (#533) elements in COMPONENT_USERS may use the "
        f"kde-buildstream.bst:components/ in UPSTREAM_COMPONENTS: {offenders}"
    )


def test_qt_modules_come_from_the_junction():
    for module in sorted(UPSTREAM_QT):
        assert not (ELEMENTS / "kde" / "qt6" / f"qt6-{module}.bst").exists(), module
    for local in sorted(LOCAL_QT):
        assert (ELEMENTS / "kde" / "qt6" / local).is_file(), local
    assert "qtspeech" not in UPSTREAM_QT
    # qtspeech must not point at the upstream element until step 8 provides
    # the freedesktop-sdk-extra junction it needs.
    qtspeech = _yaml(ELEMENTS / "kde/qt6/qt6-qtspeech.bst")
    assert "kde-buildstream.bst:qt/qtspeech.bst" not in qtspeech


def test_no_element_uses_unmigrated_upstream_qt_modules():
    """Only the 29 modules in UPSTREAM_QT may be referenced via kde-buildstream:qt/.

    In particular, kde-buildstream.bst:qt/qtspeech.bst depends on
    kde-buildstream's freedesktop-sdk-extra junction, which conflicts with
    gnome-build-meta.bst:freedesktop-sdk-extra.bst until step 8 (#531).
    """
    offenders = []
    for path in sorted(ELEMENTS.rglob("*.bst")):
        if path == JUNCTION:
            continue
        bad = sorted(set(QT_REFERENCE.findall(_yaml(path))) - UPSTREAM_QT)
        if bad:
            offenders.append(f"{path.relative_to(ELEMENTS).as_posix()}: {bad}")
    multirunner = REPO / ".github" / "workflows" / "build-tromso-multirunner.yml"
    bad_workflow = sorted(set(QT_REFERENCE.findall(_yaml(multirunner))) - UPSTREAM_QT)
    if bad_workflow:
        offenders.append(f"{multirunner.relative_to(REPO).as_posix()}: {bad_workflow}")
    assert not offenders, (
        "These files reference kde-buildstream.bst:qt/ modules outside UPSTREAM_QT "
        "(e.g. qt/qtspeech.bst before step 8 adds freedesktop-sdk-extra):\n"
        + "\n".join(offenders)
    )


def test_unused_qt_python_bindings_stay_dropped():
    """#725 dropped PySide6 and Shiboken6: nothing in the image uses them."""
    for name in ("qt6-pyside6.bst", "qt6-shiboken6.bst"):
        assert not (ELEMENTS / "kde" / "qt6" / name).exists(), name
    assert not (REPO / "patches/shiboken6").exists()


def test_project_conf_does_not_load_the_junction():
    conf = "\n".join(
        line
        for line in _text(REPO / "project.conf").splitlines()
        if not line.lstrip().startswith("#")
    )
    assert not REFERENCE.search(conf), (
        "project.conf must not include files or plugins from "
        "kde-buildstream.bst: a global change invalidates every cache key"
    )


def test_source_tracking_does_not_cover_the_junction():
    paths = re.findall(r'^\s*paths:\s*"([^"]+)"\s*$', _text(WORKFLOW), re.MULTILINE)
    assert paths, "no tracking paths found in track-bst-sources.yml"
    for entry in paths:
        for path in entry.split():
            assert path.rstrip("/") not in (
                "elements",
                "elements/kde-buildstream.bst",
            ), (
                "the junction pin moves by hand, with review; automatic "
                "tracking with automerge must not cover it"
            )


def test_junction_overrides_freedesktop_sdk():
    text = _text(JUNCTION)
    assert re.search(
        r"^\s+freedesktop-sdk\.bst:\s*freedesktop-sdk\.bst\s*$", text, re.MULTILINE
    ), "the nested freedesktop-sdk junction must be overridden: one base"


def test_current_files_do_not_name_the_removed_qt_elements():
    """Workflows and living docs must use the junction names, not qt6-<module>.

    Records of an earlier state (UPSTREAM-ALIGNMENT.md, triage and
    investigation documents) may keep the old names, so they are not checked.
    """
    files = sorted((REPO / ".github").rglob("*.yml"))
    files += [REPO / name for name in (
        "AGENTS.md", "README.md", "SPEC.md", "docs/ARCHITECTURE.md",
        "docs/MAINTAINING.md", "docs/OBSERVABILITY.md",
        "docs/ci-and-iso-pipeline.md",
    )]
    old_name = re.compile(rf"\bqt6-({'|'.join(sorted(UPSTREAM_QT))})\b")
    offenders = [
        f"{path.relative_to(REPO)}:{number}: {line.strip()}"
        for path in files
        for number, line in enumerate(path.read_text().splitlines(), 1)
        if old_name.search(line)
    ]
    assert not offenders, "Use kde-buildstream.bst:qt/<module>.bst:\n" + "\n".join(offenders)


def test_no_python_bindings_off_element_depends_on_pyside():
    """Elements built with BUILD_PYTHON_BINDINGS=OFF need no shiboken/pyside."""
    bad = []
    for p in ELEMENTS.rglob("*.bst"):
        text = _text(p)
        if "-DBUILD_PYTHON_BINDINGS=OFF" not in text:
            continue
        if re.search(r"^\s*-\s*kde/qt6/qt6-(shiboken6|pyside6)\.bst\s*$", text, re.MULTILINE):
            bad.append(p.relative_to(ELEMENTS).as_posix())
    assert not bad, bad


def test_a_new_pin_always_asks_for_a_boot_proof():
    """The image takes components from the junction, and pull request CI does
    not build the image. The tracker's pull request text and the maintainer
    guide must both name the run that builds and boots it, with no exception."""
    section = _text(MAINTAINING).split("## Pull requests from the junction tracker", 1)[1]
    section = section.split("\n## ", 1)[0]
    body = _text(TRACKER).split("- name: Create PR", 1)[1]
    for name, text in (("MAINTAINING.md", section), ("track-junctions.yml", body)):
        assert "build-tromso-multirunner.yml" in text, name
        assert "push_image=false" in text and "boot_test=true" in text, name
        assert "junction supplies" not in " ".join(
            text.replace('echo "', "").replace('"', "").split()
        ), f"{name} makes the boot proof conditional"
