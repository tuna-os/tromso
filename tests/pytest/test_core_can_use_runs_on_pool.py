"""The x86_64 build on one AWS machine, and the cache tags of a branch.

One machine replaces the plan, core and chunk jobs: tuna-os/ci
docs/buildstream-cache-aws.md. AWS never runs a pull request (decision 0004).
"""

import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github" / "workflows"
BUILD = yaml.safe_load((WORKFLOWS / "build-tromso-multirunner.yml").read_text())
FINAL = yaml.safe_load((WORKFLOWS / "build-final.yml").read_text())


def _value(expression, event, runner, variable, boot_proof=False):
    """Evaluate one of the two GitHub expressions with Python's `and`/`or`."""
    code = re.fullmatch(r"\$\{\{(.*)\}\}", expression.strip(), re.S)[1]
    for name, value in {
        "github.event_name": event, "inputs.runner": runner,
        "vars.BST_RUNNER": variable, "github.run_id": "7", "inputs.boot_proof": boot_proof,
        "inputs.push_image": True,
    }.items():
        code = code.replace(name, repr(value))
    code = code.replace("&&", " and ").replace("||", " or ").replace("!(", " not (")
    code = re.sub(r"!(?!=)", " not ", code).replace("false", "False")
    return eval(" ".join(code.split()), {"__builtins__": {}, "format": str.format})  # noqa: S307 - our own workflow text


@pytest.mark.parametrize(
    ("event", "runner", "variable", "aws"),
    [
        ("schedule", "", "", False),
        ("schedule", "", "runs-on", True),
        ("workflow_dispatch", "default", "", False),
        ("workflow_dispatch", "default", "runs-on", True),
        ("workflow_dispatch", "hosted", "runs-on", False),
        ("workflow_dispatch", "runs-on", "", True),
    ],
)
def test_either_one_machine_or_the_build_jobs(event, runner, variable, aws):
    jobs = BUILD["jobs"]
    label = _value(jobs["build_final"]["with"]["one_machine_runner"], event, runner, variable)
    assert label == ("runs-on=7/runner=bst-amd64" if aws else "")
    assert _value(jobs["multirunner"]["if"], event, runner, variable) is (not aws)


@pytest.mark.parametrize("runner", ["default", "hosted", "runs-on"])
def test_the_boot_proof_gets_kvm_and_publishes_nothing(runner):
    jobs = BUILD["jobs"]
    given = jobs["build_final"]["with"]
    args = ("workflow_dispatch", runner, "")
    assert _value(given["one_machine_runner"], *args, True) == "runs-on=7/runner=bst-amd64/family=m8i/nested-virt"
    assert _value(jobs["multirunner"]["if"], *args, True) is False
    assert _value(given["push_image"], *args, True) is False
    assert _value(given["push_image"], *args) is True
    assert BUILD[True]["workflow_dispatch"]["inputs"]["boot_proof"]["default"] is False
    names = [s.get("name", "") for s in FINAL["jobs"]["build"]["steps"]]
    order = ["Check KVM for the boot proof", "Build Final Target", "Export OCI image",
             "Boot proof (live ISO, plain and LUKS install)", "Upload build logs"]
    assert [names.index(n) for n in order] == sorted(names.index(n) for n in order)


def test_no_event_that_runs_a_pull_request():
    # PyYAML reads the bare `on:` key as boolean True.
    assert set(BUILD[True]) == {"schedule", "workflow_dispatch"}
    runner = BUILD[True]["workflow_dispatch"]["inputs"]["runner"]
    assert runner["default"] == "default"
    assert runner["options"] == ["default", "hosted", "runs-on"]


def test_only_the_build_job_moves_and_it_never_restores_the_archives():
    build = FINAL["jobs"]["build"]
    assert build["runs-on"] == "${{ inputs.one_machine_runner || inputs.runner }}"
    assert FINAL["jobs"]["publish"]["runs-on"] == "${{ inputs.runner }}"
    merge = next(s for s in build["steps"] if s.get("id") == "merge")
    assert merge["if"].startswith("inputs.one_machine_runner == '' && ")
    names = [s.get("name", "") for s in build["steps"]]
    # The image version is part of the elements' keys, and it changes a file of
    # the source cache's key.
    order = ["Restore the junction sources", "Generate image version", "Pull every element GHCR has",
             "Save the junction sources", "Build Final Target",
             "Finish the element push of the large machine", "Check out the artifact and free the CAS"]
    assert [names.index(n) for n in order] == sorted(names.index(n) for n in order)


def test_the_script_pulls_the_graph_and_pushes_until_the_end(tmp_path):
    """Stub `just` and element_cache.py; the script itself is real."""
    script = REPO / "scripts" / "one-machine-build.sh"
    commit = re.search(r"^BST_CI_COMMIT=(\w+)", (REPO / "scripts/cas-restore-stream.sh").read_text(), re.M)[1]
    tools = tmp_path / ".cache/bst-ci" / f"restore-{commit}" / "scripts"
    tools.mkdir(parents=True)
    (tools / "element_cache.py").write_text(
        "import sys, os, time\n"
        "a = sys.argv\n"
        "print(' '.join(a[1:]), file=open(os.environ['CALLS'], 'a'))\n"
        "if a[1] == 'ref': print('ghcr.io/x/bst-cache')\n"
        "if a[1] == 'pull':\n"
        "    if os.environ.get('BROKEN'): sys.exit(1)\n"
        "    open(a[a.index('--missing') + 1], 'w').write('b' * 64 + '\\n')\n"
        "if a[1] == 'watch':\n"
        "    while not os.path.exists(a[a.index('--stop-file') + 1]): time.sleep(0.05)\n"
        "    print('last pass')\n"
    )
    (tmp_path / "bin").mkdir()
    just = tmp_path / "bin" / "just"
    # Fails as often as the file `down` has lines.
    just.write_text(f"#!/bin/sh\nif [ -s $HOME/down ]; then sed -i 1d $HOME/down; exit 1; fi\n"
                    f"echo '[log] noise'\necho 'a.bst={'a' * 64}'\necho 'b.bst={'b' * 64}'\n")
    just.chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path), "RUNNER_TEMP": str(tmp_path), "FINAL_TARGET": "oci/tromso.bst",
           "PATH": f"{tmp_path}/bin:{os.environ['PATH']}", "CALLS": str(tmp_path / "calls"),
           "IMAGE_NAME": "tromso", "GITHUB_REPOSITORY": "tuna-os/tromso"}
    env.pop("GITHUB_STEP_SUMMARY", None)

    def run(step, **more):
        return subprocess.run([script, step], env={**env, **more}, check=True, capture_output=True, text=True).stdout

    assert "2 elements, 1 not in GHCR" in run("pull")
    assert (tmp_path / "plan-keys.txt").read_text().splitlines() == [f"a.bst={'a' * 64}", f"b.bst={'b' * 64}"]
    run("watch")
    assert "last pass" in run("finish")
    calls = (tmp_path / "calls").read_text()
    # Only elements built here are pushed: no --own-keys with the whole graph.
    assert "watch" in calls and "--own-keys" not in calls
    # A junction server that is down for a moment is tried again.
    (tmp_path / "down").write_text("x\n" * 2)
    assert "2 elements, 1 not in GHCR" in run("pull", RETRY_WAITS="0 0")
    (tmp_path / "down").write_text("x\n" * 3)
    with pytest.raises(subprocess.CalledProcessError):
        run("pull", RETRY_WAITS="0 0")
    # An unreadable cache costs time, not the build.
    assert "2 elements, 2 not in GHCR" in run("pull", BROKEN="1")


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
