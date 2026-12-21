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
    assert "ghcr.io/tuna-os/tromso" in text
    assert "packages: write" not in text


def test_signed_update_vm_test_requires_policy_and_rejects_unsigned_image():
    script = REPO / "scripts" / "signed-update-qemu.sh"
    text = script.read_text()
    assert "PR #731" in text
    assert "sigstoreSigned" in text
    assert "/usr/lib/pki/containers/tromso.pub" in text
    assert "bootc switch" in text
    assert "signature|policy|rejected" in text
    assert "10.0.2.2:5000" in text


def test_installed_qemu_supports_scoped_ssh_credentials():
    text = (REPO / "iso.justfile").read_text()
    assert "SIGNED_UPDATE_SSH_KEY" in text
    assert "hostfwd=tcp:127.0.0.1:" in text
