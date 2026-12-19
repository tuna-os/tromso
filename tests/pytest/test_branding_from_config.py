"""Tromso takes its brand from tunaos.toml only.

scripts/render-branding.sh renders files/branding/generated/ with tunaOS's
renderer at the commit branding/tunaos.pin names. These tests hold the
checked-in output to that commit, keep brand literals out of the rest of the
repository, and check that the image and the ISO read the generated files.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GENERATED = REPO / "files/branding/generated"


def branding_env() -> dict[str, str]:
    out = subprocess.run(
        ["bash", "-c", f'set -a; . "{GENERATED}/branding.env"; env -0'],
        check=True, capture_output=True, text=True,
    ).stdout
    return dict(item.split("=", 1) for item in out.split("\0") if "=" in item)


def test_no_hand_written_branding():
    result = subprocess.run(["bash", str(REPO / "scripts/check-branding-hardcodes.sh")],
                            check=False, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_hardcode_check_catches_a_literal(tmp_path):
    """The check is not vacuous: a copied accent in an element fails it."""
    if not shutil.which("git"):
        pytest.skip("needs git")
    clone = tmp_path / "repo"
    subprocess.run(["git", "clone", "-q", "--no-hardlinks", str(REPO), str(clone)], check=True)
    # The clone has the committed tree; overlay the working tree's check and output.
    for rel in ("scripts/check-branding-hardcodes.sh", "files/branding/generated/branding.env"):
        (clone / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, clone / rel)
    accent = branding_env()["SIBLING_ACCENT"]
    element = clone / "elements/tromso/hand-written.bst"
    element.write_text(f"# accent {accent}\n")
    subprocess.run(["git", "-C", str(clone), "add", "-A"], check=True)
    result = subprocess.run(["bash", str(clone / "scripts/check-branding-hardcodes.sh")],
                            check=False, capture_output=True, text=True)
    assert result.returncode == 1
    assert "elements/tromso/hand-written.bst" in result.stdout


@pytest.mark.skipif(os.environ.get("TROMSO_OFFLINE") == "1", reason="fetches the pinned tunaOS commit")
def test_generated_branding_matches_the_pinned_config():
    result = subprocess.run(["bash", str(REPO / "scripts/render-branding.sh"), "--check"],
                            check=False, capture_output=True, text=True, timeout=600)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_pin_is_a_full_commit():
    pin = (REPO / "branding/tunaos.pin").read_text()
    assert re.search(r"^TUNAOS_COMMIT=[0-9a-f]{40}$", pin, re.M)
    assert "# renovate: datasource=git-refs" in pin
    renovate = (REPO / "renovate.json").read_text()
    assert "branding/tunaos\\\\.pin" in renovate


def test_the_image_installs_the_generated_files():
    branding = (REPO / "elements/tromso/branding.bst").read_text()
    assert "path: files/branding/generated/rootfs" in branding
    assert "tromso/branding.bst" in (REPO / "elements/tromso/deps.bst").read_text()
    shared = (REPO / "include/branding-os-release.yml").read_text()
    assert "path: files/branding/generated/os-release" in shared
    env = branding_env()
    assert (GENERATED / "rootfs/usr/share" / env["TUNAOS_PROJECT_ID"] / "sibling-branding.env").is_file()


def test_the_iso_reads_the_generated_names():
    build_iso = (REPO / "tromso/src/build-iso.sh").read_text()
    assert "files/branding/generated/branding.env" in build_iso
    assert 'LABEL="${SIBLING_ISO_LABEL}_LIVE"' in build_iso
    live = (REPO / "tromso/src/configure-live.sh").read_text()
    assert "sibling-branding.env" in live
    stage_script = (REPO / "scripts/stage-iso-branding.sh").read_text()
    assert "${SIBLING_LIVE_HOSTNAME" in stage_script
    for name in ("images.json", "recipe.json"):
        text = (REPO / "tromso/src/etc/bootc-installer" / name).read_text()
        assert "@SIBLING_NAME@" in text, name


def test_the_iso_build_stages_the_checkouts_brand(tmp_path):
    """PR builds boot the published payload, which can predate this checkout.

    The live image must take the brand from files/branding/generated/ instead
    of requiring the payload to carry it: configure-live.sh reads exactly one
    /usr/share/*/sibling-branding.env from the image.
    """
    stage = tmp_path / "rootfs"
    subprocess.run(["bash", str(REPO / "scripts/stage-iso-branding.sh"), str(stage)],
                   check=True, capture_output=True, text=True)
    env = branding_env()
    assert (stage / "usr/share" / env["TUNAOS_PROJECT_ID"] / "sibling-branding.env").is_file()
    assert (stage / "usr/share/plymouth/plymouthd.defaults").is_file()
    os_release = (stage / "usr/lib/os-release").read_text()
    assert f'NAME="{env["SIBLING_NAME"]}"' in os_release
    assert 'ID_LIKE=fedora' in os_release  # technical keys follow the branding keys
    assert (stage / "etc/os-release").is_symlink()
    assert (stage / "etc/hostname").read_text().strip() == env["SIBLING_LIVE_HOSTNAME"]

    containerfile = (REPO / "tromso/Containerfile").read_text()
    assert "COPY .iso-branding-rootfs/ /" in containerfile
    justfile = (REPO / "iso.justfile").read_text()
    assert "scripts/stage-iso-branding.sh" in justfile


def test_the_iso_boot_gate_requires_the_branding_verdict():
    workflow = (REPO / ".github/workflows/build-iso.yml").read_text()
    assert "TUNAOS_BRANDING_OK" in workflow
