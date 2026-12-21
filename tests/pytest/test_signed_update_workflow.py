"""Contract for the dispatch-only bootc signature policy test."""

from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "test-signed-update.yml"


def test_signed_update_workflow_checks_installed_image_policy():
    text = WORKFLOW.read_text()
    workflow = yaml.safe_load(text)
    triggers = workflow.get(True, {})
    assert set(triggers) == {"workflow_dispatch"}
    inputs = triggers["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"ref", "image"}
    assert inputs["ref"]["default"] == "main"
    assert inputs["image"]["default"] == "ghcr.io/tuna-os/tromso:testing"
    assert workflow["permissions"] == {"contents": "read", "packages": "read"}
    assert "secrets:" not in text
    assert "plain-test-qemu tromso" in text
    assert "just signed-update-qemu" in text
    assert "cosign verify --key cosign.pub" in text
    assert "actions/upload-artifact@" in text
    assert "unsigned_digest" in text
    assert "podman push --tls-verify=false localhost:5000/tromso:unsigned" in text
    assert "podman build --tls-verify=false" in text
    assert "ghcr.io/tuna-os/tromso" in text
    assert "packages: write" not in text


def test_signed_update_uses_a_different_signed_digest():
    text = WORKFLOW.read_text()
    assert 'signed_image="ghcr.io/tuna-os/tromso:latest"' in text
    assert 'if [[ "$installed_digest" == "$signed_digest" ]]; then' in text
    assert "signed update target" in text
    assert 'cosign verify --key cosign.pub "ghcr.io/tuna-os/tromso@${signed_digest}"' in text


def test_signed_update_vm_test_requires_policy_and_rejects_unsigned_image():
    script = REPO / "scripts" / "signed-update-qemu.sh"
    text = script.read_text()
    assert "PR #731" in text
    assert "sigstoreSigned" in text
    assert "/usr/lib/pki/containers/tromso.pub" in text
    assert "bootc switch" in text
    assert "signature|policy" in text
    assert "10.0.2.2:5000" in text


def test_signed_update_switches_enforce_container_signature_policy():
    script = REPO / "scripts" / "signed-update-qemu.sh"
    text = script.read_text()
    assert text.count("guest bootc switch --enforce-container-sigpolicy") == 2
    assert "signature|policy" in text


def test_installed_qemu_supports_scoped_ssh_credentials():
    text = (REPO / "iso.justfile").read_text()
    assert "SIGNED_UPDATE_SSH_KEY" in text
    assert "hostfwd=tcp:127.0.0.1:" in text
    assert "ssh.listen=0.0.0.0:22" in text


def test_signed_update_docs_refer_to_issue_without_claiming_acceptance():
    text = (REPO / "docs" / "ci-and-iso-pipeline.md").read_text()
    assert "Refs #737" in text
    assert "After PR #731 merges, run it once" in text
