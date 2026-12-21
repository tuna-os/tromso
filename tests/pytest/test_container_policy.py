"""One element owns the installed container policy (tuna-os/tromso#478).

Pure source inspection: stdlib only.
"""

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ELEMENTS = REPO / "elements"
POLICY = "containers/policy.json"


def test_exactly_one_element_writes_the_container_policy():
    writers = {
        element.relative_to(REPO).as_posix()
        for element in sorted(ELEMENTS.rglob("*.bst"))
        if f'install -Dm644 /dev/stdin "%{{install-root}}/etc/{POLICY}"' in element.read_text()
    }
    assert writers == {"elements/tromso/containers-config.bst"}, writers


def test_vendored_payloads_drop_the_duplicate_policy():
    # Every element that copies a payload's etc tree, so a new one cannot skip
    # the rule. image-overlay.bst stages last and would win an overlap.
    copiers = sorted(
        element
        for element in ELEMENTS.rglob("*.bst")
        if "cp -r system_files/shared/etc/./" in element.read_text()
    )
    names = {element.name for element in copiers}
    assert {"bluefin-common.bst", "common.bst", "image-overlay.bst"} <= names, names
    for element in copiers:
        name, text = element.name, element.read_text()
        assert f'rm -f "%{{install-root}}%{{sysconfdir}}/{POLICY}"' in text, name
        for line in text.splitlines():
            assert f"/etc/{POLICY}" not in line, f"{name}: {line.strip()}"


def test_security_model_matches_the_policy():
    """The docs must describe the policy we ship, in either direction."""
    policy = (ELEMENTS / "tromso/containers-config.bst").read_text()
    enforced = any(rule in policy for rule in ("sigstoreSigned", "fulcio", "signedBy"))
    if not enforced:
        assert '"type": "insecureAcceptAnything"' in policy
    section = (REPO / "SECURITY.md").read_text().split("## Security Model", 1)[1]
    section = section.split("## Supply Chain Security", 1)[0]
    claims_unverified = "do not verify the cosign signature" in section
    claims_tls_only = "GHCR over TLS is the only authentication" in section
    assert enforced != claims_unverified
    assert enforced != claims_tls_only


def test_key_signature_is_made_only_from_the_release_environment():
    """The cosign private key may be read only by sign_final jobs that name
    the `release` environment (its branch rule keeps the key off branches)."""
    import re

    import yaml

    for path in sorted((REPO / ".github" / "workflows").glob("*.y*ml")):
        doc = yaml.safe_load(path.read_text())
        for name, job in (doc.get("jobs") or {}).items():
            if "COSIGN_PRIVATE_KEY" not in yaml.dump(job):
                continue
            assert name.startswith("sign_final"), f"{path.name}:{name}"
            assert job.get("environment") == "release", f"{path.name}:{name}"
            assert re.search(r"cosign sign --yes --key env://COSIGN_PRIVATE_KEY", yaml.dump(job))


def test_key_signature_uses_the_sig_tag_format():
    """containers/image reads key signatures from the `sha256-<digest>.sig`
    tag; cosign 3 writes a bundle instead unless both flags are off (#741)."""
    import os
    import subprocess

    import yaml

    workflow = REPO / ".github/workflows/build-tromso-multirunner.yml"
    digest = "sha256:" + "a" * 64
    signed = {}
    for name, job in yaml.safe_load(workflow.read_text())["jobs"].items():
        for step in job.get("steps", []):
            if "cosign sign" not in step.get("run", "") or "--key" not in step["run"]:
                continue
            result = subprocess.run(
                ["bash", "-e", "-c", "cosign() { printf '%s\\n' \"$@\"; }; " + step["run"]],
                capture_output=True, text=True, check=True,
                env={**os.environ, "COSIGN_PRIVATE_KEY": "unused", "IMAGE_DIGEST": digest,
                     "IMAGE_REGISTRY": "ghcr.io/tuna-os", "IMAGE_NAME": "tromso"},
            )
            signed[name] = result.stdout.split()
    assert set(signed) == {"sign_final", "sign_final_aarch64"}
    for name, args in signed.items():
        assert args[0] == "sign", name
        assert "--use-signing-config=false" in args, name
        assert "--new-bundle-format=false" in args, name
        assert args[-1] == f"ghcr.io/tuna-os/tromso@{digest}", name


def test_documented_key_verification_reads_the_sig_tag():
    """Without the flag, cosign finds the keyless bundle and ignores `.sig`."""
    import re

    readme = (REPO / "README.md").read_text().replace("\\\n", " ")
    commands = re.findall(r"^cosign verify .*--key cosign\.pub.*$", readme, re.MULTILINE)
    assert commands
    for command in commands:
        assert "--new-bundle-format=false" in command
