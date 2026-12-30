"""Exported-image checks have one owner each, and `just verify-image` runs them.

scripts/check-image-invariants.sh holds the kwin_wayland capability and the
leaked-whiteout checks that build-final.yml used to hold inline, the check for
the procps tools (#754) and the call of the initramfs signer check (#789). The
tests run the script against stub podman, getcap, find and python3 commands; no
image and no root are needed.
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts/check-image-invariants.sh"
JUSTFILE = (REPO / "Justfile").read_text()


def _stub(bindir, name, body):
    path = bindir / name
    path.write_text("#!/usr/bin/env bash\n" + body)
    path.chmod(0o755)


@pytest.fixture
def run(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    mnt = tmp_path / "mnt"
    mnt.mkdir()
    log = tmp_path / "podman.log"
    _stub(bindir, "podman",
          f'echo "$*" >> "{log}"\n'
          f'[ "$1 $2" = "image mount" ] && echo "{mnt}"\n'
          "exit 0\n")

    def _run(caps, devices=(), tools=("ps", "pgrep"), signers=0):
        usr_bin = mnt / "usr/bin"
        usr_bin.mkdir(parents=True)
        for tool in tools:
            _stub(usr_bin, tool, "")
        _stub(bindir, "getcap", f"printf '%s' '{caps}'\n")
        listing = "".join(f"{mnt}{d}\\n" for d in devices)
        _stub(bindir, "find", f"printf '{listing}'\n")
        _stub(bindir, "python3",
              f'echo "$*" > "{tmp_path}/python3.log"\nexit {signers}\n')
        env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}"}
        result = subprocess.run(
            ["bash", str(SCRIPT), "localhost/tromso:latest"],
            env=env, capture_output=True, text=True, check=False)
        return result, log.read_text()

    return _run


def test_script_is_executable():
    assert SCRIPT.stat().st_mode & 0o111


def test_passes_with_cap_and_no_device(run):
    result, podman = run("/x/usr/bin/kwin_wayland cap_sys_nice=ep")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "image umount localhost/tromso:latest" in podman


@pytest.mark.parametrize("status", [0, 1])
def test_checks_initramfs_signers_of_the_mounted_image(run, tmp_path, status):
    result, podman = run("/x/usr/bin/kwin_wayland cap_sys_nice=ep",
                         signers=status)
    assert result.returncode == status, result.stdout + result.stderr
    assert (tmp_path / "python3.log").read_text().split() == [
        str(SCRIPT.with_name("check-initramfs-signers.py")),
        str(tmp_path / "mnt")]
    assert "image umount localhost/tromso:latest" in podman


def test_fails_without_cap_sys_nice(run):
    result, podman = run("")
    assert result.returncode == 1
    assert "lacks cap_sys_nice" in result.stdout
    assert "image umount localhost/tromso:latest" in podman


def test_fails_on_leaked_whiteout(run):
    result, podman = run("/x/usr/bin/kwin_wayland cap_sys_nice=ep",
                         devices=["/usr/share/foo", "/etc/bar"])
    assert result.returncode == 1
    assert "/usr/share/foo" in result.stdout
    assert "2 leaked overlay whiteouts" in result.stdout
    assert "image umount localhost/tromso:latest" in podman


@pytest.mark.parametrize("present, missing", [
    (("pgrep",), ("ps",)),
    (("ps",), ("pgrep",)),
    ((), ("ps", "pgrep")),
])
def test_fails_without_procps_tools(run, present, missing):
    result, podman = run("/x/usr/bin/kwin_wayland cap_sys_nice=ep",
                         tools=present)
    assert result.returncode == 1
    errors = [line for line in result.stdout.splitlines()
              if line.startswith("::error::")]
    assert errors == [
        f"::error::/usr/bin/{tool} is missing from the exported image"
        for tool in missing]
    assert "image umount localhost/tromso:latest" in podman


def test_image_depends_on_procps():
    deps = (REPO / "elements/kde/deps.bst").read_text().splitlines()
    assert "- freedesktop-sdk.bst:components/procps.bst" in deps


def _recipe(name):
    match = re.search(rf"^{name}:\n((?:    .*\n|\n)+)", JUSTFILE, re.MULTILINE)
    assert match, name
    return match[1]


def test_verify_image_runs_every_check_in_ci_order():
    body = _recipe("verify-image")
    steps = ["just lint", "scripts/check-image-invariants.sh",
             "scripts/check-image-qt-fonts.sh", "scripts/check-layer-tar-eof.py"]
    positions = [body.index(step) for step in steps]
    assert positions == sorted(positions)
