"""The user guidance for the first stable release exists (tuna-os/tromso#801).

Pure source inspection: stdlib only.
"""

import re
from pathlib import Path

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
    assert "no documented way to install" in install
    # Recovery must not send the reader to a reinstall that is not documented.
    assert "install again" not in _section("Recovery")


def test_installed_system_keeps_secure_boot_off():
    for name in ("Install", "Known limitations"):
        assert "Secure Boot off on an installed system" in _section(name), name
