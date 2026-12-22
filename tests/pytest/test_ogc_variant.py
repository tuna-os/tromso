"""The OGC variant must stay pinned, separate and complete (docs/OGC.md).

Pure source inspection: no BuildStream, no network, stdlib only.
"""

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OGC = REPO / "elements" / "ogc"
MANIFEST = json.loads((REPO / "files/ogc/manifest.json").read_text())
LINUX = (OGC / "linux.bst").read_text()
DOC = (REPO / "docs/OGC.md").read_text()
WORKFLOW = (REPO / ".github/workflows/build-tromso-ogc.yml").read_text()
DEFAULT = (REPO / ".github/workflows/build-tromso-multirunner.yml").read_text()


def test_every_source_is_pinned():
    for path in OGC.glob("*.bst"):
        for ref in re.findall(r"^  ref: *(\S+)$", path.read_text(), re.MULTILINE):
            assert re.search(r"[0-9a-f]{40}$|[0-9a-f]{64}$", ref), f"{path.name}: {ref}"


def test_only_a_conditional_uses_the_variant():
    """An unconditional use of elements/ogc would change the default image."""
    for path in (REPO / "elements").rglob("*.bst"):
        if path.parent == OGC:
            continue
        conditional = False
        for line in path.read_text().splitlines():
            if line and not line[0].isspace() and not line.startswith(("-", "#")):
                conditional = False
            if 'flavor == "ogc"' in line:
                conditional = True
            if re.search(r"\bogc/[a-z0-9-]+\.bst|freedesktop-sdk-ogc", line):
                assert conditional, f"{path.name}: {line}"


def test_the_default_flavor_is_main():
    conf = (REPO / "project.conf").read_text()
    block = conf[conf.index("  flavor:"):].split("\nsandbox:")[0]
    assert "default: main" in block and "variable:" not in block


def test_the_module_key_never_enters_the_cache():
    policy = (REPO / "files/ogc/kernel/tromso-policy.config").read_text()
    key = re.search(r'^CONFIG_MODULE_SIG_KEY="(.+)"$', policy, re.MULTILINE).group(1)
    assert key.startswith("/tmp/")
    assert "stat -f -c %T /tmp" in LINUX and "rm -rf /tmp/ogc-modsign" in LINUX
    assert "boot-keys" not in LINUX
    assert 'CONFIG_SYSTEM_TRUSTED_KEYS=""' in policy
    assert "CONFIG_MODULE_SIG_ALL=y" in policy
    assert "CONFIG_SECURITY_LOCKDOWN_LSM=y" in policy


def test_the_kernel_release_and_the_version_agree():
    version = re.search(r"linux-([0-9.]+)\.tar\.xz", LINUX).group(1)
    patch = re.search(r"download/v([0-9.]+-ogc[0-9]+)/monolithic", LINUX).group(1)
    assert patch.startswith(version + "-")
    assert MANIFEST["kernel_release"] == patch + "-tromso"


def test_the_document_names_every_module_and_the_refused_ones():
    for name in MANIFEST["out_of_tree_modules"] + MANIFEST["forbidden_modules"]:
        assert f"`{name}`" in DOC, name
    for path in OGC.glob("*.bst"):
        assert f"ogc/{path.name}" in DOC, path.name


def test_the_default_workflow_does_not_know_the_variant():
    assert "ogc" not in DEFAULT.lower()
    assert "  workflow_run:" not in WORKFLOW


def test_the_variant_reads_the_default_caches_only():
    assert "oras push" not in WORKFLOW
    final = (REPO / ".github/workflows/build-final.yml").read_text()
    assert "oras push" not in final
    assert "CACHE_IMAGE: tromso\n" in final
    assert "default: 'tromso'" in final


def test_ogc_workflow_safety_constraints():
    """build-tromso-ogc.yml satisfies the automated workflow safety checks."""
    assert not re.search(r"\b(pull_request_target|workflow_run)\b", WORKFLOW)
    assert not re.search(r":\s*write\b", WORKFLOW)
    for ref in re.findall(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)", WORKFLOW, re.M):
        if ref.startswith(("actions/", "./", "$/", "docker://")):
            continue
        assert re.fullmatch(r"[^@]+@[0-9a-f]{40}", ref), f"unpinned third-party action: {ref}"


def test_ogc_local_dependencies_exist():
    """Every non-junction .bst dependency referenced in elements/ogc must exist."""
    missing = []
    for path in sorted(OGC.glob("*.bst")):
        for dep in re.findall(r"^\s*-\s+([A-Za-z0-9_./:-]+\.bst)\b", path.read_text(), re.M):
            if ":" in dep:
                continue
            if not (REPO / "elements" / dep).exists():
                missing.append(f"{path.name}: {dep}")
    assert not missing, "missing local .bst dependencies:\n" + "\n".join(missing)


def test_ogc_manual_elements_have_shell_in_build_depends():
    """Manual elements need runtime-gnu or a buildsystem stack because runtime-minimal has no sh."""
    missing = []
    for path in sorted(OGC.glob("*.bst")):
        text = path.read_text()
        if not re.search(r"^kind:\s*manual\b", text, re.M):
            continue
        match = re.search(r"^build-depends:\n((?:\s*-.*\n|\s*#.*\n)*)", text, re.M)
        block = match.group(1) if match else ""
        if not re.search(r"public-stacks/(?:runtime-gnu|buildsystem-\w+)\.bst", block):
            missing.append(path.name)
    assert not missing, "manual elements missing shell in build-depends: " + ", ".join(missing)


def test_os_release_keeps_description_and_ogc_variables():
    text = (REPO / "elements/oci/os-release.bst").read_text()
    assert re.search(r"^description:\s*\S+", text, re.M)
    assert 'image-suffix: "-ogc"' in text
    assert 'image-flavor: "ogc"' in text


def test_ogc_mesa_patch_and_boot_test_cover_shipping_deps():
    mesa_patch = (
        REPO / "patches/freedesktop-sdk-ogc/0001-mesa-wireplumber-Add-the-Open-Gaming-Collective-patc.patch"
    ).read_text()
    assert "elements/extensions/mesa/mesa-extra.bst" in mesa_patch
    assert "freedesktop-sdk.bst:extensions/mesa/mesa-extra.bst" in WORKFLOW
    assert "gnome-build-meta.bst:core-deps/xorg-lib-xmu.bst" in WORKFLOW
    assert "freedesktop-sdk.bst:components/libseat.bst" in WORKFLOW


def _job(name):
    m = re.search(rf"^  {name}:\n(.*?)(?=^  \S|\Z)", WORKFLOW, re.M | re.S)
    assert m, name
    return m.group(1)


def test_patched_builds_have_their_own_job():
    patched = _job("patched")
    assert "Build the OGC patched Mesa, WirePlumber and Xwayland" in patched
    assert "bst_build 330 ogc-patched.log" in patched
    for e in ("mesa/mesa-extra", "components/wireplumber", "components/xwayland"):
        assert e in patched
        assert e not in _job("userland")
    assert "needs: [kernel, userland]" in _job("boot_on_published_base")


def test_every_bst_build_step_handles_timeout_exit_code():
    for job in ("kernel", "userland", "patched", "boot_on_published_base"):
        body = _job(job)
        assert not re.search(r"^\s+timeout \d+m just bst", body, re.M)
        assert "bst_build " in body
        assert '-eq 124' in body and "timed out after" in body
        assert "df -h /" in body and "GITHUB_STEP_SUMMARY" in body


def test_every_cas_restore_has_oras_and_packages_read():
    for job in ("kernel", "userland", "patched", "boot_on_published_base"):
        body = _job(job)
        restore = body.index("scripts/cas-restore-stream.sh")
        before = body[:restore]
        assert "oras-project/setup-oras@ac735097e22fe643015b0d19645f7c9a69942128" in before, job
        assert "oras login ghcr.io" in before, job
        assert "packages: read" in body, job
        assert "command -v oras" in body and "::error::oras is not installed" in body, job


def test_the_kernel_image_is_installed_under_modules():
    assert re.search(r"%\{indep-libdir\}/modules/\$\(make -s kernelrelease\)/vmlinuz", LINUX)
    assert "install -Dm644" in LINUX


def test_every_job_reads_the_whole_bst_error_and_keeps_the_task_logs():
    for job in ("kernel", "userland", "patched", "boot_on_published_base"):
        body = _job(job)
        flags = re.findall(r"BST_FLAGS: (.*)", body)
        assert flags, job
        for f in flags:
            assert "--error-lines 400" in f and "--message-lines 400" in f, job
        assert "~/.cache/buildstream/logs" in body, job
        assert "last 300 lines of the task log" in body, job
