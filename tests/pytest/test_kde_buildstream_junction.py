"""The kde-buildstream junction must stay pinned, aliased and deliberate.

``elements/kde-buildstream.bst`` pins the official KDE BuildStream project
(tuna-os/tromso#521, docs/UPSTREAM-ALIGNMENT.md). Only the elements in
``ALLOWED_USERS`` may reference it, because every new reference changes what
the image ships.

A step that needs another user must update ``ALLOWED_USERS`` below in the same
pull request, with CI green and a boot proof. That keeps "referenced a
junction" from silently becoming "changed the published image".

Pure source inspection: no BuildStream, no network, stdlib only.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ELEMENTS = REPO / "elements"
JUNCTION = ELEMENTS / "kde-buildstream.bst"
WORKFLOW = REPO / ".github" / "workflows" / "track-bst-sources.yml"
TRACKER = REPO / ".github" / "workflows" / "track-junctions.yml"
MAINTAINING = REPO / "docs" / "MAINTAINING.md"

# Elements (relative to elements/) that may reference the junction. Step 10
# (tuna-os/tromso#533) switched the Qt-free leaf components (groups 1 to 3).
# They are referenced from kde/deps.bst, from a small local element that adds
# Tromsø's own files, links or integration commands, or from a local element
# that needs the component (group 3: openvpn, python-pyudev, fprintd).
ALLOWED_USERS = frozenset(
    {
        "kde/deps.bst",
        "kde-linux-deps/NetworkManager-openvpn.bst",
        "kde-linux-deps/btrfsmaintenance.bst",
        "kde-linux-deps/jxrlib.bst",
        "kde-linux-deps/kmscon.bst",
        "kde-linux-deps/openrazer-daemon.bst",
        "kde-linux-deps/zsh.bst",
        "tromso/hardware-enablement.bst",
    }
)

REFERENCE = re.compile(r"\bkde-buildstream\.bst\b")


def _text(path):
    return path.read_text(encoding="utf-8")


def test_junction_is_pinned_to_a_commit():
    text = _text(JUNCTION)
    assert re.search(r"^kind:\s*junction\s*$", text, re.MULTILINE)
    refs = re.findall(r"^\s*ref:\s*(\S+)\s*$", text, re.MULTILINE)
    assert len(refs) == 1, f"expected exactly one ref, found {refs}"
    assert re.fullmatch(r"[0-9a-f]{40}", refs[0]), (
        "kde-buildstream has no tags; pin a full commit id, not a branch"
    )


def test_junction_url_is_aliased_to_the_official_project():
    urls = re.findall(r"^\s*url:\s*(\S+)\s*$", _text(JUNCTION), re.MULTILINE)
    assert urls == ["kde_packaging:kde-buildstream.git"], urls
    assert re.search(
        r"^  kde_packaging: https://invent\.kde\.org/packaging/$",
        _text(REPO / "include" / "aliases.yml"),
        re.MULTILINE,
    )


def test_junction_has_a_mirror():
    # Every graph load fetches the junction, and invent.kde.org answers some
    # CI runners with HTTP 403.
    assert re.search(
        r"^mirrors:\n(?:[- ].*\n)*    kde_packaging:\n    - https://github\.com/KDE/$",
        _text(REPO / "project.conf"),
        re.MULTILINE,
    ), "project.conf must declare KDE's GitHub mirror for kde_packaging"


def test_only_allowed_elements_use_the_junction():
    users = set()
    for path in ELEMENTS.rglob("*.bst"):
        if path == JUNCTION:
            continue
        # Comments may name the junction; only YAML content counts.
        body = "\n".join(
            line.split(" #", 1)[0]
            for line in _text(path).splitlines()
            if not line.lstrip().startswith("#")
        )
        if REFERENCE.search(body):
            users.add(path.relative_to(ELEMENTS).as_posix())
    unexpected = users - ALLOWED_USERS
    assert not unexpected, (
        "These elements use kde-buildstream.bst. That changes the published "
        "image: update ALLOWED_USERS in the same pull request, with a full "
        f"build and a boot proof (tuna-os/tromso#521): {sorted(unexpected)}"
    )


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
