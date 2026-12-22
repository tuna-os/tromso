"""scripts/boot-proof.sh with stubs: it must not pass for the wrong reason."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "boot-proof.sh"
READY = "TROMSO_LIVE_READY\n"
BRAND = "TUNAOS_BRANDING_OK\n"


def _run(tmp_path, image="localhost/tromso:latest", live=READY + BRAND, installed=BRAND, fail="", present=True):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (tmp_path / "tromso").mkdir()
    logs = tmp_path / "tmp"
    logs.mkdir()
    (logs / "tromso-qemu-plain-live-serial.log").write_text(live)
    (logs / "tromso-qemu-plain-installed-serial.log").write_text(installed)
    stubs = {
        "sudo": 'exec "$@"',
        "podman": f"exit {0 if present else 1}",
        "sleep": "",
        # The recipes call `just` again without output_dir, so the install tests
        # find the ISO only in its default, output/.
        "just": 'echo "$@" >> "$CALLS"\n'
        'case "$*" in *"$FAIL"*) [ -z "$FAIL" ] || exit 1;; esac\n'
        'case "$*" in *iso-sd-boot*) echo iso > "$BOOT_PROOF_ISO_DIR/tromso-live.iso";; '
        "*) [ -s output/tromso-live.iso ];; esac",
    }
    for name, body in stubs.items():
        (bin_dir / name).write_text(f"#!/bin/sh\n{body}\n")
        (bin_dir / name).chmod(0o755)
    env = {
        **os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "CALLS": str(tmp_path / "calls"), "FAIL": fail,
        "BOOT_PROOF_TMP": str(logs), "BOOT_PROOF_ISO_DIR": str(tmp_path / "iso"),
        "XDG_RUNTIME_DIR": str(tmp_path / "run"), "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
    }
    result = subprocess.run([SCRIPT, "run", image], cwd=tmp_path, env=env, capture_output=True, text=True, check=False)
    calls = tmp_path / "calls"
    return result, calls.read_text() if calls.exists() else ""


def test_all_tests_run_on_the_local_image(tmp_path):
    result, calls = _run(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (tmp_path / "tromso/payload_ref").read_text() == "localhost/tromso:latest\n"
    for recipe in ("debug=1", "iso-sd-boot tromso", "plain-test-qemu tromso", "luks-test-qemu tromso"):
        assert recipe in calls
    assert (tmp_path / "summary").read_text().count("✅") == 4
    assert (tmp_path / "logs/boot-proof/tromso-qemu-plain-live-serial.log").exists()


@pytest.mark.parametrize("recipe", ["plain-test-qemu", "luks-test-qemu"])
def test_one_failed_install_fails_the_proof_but_not_the_other_test(tmp_path, recipe):
    result, calls = _run(tmp_path, fail=recipe)
    assert result.returncode == 1
    assert "plain-test-qemu" in calls and "luks-test-qemu" in calls
    assert (tmp_path / "summary").read_text().count("❌") == 1


@pytest.mark.parametrize(
    "broken",
    [{"live": BRAND}, {"live": READY}, {"live": READY + "TUNAOS_BRANDING_FAIL\n"}, {"installed": ""}],
)
def test_a_missing_marker_fails_the_proof(tmp_path, broken):
    assert _run(tmp_path, **broken)[0].returncode == 1


def test_a_failed_iso_build_stops_the_proof(tmp_path):
    result, calls = _run(tmp_path, fail="iso-sd-boot")
    assert result.returncode != 0
    assert "test-qemu" not in calls


@pytest.mark.parametrize("wrong", [{"image": "ghcr.io/tuna-os/tromso:latest"}, {"present": False}])
def test_never_a_published_image(tmp_path, wrong):
    result, calls = _run(tmp_path, **wrong)
    assert result.returncode != 0
    assert calls == ""
