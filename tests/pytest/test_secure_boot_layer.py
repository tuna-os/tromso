"""Contract tests for the isolated Secure Boot signing job (#516, #724)."""

import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github" / "workflows"
CALLEE = WORKFLOWS / "build-final.yml"
INSTALLER = WORKFLOWS / "image-installer.yml"
SECRETS = ("TUNAOS_SB_KEY", "TUNAOS_SB_CERT")
SHA = re.compile(r"[0-9a-f]{40}")


def _workflow():
    return yaml.safe_load(CALLEE.read_text())


def _job(name):
    return _workflow()["jobs"][name]


def _steps(job):
    return _job(job)["steps"]


def _index(steps, name):
    return next(i for i, step in enumerate(steps) if step.get("name") == name)


def test_only_signing_job_reads_key():
    signer = _job("secure_boot_sign")
    holders = [
        step
        for step in signer["steps"]
        if any(f"secrets.{name}" in str(step.get("env", {})) for name in SECRETS)
    ]
    assert [step["name"] for step in holders] == ["Sign image"]
    assert signer["environment"] == "secure-boot-signing"
    assert "environment" not in _job("build")
    assert "environment" not in _job("publish")
    for path in WORKFLOWS.glob("*.y*ml"):
        if path.name == "build-final.yml":
            continue
        # Each build that publishes hands the key by name to the signing job,
        # one time.
        callers = {"build-tromso-multirunner.yml": "build_final", "build-tromso-ogc.yml": "publish"}
        allowed = 1 if path.name in callers else 0
        text = path.read_text()
        for name in SECRETS:
            assert len(re.findall(rf"secrets\.{name}\b", text)) == allowed, path.name
    for workflow, job_name in callers.items():
        caller = yaml.safe_load((WORKFLOWS / workflow).read_text())
        readers = [n for n, job in caller["jobs"].items() if "secrets.TUNAOS_SB_" in str(job)]
        assert readers == [job_name], workflow


def test_signer_is_gated_to_main_x86_64_publication_and_receives_staged_digest():
    signer = _job("secure_boot_sign")
    condition = signer["if"]
    assert "github.ref == 'refs/heads/main'" in condition
    assert "inputs.push_image" in condition
    assert "inputs.architecture == 'x86_64'" in condition
    pull = signer["steps"][_index(signer["steps"], "Pull unsigned image")]
    assert pull["env"]["IMAGE_DIGEST"] == "${{ needs.build.outputs.digest }}"
    publish = _job("publish")
    assert publish["needs"] == ["build", "secure_boot_sign", "boot_gate"]
    pull_published = publish["steps"][_index(publish["steps"], "Pull staged image by digest")]
    assert pull_published["env"]["IMAGE_DIGEST"] == (
        "${{ needs.secure_boot_sign.outputs.digest || needs.build.outputs.digest }}"
    )


def test_signing_and_verification_happen_in_distinct_jobs_before_public_push():
    signing = _steps("secure_boot_sign")
    sign = signing[_index(signing, "Sign image")]
    assert "image/sign-image.sh" in sign["run"]
    assert "||" not in sign["run"] and "continue-on-error" not in str(sign)
    publishing = _steps("publish")
    verify = publishing[_index(publishing, "Verify the Secure Boot layer")]
    order = [
        _index(publishing, name)
        for name in (
            "Pull staged image by digest",
            "Verify the Secure Boot layer",
            "Verify every layer ends with the tar end marker",
            "Push public tags",
        )
    ]
    assert order == sorted(order)
    assert "image/verify-image.sh" in verify["run"]
    assert "TUNAOS_SB" not in str(verify.get("env", {})) and "||" not in verify["run"]
    push = publishing[_index(publishing, "Push public tags")]
    assert "scripts/resolve-image-tags.sh" in push["run"]
    assert push["env"]["CHANNEL_OWNER"] == "${{ inputs.channel_ownership }}"
    assert push["env"]["TAG_SUFFIX"] == "${{ inputs.tag_suffix }}"
    assert "packages" in _job("publish")["permissions"]


def test_staging_cleanup_always_runs_keylessly_and_cannot_fail_publication():
    jobs = _workflow()["jobs"]
    cleanup = jobs["cleanup"]
    assert cleanup["needs"] == ["build", "secure_boot_sign", "publish"]
    # Also after a failure, but only when there is something to delete: the
    # job condition repeats the one of the delete step.
    assert cleanup["if"] == "${{ always() && needs.build.outputs.staging_tag != '' }}"
    delete = _steps("cleanup")[_index(_steps("cleanup"), "Delete staging versions")]
    assert delete["if"] == "${{ needs.build.outputs.staging_tag != '' }}"
    assert cleanup["continue-on-error"] is True
    assert jobs["publish"]["needs"] == ["build", "secure_boot_sign", "boot_gate"]
    assert "environment" not in cleanup
    assert cleanup["permissions"] == {"contents": "read", "packages": "write"}
    assert _steps("cleanup")[_index(_steps("cleanup"), "Delete staging versions")]
    assert not any(
        step.get("name") == "Delete staging versions" for step in _steps("publish")
    )


def test_staging_uses_digests_and_cleanup_is_limited_to_this_run():
    stage = next(step for step in _steps("build") if step.get("id") == "stage")
    assert "${STAGING_IMAGE}:${tag}-unsigned" in stage["run"]
    assert "--digestfile" in stage["run"]
    signed = _steps("secure_boot_sign")[_index(_steps("secure_boot_sign"), "Push signed image")]
    assert "${STAGING_TAG}-signed" in signed["run"]
    assert "--digestfile" in signed["run"]
    cleanup = _steps("cleanup")[_index(_steps("cleanup"), "Delete staging versions")]
    assert "${STAGING_TAG}-unsigned" in cleanup["run"]
    assert "${STAGING_TAG}-signed" in cleanup["run"]
    assert "gh api --method DELETE" in cleanup["run"]


def test_publish_checks_out_the_callers_commit_without_action_credentials():
    checkout = _steps("publish")[0]
    assert checkout["name"] == "Checkout Tromso source"
    assert "https://github.com/${GITHUB_REPOSITORY}" in checkout["run"]
    assert 'git fetch -q --depth 1 origin "$GITHUB_SHA"' in checkout["run"]


def test_the_tooling_checkout_is_pinned_and_keeps_no_credentials():
    steps = _steps("secure_boot_sign")
    checkout = steps[_index(steps, "Checkout the Secure Boot tooling")]
    assert "https://github.com/tuna-os/tunaOS" in checkout["run"]
    assert SHA.search(checkout["run"])
    assert "installer-medium/secure-boot scripts/lib" in checkout["run"]
    assert "git -C .tunaos-secure-boot checkout -q --detach FETCH_HEAD" in checkout["run"]


def test_the_build_and_sign_jobs_have_no_keyless_signing_identity():
    jobs = _workflow()["jobs"]
    for name in ("build", "secure_boot_sign"):
        assert "id-token" not in jobs[name]["permissions"]
    code = "\n".join(line for line in CALLEE.read_text().splitlines()
                     if not line.lstrip().startswith("#"))
    assert "cosign" not in code


def test_installer_workflow_calls_tunaos_at_one_pinned_commit_and_does_not_publish_by_default():
    workflow = yaml.safe_load(INSTALLER.read_text())
    triggers = workflow[True]  # PyYAML reads the key `on` as True
    assert set(triggers) == {"workflow_dispatch"}
    assert triggers["workflow_dispatch"]["inputs"]["publish"]["default"] is False
    assert workflow["permissions"] == {}
    # The called workflow uses the group image-installer-<ref>. The same
    # group here is a deadlock, and the run fails at start.
    assert workflow["concurrency"]["group"].startswith("image-installer-caller-")
    job = workflow["jobs"]["e2e"]
    repo, _, ref = job["uses"].partition("@")
    assert repo == "tuna-os/tunaOS/.github/workflows/image-installer.yml"
    assert SHA.fullmatch(ref) and job["with"]["tunaos_ref"] == ref
    assert job["with"]["cell"] == "tromso:kde"
    assert job["with"]["dest"] == "ghcr.io/tuna-os/tromso-installer"
    assert "secrets" not in job


def test_the_document_states_the_limits():
    text = (REPO / "docs" / "secure-boot.md").read_text()
    for needle in (
        "initramfs",
        "command line",
        "MokManager",
        "TUNAOS_SB_KEY",
        "throwaway",
        "shim-x64-16.1-7",
    ):
        assert needle in text, needle
