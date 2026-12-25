"""The pull-request VM test of the shipped update policy (tuna-os/tromso#659).

The script runs here with stub tools and a stub guest; CI runs it in QEMU.
"""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github" / "workflows"
WORKFLOW = WORKFLOWS / "test-update-policy.yml"
SCRIPT = REPO / "scripts" / "update-policy-test.sh"
TRIGGERS = [
    "elements/tromso/containers-config.bst",
    "elements/tromso/containers-signing-key.bst",
    "cosign.pub",
    "scripts/update-policy-test.sh",
    "scripts/stage-container-policy.py",
    "scripts/signed-update-ssh-credentials.sh",
    ".github/workflows/test-update-policy.yml",
]
LATEST = "sha256:" + "1" * 64
REFUSED = "sha256:" + "2" * 64
ACCEPTED = "sha256:" + "3" * 64
# `bootc status` reports the config digest of an image, not its manifest digest.
LATEST_CONFIG = "sha256:" + "4" * 64
ACCEPTED_CONFIG = "sha256:" + "5" * 64
OTHER_CONFIG = "sha256:" + "6" * 64
NO_SIGNATURE = "Source image rejected: A signature was required, but no signature exists"


def test_workflow_is_reusable_and_read_only():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    assert set(workflow[True]) == {"workflow_call", "workflow_dispatch"}
    assert workflow["permissions"] == {"contents": "read"}
    assert "secrets." not in WORKFLOW.read_text()
    (job,) = workflow["jobs"].values()
    assert "permissions" not in job
    assert job["runs-on"] == "ubuntu-24.04"
    assert job["timeout-minutes"]
    assert any("scripts/update-policy-test.sh" in step.get("run", "") for step in job["steps"])
    upload = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/upload-artifact@"))
    assert upload["if"] == "always()"
    assert "serial.log" in upload["with"]["path"]


def test_test_workflow_calls_it_like_the_install_tests():
    jobs = yaml.safe_load((WORKFLOWS / "test.yml").read_text())["jobs"]
    job = jobs["update-policy"]
    assert job["uses"] == "$/.github/workflows/test-update-policy.yml"
    assert job["needs"] == "changes"
    assert job["if"] == "needs.changes.outputs.update-policy == 'true'"
    assert job["permissions"] == {"contents": "read"}
    assert jobs["changes"]["outputs"]["update-policy"] == "${{ steps.classify.outputs.update-policy }}"


def _classify(tmp_path, path, event="pull_request", base="main"):
    steps = yaml.safe_load((WORKFLOWS / "test.yml").read_text())["jobs"]["changes"]["steps"]
    script = next(s for s in steps if s.get("id") == "classify")["run"]
    (tmp_path / "changed").write_text(path + "\n")
    output = tmp_path / "output"
    output.write_text("")
    subprocess.run(
        ["bash", "-c", script],
        check=True,
        capture_output=True,
        env={
            **os.environ, "ALL": "false", "EVENT": event, "BASE_REF": base,
            "RUN_NUMBER": "1", "RR_SIZE": "1", "CHANGED": str(tmp_path / "changed"),
            "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
        },
    )
    return dict(line.split("=", 1) for line in output.read_text().splitlines())["update-policy"]


def test_every_script_the_vm_test_runs_is_a_trigger():
    used = set(re.findall(r"\$SCRIPTS/([\w.-]+)", SCRIPT.read_text()))
    assert used
    assert {f"scripts/{name}" for name in used} <= set(TRIGGERS)


@pytest.mark.parametrize("path", TRIGGERS + [".github/workflows/test.yml"])
def test_policy_inputs_run_the_vm_test(tmp_path, path):
    assert _classify(tmp_path, path) == "true"


def test_other_changes_and_events_skip_the_vm_test(tmp_path):
    assert _classify(tmp_path, "README.md") == "false"
    assert _classify(tmp_path, "cosign.pub", event="push", base="") == "false"


# Stands in for ssh: a guest that keeps the staged digest in a file.
GUEST = r"""#!/bin/bash
while [[ "$1" != root@* ]]; do shift; done
shift
command="$*"
case "$command" in
true) ;;
"bootc status"*)
    staged=null
    [ -f "$STATE/staged" ] && staged="{\"image\":{\"imageDigest\":\"$(cat "$STATE/staged")\"}}"
    echo "{\"status\":{\"booted\":{\"image\":{\"imageDigest\":\"$BOOTED\"}},\"staged\":$staged}}" ;;
"bootc switch"*"$REFUSED")
    echo "$command" >>"$STATE/switches"
    [ -z "$REFUSED_STAGES" ] || echo "$OTHER_CONFIG" >"$STATE/staged"
    echo "$REFUSED_ERROR" >&2; exit "$REFUSED_STATUS" ;;
"bootc switch"*"$ACCEPTED")
    echo "$command" >>"$STATE/switches"
    [ -z "$ACCEPTED_STAGES" ] || echo "$ACCEPTED_STAGES" >"$STATE/staged"
    echo "Queued for next boot" ;;
*) cat >/dev/null ;;
esac
"""


def _run(tmp_path, tags=None, inspect=None, manifest=None, **guest):
    tags = tags if tags is not None else [
        "latest", "nightly-20261202", "nightly-20261224", ACCEPTED.replace(":", "-") + ".sig",
    ]
    digests = {"latest": LATEST, "nightly-20261202": REFUSED, "nightly-20261224": ACCEPTED}
    digests.update(inspect or {})
    cases = "\n".join(f'*":{tag}") echo {digest} ;;' for tag, digest in digests.items())
    manifest = manifest or json.dumps({"config": {"digest": ACCEPTED_CONFIG}})
    stubs = {
        "skopeo": f"""#!/bin/bash
case "$1" in
list-tags) echo '{json.dumps({"Tags": tags})}' ;;
inspect) case "${{*: -1}}" in
*"@{ACCEPTED}") [ "$2" = --raw ] && echo '{manifest}' ;;
{cases}
esac ;;
esac
""",
        "podman": "#!/bin/bash\nexit 0\n",
        "ssh-keygen": '#!/bin/bash\necho "ssh-ed25519 AAAA test" >"${*: -1}.pub"\n',
        "qemu-system-x86_64": "#!/bin/bash\nexec sleep 60\n",
        "ssh": GUEST,
    }
    bin_dir, state, ovmf = tmp_path / "bin", tmp_path / "state", tmp_path / "ovmf"
    for directory in (bin_dir, state, ovmf):
        directory.mkdir()
    for name, text in stubs.items():
        (bin_dir / name).write_text(text)
        (bin_dir / name).chmod(0o755)
    (ovmf / "OVMF_CODE_4M.fd").write_text("")
    (ovmf / "OVMF_VARS_4M.fd").write_text("")
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "BOOT_TEST_DIR": str(tmp_path),
        "OVMF_DIRS": str(ovmf),
        "STATE": str(state),
        "BOOTED": LATEST_CONFIG,
        "REFUSED": REFUSED,
        "ACCEPTED": ACCEPTED,
        "REFUSED_ERROR": NO_SIGNATURE,
        "REFUSED_STATUS": "1",
        "REFUSED_STAGES": "",
        "ACCEPTED_STAGES": ACCEPTED_CONFIG,
        "OTHER_CONFIG": OTHER_CONFIG,
        **guest,
    }
    result = subprocess.run(
        ["bash", str(SCRIPT), str(tmp_path / "out")],
        env=env, capture_output=True, text=True, check=False, timeout=60,
    )
    switches = state / "switches"
    return result, switches.read_text() if switches.exists() else ""


def test_vm_script_passes_when_refused_and_accepted(tmp_path):
    result, switches = _run(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert switches.splitlines() == [
        f"bootc switch ghcr.io/tuna-os/tromso@{REFUSED}",
        f"bootc switch ghcr.io/tuna-os/tromso@{ACCEPTED}",
    ]
    for text in (LATEST, REFUSED, ACCEPTED, NO_SIGNATURE, "Queued for next boot"):
        assert text in result.stdout


@pytest.mark.parametrize(
    "guest, message",
    [
        ({"REFUSED_STATUS": "0"}, "accepted an image without a key signature"),
        ({"REFUSED_ERROR": "no space left on device"}, "not a missing signature"),
        ({"REFUSED_STAGES": "yes"}, "staged a deployment"),
        ({"ACCEPTED_STAGES": ""}, "is not staged"),
        ({"ACCEPTED_STAGES": OTHER_CONFIG}, "is not staged"),
        ({"BOOTED": ACCEPTED_CONFIG}, "booted image"),
        ({"BOOTED": ""}, "no image digest for the booted deployment"),
    ],
)
def test_vm_script_fails_on_a_wrong_guest_result(tmp_path, guest, message):
    result, _ = _run(tmp_path, **guest)
    assert result.returncode != 0
    assert message in result.stderr


@pytest.mark.parametrize(
    "arguments, message",
    [
        ({"tags": ["latest", "nightly-20261224"]}, "nightly-20261202 is missing"),
        ({"tags": ["latest", "nightly-20261202", "nightly-20261224"]}, "has no key signature"),
        (
            {"tags": ["latest", "nightly-20261202", "nightly-20261224",
                      REFUSED.replace(":", "-") + ".sig", ACCEPTED.replace(":", "-") + ".sig"]},
            "has a key signature",
        ),
        ({"inspect": {"latest": ACCEPTED}}, "same digest as :latest"),
        ({"manifest": json.dumps({"manifests": []})}, "has no usable config digest"),
    ],
)
def test_vm_script_stops_before_the_install_on_unexpected_tags(tmp_path, arguments, message):
    result, switches = _run(tmp_path, **arguments)
    assert result.returncode != 0
    assert message in result.stderr
    assert "== install" not in result.stdout
    assert not switches
