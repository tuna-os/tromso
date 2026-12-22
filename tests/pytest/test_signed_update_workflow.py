"""Contract for the dispatch-only bootc signature policy test (tuna-os/tromso#737)."""

import base64
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "test-signed-update.yml"
VM_TEST = REPO / "scripts" / "signed-update-qemu.sh"
SSH_CREDENTIALS = REPO / "scripts" / "signed-update-ssh-credentials.sh"
STAGE_POLICY = REPO / "scripts" / "stage-container-policy.py"
UNSIGNED = "sha256:" + "a" * 64
SIGNED = "sha256:" + "b" * 64
NO_SIGNATURE = "Source image rejected: A signature was required, but no signature exists"


def _workflow():
    return yaml.safe_load(WORKFLOW.read_text())


def _steps():
    return _workflow()["jobs"]["signed-update"]["steps"]


# ── Workflow ─────────────────────────────────────────────────────────────────


def test_workflow_is_dispatch_only_and_read_only():
    text = WORKFLOW.read_text()
    workflow = _workflow()
    assert set(workflow[True]) == {"workflow_dispatch"}
    assert workflow["permissions"] == {"contents": "read"}
    assert "secrets." not in text
    for step in _steps():
        assert "${{ inputs." not in step.get("run", ""), step["name"]


def test_default_images_are_published_tags():
    """No workflow publishes :testing; the plain install test installs :latest."""
    inputs = _workflow()[True]["workflow_dispatch"]["inputs"]
    published = (REPO / "tromso" / "payload_ref").read_text().strip()
    assert inputs["image"]["default"] == published
    assert inputs["signed_image"]["default"] == published


def test_ref_supplies_the_policy_and_the_test_comes_from_the_workflow_commit():
    """An unmerged policy branch need not contain this test to be tested by it."""
    checkouts = [s for s in _steps() if s.get("uses", "").startswith("actions/checkout@")]
    assert len(checkouts) == 2
    assert "ref" not in checkouts[0]["with"]
    assert checkouts[1]["with"]["ref"] == "${{ inputs.ref }}"
    assert checkouts[1]["with"]["path"] == "policy-source"
    inputs = _workflow()[True]["workflow_dispatch"]["inputs"]
    assert inputs["ref"]["default"] == "main"
    assert inputs["policy_from_ref"]["default"] is True


def test_install_image_is_one_layer():
    """The published bootc stops on podman's extra layers ("Unexpected EOF")."""
    build = next(s for s in _steps() if s.get("id") == "images")["run"]
    assert "scripts/stage-container-policy.py policy-source" in build
    assert "--squash-all" in build
    assert (
        'cosign verify --key cosign.pub --new-bundle-format=false "ghcr.io/tuna-os/tromso@${signed_digest}"'
    ) in build


def test_key_verification_reads_the_sig_tag():
    """Without the flag, cosign finds the keyless bundle and ignores `.sig`."""
    lines = WORKFLOW.read_text().replace("\\\n", " ").splitlines()
    commands = [line for line in lines if "cosign verify " in line]
    assert commands
    for command in commands:
        assert "--key cosign.pub" in command
        assert "--new-bundle-format=false" in command


def test_missing_sig_tag_stops_the_job_before_any_image_work():
    build = next(s for s in _steps() if s.get("id") == "images")["run"]
    stubs = f"""
        skopeo() {{ echo "skopeo $1" >&2; echo {SIGNED}; }}
        cosign() {{ echo "cosign $1" >&2; return 1; }}
        sudo() {{ echo "sudo $*" >&2; return 1; }}
    """
    image = "ghcr.io/tuna-os/tromso:latest"
    result = subprocess.run(
        ["bash", "-e", "-c", stubs + build],
        capture_output=True, text=True, cwd=REPO,
        env={**os.environ, "IMAGE": image, "SIGNED_IMAGE": image, "POLICY_FROM_REF": "false"},
    )
    assert result.returncode != 0
    assert result.stderr.split("\n")[:-1] == ["skopeo inspect", "cosign verify"]
    errors = [line for line in result.stdout.splitlines() if line.startswith("::error::")]
    assert len(errors) == 1
    assert f"sha256-{'b' * 64}.sig" in errors[0]
    assert "PR #742" in errors[0]


# ── SSH access to the installed VM ───────────────────────────────────────────


def test_ssh_credentials_start_sshd_service_with_the_key(tmp_path):
    """sshd.service creates the host keys; ssh.listen's `sshd -i` does not."""
    key = tmp_path / "key.pub"
    key.write_text("ssh-ed25519 AAAAC3Nza test\n")
    out = subprocess.run(["bash", SSH_CREDENTIALS, key], capture_output=True, text=True, check=True).stdout
    prefix = "type=11,value=io.systemd.credential.binary:"
    credentials = {}
    for line in out.splitlines():
        assert line.startswith(prefix)
        assert "," not in line.removeprefix("type=11,")  # QEMU splits options at commas
        name, value = line.removeprefix(prefix).split("=", 1)
        credentials[name] = base64.b64decode(value).decode()

    assert credentials["systemd.unit-dropin.multi-user.target"] == "[Unit]\nWants=sshd.service\n"
    tmpfiles = credentials["tmpfiles.extra"]
    assert "f+ /etc/ssh/signed-update_authorized_keys 0644 root root - ssh-ed25519 AAAAC3Nza test\n" in tmpfiles
    assert "AuthorizedKeysFile /etc/ssh/signed-update_authorized_keys\n" in tmpfiles
    recipe = (REPO / "iso.justfile").read_text()
    assert "scripts/signed-update-ssh-credentials.sh" in recipe
    assert "ssh.listen" not in recipe


def test_ssh_credentials_reject_more_than_one_key(tmp_path):
    key = tmp_path / "key.pub"
    key.write_text("ssh-ed25519 AAAA one\nf+ /etc/passwd\n")
    assert subprocess.run(["bash", SSH_CREDENTIALS, key], capture_output=True, check=False).returncode != 0


# ── Policy files from an unmerged branch ─────────────────────────────────────


def _policy_checkout(root, command):
    elements = root / "elements" / "tromso"
    elements.mkdir(parents=True)
    (root / "cosign.pub").write_text("PUBLIC KEY\n")
    (elements / "containers-signing-key.bst").write_text(
        yaml.safe_dump(
            {
                "kind": "import",
                "sources": [{"kind": "local", "path": "cosign.pub"}],
                "config": {"target": "/usr/lib/pki/containers"},
            }
        )
    )
    (elements / "containers-config.bst").write_text(
        yaml.safe_dump(
            {
                "kind": "script",
                "build-depends": [
                    "freedesktop-sdk.bst:public-stacks/runtime-minimal.bst",
                    "tromso/containers-signing-key.bst",
                ],
                "config": {"commands": [command]},
            }
        )
    )


def _stage(source, context):
    return subprocess.run(
        [sys.executable, STAGE_POLICY, source, context], capture_output=True, text=True, check=False
    )


def test_policy_element_of_the_ref_is_staged_with_its_key(tmp_path):
    _policy_checkout(
        tmp_path / "src",
        'install -Dm644 /dev/stdin "%{install-root}/etc/containers/policy.json" <<\'EOF\'\n{}\nEOF\n',
    )
    context = tmp_path / "context"
    result = _stage(tmp_path / "src", context)
    assert result.returncode == 0, result.stderr
    assert (context / "sources/usr/lib/pki/containers/cosign.pub").read_text() == "PUBLIC KEY\n"
    commands = sorted((context / "commands").iterdir())
    assert [c.name for c in commands] == ["00.sh"]

    # The build runs each command with this root; run it here in the same way.
    root = tmp_path / "root"
    script = commands[0].read_text()
    assert '"/install-root/etc/containers/policy.json"' in script
    subprocess.run(["sh", "-e", "-c", script.replace("/install-root", str(root))], check=True)
    assert (root / "etc/containers/policy.json").read_text() == "{}\n"


def test_staging_refuses_what_it_cannot_reproduce(tmp_path):
    _policy_checkout(tmp_path / "src", 'install x "%{install-root}%{datadir}/x"')
    result = _stage(tmp_path / "src", tmp_path / "context")
    assert result.returncode != 0
    assert "%{datadir}" in result.stderr


def test_staging_works_on_this_checkout(tmp_path):
    result = _stage(REPO, tmp_path / "context")
    assert result.returncode == 0, result.stderr


# ── Refuse and accept in the VM (with a stub guest) ──────────────────────────


def _run_vm_test(tmp_path, *, policy=0, unsigned=(1, NO_SIGNATURE), signed=(0, "Queued for next boot")):
    stub = tmp_path / "ssh"
    stub.write_text(
        f"""#!/bin/bash
echo "$*" >>"{tmp_path}/calls"
case "$*" in
*"bootc switch"*{UNSIGNED}*) echo "{unsigned[1]}" >&2; exit {unsigned[0]} ;;
*"bootc switch"*{SIGNED}*) echo "{signed[1]}" >&2; exit {signed[0]} ;;
*python3*) cat >/dev/null; exit {policy} ;;
*"bash -s"*) cat >/dev/null ;;
esac
"""
    )
    stub.chmod(0o755)
    summary = tmp_path / "summary"
    result = subprocess.run(
        ["bash", VM_TEST, UNSIGNED, SIGNED],
        env={
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "SIGNED_UPDATE_SSH_KEY": "/dev/null",
            "GITHUB_STEP_SUMMARY": str(summary),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    return result, summary.read_text(), (tmp_path / "calls").read_text()


def test_vm_test_passes_when_unsigned_is_refused_and_signed_is_accepted(tmp_path):
    result, summary, calls = _run_vm_test(tmp_path)
    assert result.returncode == 0, result.stderr
    assert f"`{UNSIGNED}` | PASS" in summary
    assert f"`{SIGNED}` | PASS" in summary
    # Installed systems update without this flag, and it asks for a different
    # thing: a `default` policy that requires signatures.
    assert "--enforce-container-sigpolicy" not in calls


def test_vm_test_fails_without_the_policy(tmp_path):
    result, summary, calls = _run_vm_test(tmp_path, policy=1)
    assert result.returncode != 0
    assert "lacks PR #731's policy" in result.stderr
    assert "bootc switch" not in calls
    assert "Overall result: FAIL" in summary


@pytest.mark.parametrize(
    "error",
    [
        "error: unexpected argument '--enforce-container-sigpolicy' found",
        "containers-policy.json specifies a default of insecureAcceptAnything; refusing usage",
        "Unexpected EOF in splitstream",
    ],
)
def test_vm_test_fails_when_unsigned_fails_for_another_reason(tmp_path, error):
    result, summary, _ = _run_vm_test(tmp_path, unsigned=(1, error))
    assert result.returncode != 0
    assert "Overall result: FAIL" in summary


def test_vm_test_fails_when_unsigned_is_accepted(tmp_path):
    result, _, _ = _run_vm_test(tmp_path, unsigned=(0, "Queued for next boot"))
    assert result.returncode != 0


def test_vm_test_explains_a_signature_the_guest_cannot_read(tmp_path):
    """containers/image v5.41 reads only the .sig tag, not sigstore v0.3 bundles."""
    result, summary, _ = _run_vm_test(tmp_path, signed=(1, NO_SIGNATURE))
    assert result.returncode != 0
    assert f"sha256-{'b' * 64}.sig" in result.stderr
    assert f"`{SIGNED}` | FAIL" in summary


def test_docs_run_the_test_before_the_policy_merges():
    text = (REPO / "docs" / "ci-and-iso-pipeline.md").read_text()
    section = text.split("(`test-signed-update.yml`)", 1)[1].split("\n## ", 1)[0]
    assert "#737" in section
    assert "before" in section
    assert "After PR #731 merges" not in section
