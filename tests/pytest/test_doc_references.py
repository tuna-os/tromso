"""Markdown reference gate (tuna-os/tromso#511, approved in #467).

Stale paths in README.md / AGENTS.md / docs drifted from the code once already
(the build-log paths, fixed in #512). This keeps them honest:

* backticked repo-relative paths and relative Markdown links in tracked `*.md`
  files must point at something that exists;
* every `tromso-build.log` path in README.md and AGENTS.md must equal the
  `LOG=` value in just/buildstream.just.

Pure source inspection: no network, stdlib only.
"""

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# Only backticked tokens under these top-level directories are checked.
CHECKED_ROOTS = (
    "elements",
    "just",
    "tests",
    "scripts",
    "docs",
    "files",
    "include",
    "patches",
    "plugins",
    "runbooks",
    "keys",
    ".github",
)

# Paths that are legitimately absent from the checkout: examples, retired
# files, generated or gitignored outputs, or truncated prefixes. Keep this
# list explicit; add an entry with a reason rather than loosening the regex.
ALLOWLIST = {
    # Directory-prefix mentions and examples.
    "elements/components",
    "elements/components/shiboken6.bst",
    "elements/kde-build-meta.bst",
    "elements/kde/qt6/pyside6.bst",
    "elements/kde/qt6/shiboken6.bst",
    "patches/freedesktop-sdk/0012",
    # Vendored gnome-build-meta copies, replaced by the gnome-build-meta
    # junction. docs/UPSTREAM-ALIGNMENT.md records the state before that.
    "elements/sdk",
    "elements/sdk-deps",
    "elements/core-deps/systemd.bst",
    "elements/core/sysprof-app.bst",
    "elements/sdk/webkitgtk-6.0.bst",
    # Generated or gitignored (see docs/adr/0005-fakecap-manifest-is-generated.md).
    "files/fakecap-manifest.tsv",
    "files/fakecap/fakecap-restore.c",
    # Documented as historical / not present in this tree.
    "include/_private/aliases.yml",
    "scripts/ci-build-matrix.py",
    # A path in GNOME/gnome-build-meta, named by the proto-installer
    # provenance record (files/kde-linux-system/live/proto-installer/README.md).
    "files/gnomeos/live/proto-installer",
}

BACKTICKED = re.compile(r"`([^`\s]+)`")
PATH_TOKEN = re.compile(r"[A-Za-z0-9_./-]+")
MD_LINK = re.compile(r"\]\(([^)\s#]+)(?:#[^)\s]*)?\)")
LOG_PATH = re.compile(r"/\S*tromso-build\.log")


def _markdown_files():
    out = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z", "*.md"],
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    return [p for p in out.split("\0") if p]


def _lines(rel):
    return (REPO / rel).read_text(encoding="utf-8").splitlines()


def test_markdown_references_exist():
    """Backticked repo paths and relative links must resolve."""
    problems = []
    for rel in _markdown_files():
        base = (REPO / rel).parent
        for lineno, line in enumerate(_lines(rel), 1):
            for tok in BACKTICKED.findall(line):
                # Drop `:line` / `#anchor` suffixes and trailing punctuation.
                path = re.split(r"[:#]", tok, maxsplit=1)[0].rstrip(".,;)")
                if not PATH_TOKEN.fullmatch(path):
                    continue
                if path.split("/", 1)[0] not in CHECKED_ROOTS or "/" not in path:
                    continue
                if path in ALLOWLIST or path.rstrip("/") in ALLOWLIST:
                    continue
                if not (REPO / path).exists():
                    problems.append(f"{rel}:{lineno}: `{path}` does not exist")
            for link in MD_LINK.findall(line):
                if re.match(r"([a-z][a-z0-9+.-]*:|/)", link, re.I):
                    continue
                if not (base / link).exists():
                    problems.append(f"{rel}:{lineno}: link ({link}) does not exist")
    assert not problems, (
        "Stale Markdown references (fix the doc, or allowlist with a reason "
        "in tests/pytest/test_doc_references.py):\n" + "\n".join(problems)
    )


def test_build_log_paths_match_recipe():
    """README.md/AGENTS.md build-log paths must equal LOG= in buildstream.just."""
    recipe = (REPO / "just" / "buildstream.just").read_text(encoding="utf-8")
    logs = set(re.findall(r"^\s*LOG=(\S*tromso-build\.log)\s*$", recipe, re.M))
    assert len(logs) == 1, f"expected one LOG= build-log value, found {sorted(logs)}"
    (expected,) = logs

    problems = []
    for rel in ("README.md", "AGENTS.md"):
        for lineno, line in enumerate(_lines(rel), 1):
            for found in LOG_PATH.findall(line):
                found = found.rstrip(".,;:)`")
                if found != expected:
                    problems.append(
                        f"{rel}:{lineno}: build log path {found} != "
                        f"{expected} (LOG= in just/buildstream.just)"
                    )
    assert not problems, "\n".join(problems)


KDE_GUIDE = "docs/kde-desktop-for-templates.md"
KDE_GUIDE_MUST_NAME = (
    "elements/tromso/deps.bst",
    "elements/tromso/system-config.bst",
    "elements/kde/org.kde.plasma.desktop.bst",
    "elements/oci/tromso.bst",
    "iso.justfile",
    "scripts/embed-oci-payload.sh",
)


def test_kde_template_guide_is_linked_and_names_key_files():
    """tuna-os/tromso#666: the KDE guide for template authors must exist, be
    reachable from docs/ARCHITECTURE.md, and name the files it summarises
    (existence of each named path is checked by the reference gate above)."""
    guide = REPO / KDE_GUIDE
    assert guide.is_file(), f"{KDE_GUIDE} is missing"
    text = guide.read_text(encoding="utf-8")
    missing = [p for p in KDE_GUIDE_MUST_NAME if f"`{p}`" not in text]
    assert not missing, f"{KDE_GUIDE} does not name: {missing}"
    architecture = (REPO / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    assert "kde-desktop-for-templates.md" in architecture


# What a working login and session need beyond the SDDM units, as the
# reviewer of the guide found it missing (tuna-os/tromso#666, PR #781).
KDE_GUIDE_MUST_MENTION = (
    # NetworkManager arrives through plasma-nm and is enabled by system-config.
    "elements/kde/plasma/plasma-nm.bst",
    "NetworkManager.service",
    # Session pieces that system-config.bst ships next to SDDM.
    "sysusers.d",
    "messagebus",
    "/usr/lib/pam.d/other",
    "/etc/pam.d/kde",
    "unix_chkpwd",
    "/etc/ld.so.conf",
    "kde-settings.sh",
    "kdeglobals",
    # The software-rendering drop-in is unconditional and enables debug logging.
    "sddm.service.d/debug.conf",
    "QT_LOGGING_RULES",
    # Boot pieces the image keeps.
    "elements/oci/initramfs.bst",
    "elements/kde-linux-system/replace-signed-systemd-boot.bst",
    "elements/kde-linux-system/import-deployment-pub-key.bst",
    "elements/kde-linux-system/initramfs/signed-modules.bst",
)


def test_kde_template_guide_matches_system_config_and_image():
    """The guide is what a template author copies from, so what it says about
    system-config.bst and the image must match the tree."""
    text = (REPO / KDE_GUIDE).read_text(encoding="utf-8")
    missing = [m for m in KDE_GUIDE_MUST_MENTION if m not in text]
    assert not missing, f"{KDE_GUIDE} does not mention: {missing}"

    # Each item the guide attributes to system-config.bst is in that element.
    system_config = (REPO / "elements/tromso/system-config.bst").read_text(
        encoding="utf-8"
    )
    for item in (
        "sddm.service.d/debug.conf",
        "QT_LOGGING_RULES",
        "/etc/ld.so.conf",
        "NetworkManager.service",
        "unix_chkpwd",
        "kde-settings.sh",
        "/pam.d/kde",
    ):
        assert item in system_config, f"system-config.bst no longer has {item}"

    # NetworkManager is not listed in elements/kde/deps.bst (core-deps brings
    # it in through plasma-nm), so the guide must not say that file lists it.
    kde_deps = (REPO / "elements/kde/deps.bst").read_text(encoding="utf-8")
    assert "components/networkmanager.bst" not in kde_deps
    assert "NetworkManager (all listed" not in text

    # Sunshine is packaged but no element depends on it, so the guide must not
    # list it as something the image carries.
    sunshine_users = [
        p.relative_to(REPO).as_posix()
        for p in (REPO / "elements").rglob("*.bst")
        if p.name != "sunshine.bst"
        and "tromso/sunshine.bst" in p.read_text(encoding="utf-8")
    ]
    if not sunshine_users:
        assert "sunshine" not in text.lower(), "guide names unused Sunshine"

    # The boot elements: the guide must say what each really does.
    stack = (REPO / "elements/oci/kde-linux/stack.bst").read_text(encoding="utf-8")
    boot_dir = REPO / "elements/kde-linux-system"
    for name in (
        "replace-signed-systemd-boot.bst",
        "reload-sysext.bst",
        "systemd-pcrlock-workaround.bst",
        "initramfs/signed-modules.bst",
    ):
        assert name in stack, f"oci/kde-linux/stack.bst no longer depends on {name}"
        assert f"kde-linux-system/{name}" in text, f"guide does not name {name}"

    # reload-sysext is also an initramfs dependency, so the guide must say
    # that dropping it means editing both files.
    initramfs_deps = (REPO / "elements/oci/initramfs/deps.bst").read_text(
        encoding="utf-8"
    )
    assert "kde-linux-system/reload-sysext.bst" in initramfs_deps
    assert "elements/oci/initramfs/deps.bst" in text.split("## 4.", 1)[1]
    assert "from both" in text
    assert "kde-linux-system/initramfs/signed-modules.bst" in initramfs_deps

    # Qt 6 comes from the junction, but elements/kde/qt6/ still holds a module
    # that the KDE stacks use, so the guide must not say the directory is unused.
    qt6_local = sorted(p.name for p in (REPO / "elements/kde/qt6").glob("*.bst"))
    assert qt6_local == ["qt6-qtspeech.bst"], f"elements/kde/qt6 changed: {qt6_local}"
    assert "elements/kde/qt6/qt6-qtspeech.bst" in text
    assert "not from `elements/kde/qt6/`" not in text

    # replace-signed-systemd-boot installs bootctl, so it is in the keep list.
    assert "bootctl" in (boot_dir / "replace-signed-systemd-boot.bst").read_text(
        encoding="utf-8"
    )
    leave_out = text.split("## 4.", 1)[1].split("## 5.", 1)[0]
    keep, _, stubs = leave_out.partition("disabled stubs")
    assert "replace-signed-systemd-boot.bst" in keep, "bootctl element not kept"
    assert "bootctl" in keep
    assert "optional for a" not in leave_out

    # The stubs add nothing, so the guide lists them as disabled, not active.
    for name in (
        "import-deployment-pub-key.bst",
        "public-keys.bst",
        "fwupd-efi-signed.bst",
    ):
        stub = (boot_dir / name).read_text(encoding="utf-8")
        assert "depends:" not in stub and "config:" not in stub, f"{name} is no stub"
        assert "disabled" in stub
        assert name in stubs, f"guide does not list {name} as a disabled stub"
        assert name not in keep, f"guide keeps disabled stub {name}"
    assert "in the Tromso image today" not in text
    assert "signed-boot pieces" not in text
