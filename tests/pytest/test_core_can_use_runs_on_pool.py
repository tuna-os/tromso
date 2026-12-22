"""The optional AWS path of the x86_64 core job, and the cache tags of a branch.

Core is hours long and compile-bound; the chunks are not. Only a person's
dispatch with runner=runs-on moves it (tuna-os/ci decision 0004, wave 2).
"""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github" / "workflows"
BUILD = yaml.safe_load((WORKFLOWS / "build-tromso-multirunner.yml").read_text())
FINAL = yaml.safe_load((WORKFLOWS / "build-final.yml").read_text())


def test_hosted_is_the_default():
    # PyYAML reads the bare `on:` key as boolean True.
    runner = BUILD[True]["workflow_dispatch"]["inputs"]["runner"]
    assert runner["default"] == "hosted"
    assert runner["options"] == ["hosted", "runs-on"]


def test_only_a_dispatch_that_asks_reaches_aws():
    assert BUILD["jobs"]["multirunner"]["with"]["core_runner_label"] == (
        "${{ github.event_name == 'workflow_dispatch' && inputs.runner == 'runs-on' "
        "&& format('runs-on={0}/runner=bst-amd64', github.run_id) || '' }}"
    )
    assert set(BUILD[True]) == {"schedule", "workflow_dispatch"}


def test_nothing_else_in_the_repository_names_a_runs_on_runner():
    users = [p.name for p in WORKFLOWS.glob("*.yml") if "runs-on={0}" in p.read_text() or "runs-on=$" in p.read_text()]
    assert users == ["build-tromso-multirunner.yml"]
    assert (WORKFLOWS / "build-tromso-multirunner.yml").read_text().count("runs-on={0}") == 1


def test_the_machine_is_defined_in_tuna_os_ci_only():
    """A runner of the same name here would silently replace the shared one."""
    assert not (REPO / ".github" / "runs-on.yml").exists()


def test_both_architectures_pass_the_cache_tag():
    for job, source in (("build_final", "multirunner"), ("build_final_aarch64", "multirunner_aarch64")):
        assert BUILD["jobs"][job]["with"]["cache_tag"] == "${{ needs." + source + ".outputs.cache_tag }}"


BASE = "ghcr.io/tuna-os/tromso/cache-tromso"


@pytest.mark.parametrize(
    ("cache_tag", "expected"),
    [
        ("latest", ["core:latest", "chunk0-a:k0", "chunk0-a:latest", "chunk1-b:latest"]),
        (
            "ref-1",
            [
                "core:ref-1", "core:latest",
                "chunk0-a:ref-1-k0", "chunk0-a:ref-1", "chunk0-a:k0", "chunk0-a:latest",
                "chunk1-b:ref-1", "chunk1-b:latest",
            ],
        ),
    ],
)
def test_the_merge_tries_the_tags_in_order(tmp_path, cache_tag, expected):
    """Every restore fails here, so the log shows each tag it would try."""
    step = next(s for s in FINAL["jobs"]["build"]["steps"] if s.get("id") == "merge")
    script = step["run"].replace("${{ github.repository }}", "tuna-os/tromso")
    # The part after the chunks restores build_final's own archive.
    script = script[: script.index("# What build_final itself built last time")]
    (tmp_path / "scripts").mkdir()
    stub = tmp_path / "scripts" / "cas-restore-stream.sh"
    stub.write_text('#!/bin/sh\necho "$1" >> "$RESTORE_LOG"\nexit 1\n')
    stub.chmod(0o755)
    log = tmp_path / "log"
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "RESTORE_LOG": str(log),
        "CACHE_IMAGE": "tromso",
        "CACHE_SUFFIX": "",
        "CACHE_TAG": cache_tag,
        "MATRIX_KEYS": '["chunk0-a", "chunk1-b"]',
        "CACHE_KEYS": '{"chunk0-a": "k0"}',
    }
    subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, env=env, check=True, capture_output=True)
    assert log.read_text().split() == [f"{BASE}-{ref}" for ref in expected]
