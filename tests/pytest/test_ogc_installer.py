"""Installer entry, ISO and e2e cells of the OGC variant (docs/OGC.md, #763).

The embed and install scripts run with a fake podman and a fake SSH client: no
container runtime, no VM and no network. The two scripts need jq.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github/workflows"
CATALOG = json.loads((REPO / "tromso/src/etc/bootc-installer/images.json").read_text())
MAIN, OGC = "ghcr.io/tuna-os/tromso:latest", "ghcr.io/tuna-os/tromso-ogc:latest"
CELLS = {
    "plain_install": ("test-plain-install.yml", "plain-e2e"),
    "luks_install": ("test-luks-install.yml", "luks-e2e"),
}


def workflow(name):
    data = yaml.safe_load((WORKFLOWS / name).read_text())
    data["on"] = data.pop(True)  # PyYAML reads `on` as True
    return data


BUILD = workflow("build-tromso-ogc.yml")


def step(job, name):
    (found,) = [s for s in job["steps"] if s.get("name") == name]
    return found


def entry(imgref):
    (found,) = [i for i in CATALOG["images"] if i["imgref"] == imgref]
    return found


# ── the installer catalog ────────────────────────────────────────────────────

def test_the_installer_offers_the_variant_with_an_ext4_root():
    assert CATALOG["default_image"] == MAIN
    assert [i["imgref"] for i in CATALOG["images"]] == [MAIN, OGC]
    main, ogc = entry(MAIN), entry(OGC)
    assert (main["filesystem"], ogc["filesystem"]) == ("btrfs", "ext4")
    assert ogc["composefs"] is True
    assert ogc["name"] != main["name"]
    assert ogc.keys() == main.keys()


# Writes the layout that skopeo makes, with one manifest.
FAKE_PODMAN = r"""#!/bin/bash
set -eu
for arg; do case "$arg" in *:/layout) layout=${arg%:/layout} ;; esac; done
mkdir -p "$layout/blobs/sha256"
put() { d=$(printf %s "$1" | sha256sum | cut -d' ' -f1); printf %s "$1" >"$layout/blobs/sha256/$d"; }
put '{"os":"linux","architecture":"amd64"}'
put "{\"config\":{\"digest\":\"sha256:$d\"}}"
echo "{\"manifests\":[{\"digest\":\"sha256:$d\"}]}" >"$layout/index.json"
"""

# Runs the `cat` commands of the install scripts on a local root.
FAKE_SSHPASS = r"""#!/bin/bash
cmd=${*: -1}
case "$cmd" in "cat /"*) exec cat "$LIVE_ROOT${cmd#cat }" ;; esac
"""


@pytest.fixture
def medium(tmp_path):
    """Embed a payload in a live root; give the root and the stub directory."""
    if not shutil.which("jq"):
        pytest.skip("the scripts need jq")
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    for name, text in (("podman", FAKE_PODMAN), ("sshpass", FAKE_SSHPASS)):
        (stubs / name).write_text(text)
        (stubs / name).chmod(0o755)
    root = tmp_path / "root"
    source = REPO / "tromso/src/etc/bootc-installer"
    for directory in ("bootc-installer", "tuna-installer"):
        (root / "etc" / directory).mkdir(parents=True)
        shutil.copy(source / "images.json", root / "etc" / directory)
    shutil.copy(source / "recipe.json", root / "etc/bootc-installer")
    env = os.environ | {"PATH": f"{stubs}:{os.environ['PATH']}", "LIVE_ROOT": str(root)}

    def run(image):
        subprocess.run(
            ["bash", str(REPO / "scripts/embed-oci-payload.sh"), "archive", image, str(root), "tools"],
            check=True, capture_output=True, text=True, env=env)
        return root, env

    return run


DIGEST = "@sha256:" + "c" * 64


@pytest.mark.parametrize(("payload", "tracks"), [
    (MAIN, MAIN),
    ("ghcr.io/tuna-os/tromso" + DIGEST, MAIN),
    ("localhost/tromso:latest", MAIN),
    # test-signed-update.yml: no catalog entry has this name.
    ("localhost/tromso-signed-update:install", MAIN),
    (OGC, OGC),
    ("ghcr.io/tuna-os/tromso-ogc" + DIGEST, OGC),
    ("localhost/tromso-ogc:latest", OGC),
])
def test_a_medium_offers_only_the_image_that_it_carries(medium, payload, tracks):
    """Fisherman installs from the embedded payload only, so a second choice on
    the medium cannot work. The installed system must track its own image."""
    root, _ = medium(payload)
    expected = entry(tracks) | {"imgref": payload}
    for directory in ("bootc-installer", "tuna-installer"):
        catalog = json.loads((root / "etc" / directory / "images.json").read_text())
        assert catalog["images"] == [expected]
        assert catalog["default_image"] == payload
    receipt = json.loads((root / "etc/bootc-installer/media-input.json").read_text())
    assert (receipt["image"], receipt["targetImgref"]) == (payload, tracks)
    recipe = json.loads((root / "etc/bootc-installer/recipe.json").read_text())
    assert recipe["imgref"] == payload


@pytest.mark.parametrize(("payload", "filesystem"), [
    (MAIN, "btrfs"), ("localhost/tromso-ogc:latest", "ext4"),
])
def test_the_install_tests_use_the_filesystem_of_the_installer(medium, payload, filesystem):
    _, env = medium(payload)
    script = (
        "TARGET=tromso SSH_PORT=2222 MONITOR_LIVE=none FISHER_REPO=\n"
        "source scripts/lib-install-qemu.sh\n"
        "install_qemu_init >/dev/null\n"
        'echo "$FILESYSTEM $INSTALL_IMAGE"\n'
    )
    result = subprocess.run(["bash", "-c", script], cwd=REPO, env=env,
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == [filesystem, payload]


# ── the ISO and the e2e cells ────────────────────────────────────────────────

def test_the_iso_has_the_image_of_this_run():
    source = BUILD["jobs"]["image"]
    names = [s.get("name") for s in source["steps"]]
    # Only an image that passed the policy tests and booted becomes an ISO.
    assert names.index("Run the image policy tests") < names.index("Boot the image")
    assert names.index("Boot the image") < names.index("Save the image") < names.index("Upload the image")
    for name in ("Save the image", "Upload the image"):
        assert "if" not in step(source, name)
    assert "localhost/tromso-ogc:latest" in step(source, "Save the image")["run"]
    upload = step(source, "Upload the image")["with"]

    iso = BUILD["jobs"]["iso"]
    assert iso["needs"] == "image"
    assert step(iso, "Download the image")["with"]["name"] == upload["name"]
    build = step(iso, "Build the debug ISO")["run"]
    assert "echo localhost/tromso-ogc:latest >tromso/payload_ref" in build
    assert "iso-sd-boot tromso" in build
    # The loaded image has its name already, and it is not the stand-in.
    assert "tromso-ogc-test" not in str(iso)
    # The ISO of a run never pulls the published image.
    assert "ghcr.io/tuna-os/tromso-ogc" not in str(iso)


@pytest.mark.parametrize("cell", CELLS)
def test_the_e2e_cells_install_the_iso_of_the_variant(cell):
    callee, test_job = CELLS[cell]
    caller = BUILD["jobs"][cell]
    artifact = step(BUILD["jobs"]["iso"], "Upload the ISO")["with"]
    assert caller["needs"] == "iso"
    assert caller["uses"] == f"$/.github/workflows/{callee}"
    assert caller["with"] == {"iso_artifact": artifact["name"]}
    # A called workflow cannot get more than its caller has.
    assert caller["permissions"] == workflow(callee)["permissions"]

    job = workflow(callee)["jobs"][test_job]
    download = step(job, "Download the ISO")
    assert download["if"] == "inputs.iso_artifact != ''"
    assert download["with"] == {"name": "${{ inputs.iso_artifact }}", "path": "output"}
    assert Path(artifact["path"]).name == "tromso-live.iso"
    assert step(job, "Build debug ISO")["if"] == "inputs.iso_artifact == ''"


@pytest.mark.parametrize("cell", CELLS)
def test_the_cells_of_the_variant_do_not_touch_the_default_cells(cell):
    callee = workflow(CELLS[cell][0])
    assert callee["on"]["workflow_call"]["inputs"]["iso_artifact"]["default"] == ""
    # Without its own group, a run for the variant cancels or delays the
    # required check of the default image on the same ref.
    assert "${{ inputs.iso_artifact }}" in callee["concurrency"]["group"]
    for name in ("test.yml", "promote-stable.yml", "build-tromso-multirunner.yml", "build-iso.yml"):
        text = (WORKFLOWS / name).read_text()
        assert "iso_artifact" not in text and "ogc" not in text.lower(), name
