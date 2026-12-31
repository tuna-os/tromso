"""The user guidance for the first stable release exists (tuna-os/tromso#801).

Pure source inspection.
"""

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SECTIONS = ("Install", "Update", "Recovery", "Support status", "Known limitations")


def test_user_guide_is_linked_and_has_the_release_sections():
    guide = REPO / "docs" / "user-guide.md"
    assert guide.is_file(), "docs/user-guide.md is missing"
    headings = re.findall(r"^## (.+)$", guide.read_text(encoding="utf-8"), re.M)
    missing = [s for s in SECTIONS if s not in headings]
    assert not missing, f"docs/user-guide.md lacks sections: {missing}"
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "](docs/user-guide.md)" in readme


def _section(name):
    text = (REPO / "docs" / "user-guide.md").read_text(encoding="utf-8")
    body = re.search(rf"^## {name}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    assert body, f"docs/user-guide.md has no {name} section"
    return " ".join(body.group(1).split())


def test_install_lists_what_the_iso_recipes_need():
    install = _section("Install")
    needed = (
        "x86_64 Linux",
        "Podman",
        "Buildah",
        "`just`",
        "`sudo`",
        "`jq`",
        "`mksquashfs`",
        "`mkfs.fat`",
        "`mmd`",
        "`mcopy`",
        "`xorriso`",
        "`qemu-system-x86_64`",
        "`qemu-kvm`",
        "OVMF",
        "KVM",
        "VNC",
    )
    missing = [tool for tool in needed if tool not in install]
    assert not missing, f"the Install section does not name: {missing}"
    # The image is built in root's Podman storage, so the whole recipe needs root.
    assert "sudo just iso-sd-boot tromso" in install


def test_install_says_how_to_see_the_vm_and_that_it_cannot_install():
    install = _section("Install")
    recipes = (REPO / "iso.justfile").read_text(encoding="utf-8")
    display = int(re.search(r"-display vnc=127\.0\.0\.1:(\d+)", recipes).group(1))
    assert f"127.0.0.1:{5900 + display}" in install
    assert "no disk to install to" in install
    assert "](INSTALL.md" in install
    # Recovery must not send the reader to a reinstall that is not documented.
    assert "install again" not in _section("Recovery")


def test_installed_system_keeps_secure_boot_off():
    for name in ("Install", "Known limitations"):
        assert "Secure Boot off on an installed system" in _section(name), name


# The three documents a reader of the first stable release sees. They must give
# one answer on install, update and recovery.
RELEASE_DOCS = ("docs/INSTALL.md", "docs/user-guide.md", "docs/releases/first-stable.md")


def _doc(path):
    return " ".join((REPO / path).read_text(encoding="utf-8").split())


@pytest.mark.parametrize("path", RELEASE_DOCS[1:])
def test_release_docs_link_the_install_guide(path):
    text = _doc(path)
    assert "INSTALL.md" in text
    assert "no documented way" not in text
    assert "no documented procedure" not in text
    assert "bootc switch" in text


@pytest.mark.parametrize("path", RELEASE_DOCS)
def test_release_docs_say_installer_systems_do_not_update_themselves(path):
    # Two facts leave an installer system with no automatic system updates:
    # - bootc's timer and service have ConditionPathExists=/run/ostree-booted
    #   (bootc v1.15.1), which only the ostree backend creates. The installer
    #   uses composefs, so the enabled timer is skipped.
    # - uupd.bst builds /usr/bin/uupd, but no element depends on it, so the uupd
    #   units that the image imports from Bluefin have no program to run.
    recipe = (REPO / "tromso/src/etc/bootc-installer/recipe.json").read_text(encoding="utf-8")
    assert json.loads(recipe)["composeFsBackend"] is True
    graph = "".join(p.read_text(encoding="utf-8") for p in (REPO / "elements").rglob("*.bst"))
    assert "tromso/uupd.bst" not in graph, "uupd is built now: update the documents and this test"
    text = _doc(path)
    assert "gets no automatic system updates" in text
    assert "composefs" in text
    assert "ostree backend" in text
    assert "`sudo bootc upgrade`" in text
    assert "`/run/ostree-booted`" in text
    assert "`bootc-fetch-apply-updates.timer`" in text
    assert "sudo systemctl disable --now bootc-fetch-apply-updates.timer uupd.timer" in text
    assert "updates itself once a day" not in text
    assert "The system may update and restart itself" not in text
    assert "not tested and can restart the machine" not in text
    assert "Untested, and can restart the machine" not in text


@pytest.mark.parametrize("path", RELEASE_DOCS)
def test_release_docs_scope_the_boot_menu_to_the_bootloader(path):
    # The installer's systems boot with systemd-boot. A system moved with
    # `bootc switch` keeps the bootloader it had.
    text = _doc(path)
    assert "systemd-boot" in text
    assert "keeps its own bootloader" in text
    assert "5 seconds" in text
    assert "hold Space" in text
    assert "if one is shown" not in text
