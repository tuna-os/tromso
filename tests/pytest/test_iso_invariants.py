"""Invariants across the live-ISO build scripts.

Each assertion here encodes a bug class that actually shipped (see
docs/ci-and-iso-pipeline.md troubleshooting table). Cheap to run, no
containers needed — pure source inspection.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TARGET = "tromso"
INSTALLER_APP = "org.tunaos.InstallerKde"
READY_MARKER = "TROMSO_LIVE_READY"

SRC = REPO / TARGET / "src"
INSTALL_FLATPAKS = (SRC / "install-flatpaks.sh").read_text()
CONFIGURE_LIVE = (SRC / "configure-live.sh").read_text()
CONTAINERFILE = (REPO / TARGET / "Containerfile").read_text()


def test_installer_app_id_consistent():
    """install-flatpaks.sh and configure-live.sh must bake and wire the SAME
    installer app ID — they once drifted apart and the installer never
    launched (autostart + fisherman symlink pointed at an uninstalled app)."""
    assert INSTALLER_APP in INSTALL_FLATPAKS
    assert INSTALLER_APP in CONFIGURE_LIVE
    for stale in ("org.bootcinstaller.Installer", "org.xfceinstaller", "org.kdeinstaller"):
        assert stale not in INSTALL_FLATPAKS, f"stale installer id {stale} in install-flatpaks.sh"
        assert stale not in CONFIGURE_LIVE.replace(
            # the polkit action id is shared and fine
            "org.tunaos.Installer.install", ""
        ), f"stale installer id {stale} in configure-live.sh"


def test_live_ready_marker_present():
    """CI's boot gate greps the serial log for the ready marker; if
    configure-live.sh stops printing it every ISO 'fails' to boot."""
    assert READY_MARKER in CONFIGURE_LIVE


def test_payload_ref_points_at_our_image():
    ref = (REPO / TARGET / "payload_ref").read_text().strip()
    assert ref.startswith(f"ghcr.io/tuna-os/{TARGET}:"), ref


def test_polkit_action_id_is_shared_constant():
    """All four frontends escalate via the shared action id; renaming it
    breaks every installer at once."""
    assert "org.tunaos.Installer.install" in CONFIGURE_LIVE


def test_fisherman_symlink_target():
    """Frontends run `pkexec /usr/local/bin/fisherman`; the symlink must be
    created and the polkit annotate path must match."""
    assert "/usr/local/bin/fisherman" in CONFIGURE_LIVE
    assert re.search(r"annotate.*exec\.path.*>/usr/local/bin/fisherman<", CONFIGURE_LIVE)


def test_containerfile_wires_this_targets_dracut_module():
    assert f"95{TARGET}-isofile" in CONTAINERFILE
    module_dir = REPO / TARGET / "src" / "dracut" / f"95{TARGET}-isofile"
    assert (module_dir / "module-setup.sh").exists()
    setup = (module_dir / "module-setup.sh").read_text()
    hook = re.search(r'inst_hook initqueue \d+ "\$moddir/([^"]+)"', setup)
    assert hook, "module-setup.sh must install an initqueue hook"
    assert (module_dir / hook.group(1)).exists(), f"hook script {hook.group(1)} missing"


def test_isofile_hook_label_matches_iso_label():
    """The ISO-as-file hook only accepts an ISO whose volume label matches the
    one build-iso.sh writes (tromso#810)."""
    branding = (REPO / "files/branding/generated/branding.env").read_text()
    iso_label = re.search(r"^SIBLING_ISO_LABEL=(\w+)$", branding, re.MULTILINE).group(1)
    hook = (SRC / "dracut" / f"95{TARGET}-isofile" / f"{TARGET}-isofile.sh").read_text()
    label = re.search(r'^LABEL="([^"]*)"$', hook, re.MULTILINE).group(1)
    assert label == f"{iso_label}_LIVE"
    assert f"/dev/disk/by-label/{label} " in hook, "header comment names another label"


def test_single_root_justfile():
    """just >=1.30 hard-errors when both justfile and Justfile exist — this
    killed every CI invocation once. Extra recipes belong in iso.justfile."""
    assert (REPO / "Justfile").exists()
    assert not (REPO / "justfile").exists(), "second root justfile reintroduced"
    assert 'import "iso.justfile"' in (REPO / "Justfile").read_text()


def test_gitignore_does_not_swallow_target_containerfile():
    """An unanchored 'Containerfile' rule once silently dropped
    <target>/Containerfile from the repo."""
    gitignore = (REPO / ".gitignore").read_text() if (REPO / ".gitignore").exists() else ""
    for line in gitignore.splitlines():
        line = line.strip()
        assert line != "Containerfile", (
            "unanchored Containerfile gitignore rule — use /Containerfile"
        )


def test_live_hostname_written_at_build_time(tmp_path):
    """The live kernel hostname must come from /etc/hostname copied into the image.

    systemd PID 1 reads /etc/hostname before systemd-tmpfiles-setup runs, so a
    tmpfiles `f /etc/hostname` rule leaves the kernel hostname at localhost and
    the branding verifier fails (tromso#667, boot gate red after #661).

    Writing /etc/hostname inside a Containerfile RUN step (such as
    configure-live.sh) also fails in Podman/Buildah because RUN bind-mounts
    /etc/hostname and discards writes on commit; the file must be staged into
    the build context and committed with COPY.
    """
    import subprocess

    stage = tmp_path / "rootfs"
    subprocess.run(
        ["bash", str(REPO / "scripts/stage-iso-branding.sh"), str(stage)],
        check=True,
        capture_output=True,
        text=True,
    )
    expected = subprocess.run(
        [
            "bash",
            "-c",
            f'set -a; . "{REPO / "files/branding/generated/branding.env"}"; printf "%s" "$SIBLING_LIVE_HOSTNAME"',
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert expected
    hostname_file = stage / "etc/hostname"
    assert hostname_file.is_file(), "stage-iso-branding.sh must stage etc/hostname"
    assert hostname_file.read_text() == f"{expected}\n"

    assert "scripts/stage-iso-branding.sh" in (REPO / "iso.justfile").read_text()
    assert "COPY .iso-branding-rootfs/ /" in CONTAINERFILE
    for line in CONTAINERFILE.splitlines():
        code = line.split("#", 1)[0].strip()
        if code.startswith("RUN "):
            assert "/etc/hostname" not in code
    for line in CONFIGURE_LIVE.splitlines():
        code = line.split("#", 1)[0]
        assert "/etc/hostname" not in code, (
            "configure-live.sh runs in Containerfile RUN where Podman bind-mounts /etc/hostname"
        )
        assert "live-hostname.conf" not in code, (
            "the live hostname must be staged for COPY, not created by tmpfiles"
        )


def test_no_quiet_karg_in_elements():
    """CI serial-log assertions depend on boot messages; a kargs.d drop-in
    adding 'quiet' would blind every boot gate."""
    for bst in (REPO / "elements").rglob("*.bst"):
        text = bst.read_text()
        if "kargs.d" in text:
            assert '"quiet"' not in text, f"{bst} adds quiet karg"


def test_default_kernel_signs_modules_for_ima_arch_policy():
    """Keep the default kernel's modules signed while IMA_ARCH_POLICY applies."""
    patch = (
        REPO
        / "patches/freedesktop-sdk-tromso/0002-linux-sign-default-kernel-modules.patch"
    )
    text = patch.read_text()
    junction = (REPO / "elements/freedesktop-sdk.bst").read_text()

    assert "path: patches/freedesktop-sdk-tromso" in junction
    assert "diff --git a/elements/components/linux.bst" in text
    assert "scripts/config --file .config --enable MODULE_SIG" in text
    assert "scripts/config --file .config --enable MODULE_SIG_ALL" in text
    assert "scripts/config --file .config --enable IMA_ARCH_POLICY" in text
    assert '/tmp/tromso-modsign/signing_key.pem' in text
    assert "CN = Tromso default kernel build-time module key" in text
    assert "CONFIG_MODULE_SIG=y" in text
    assert "CONFIG_MODULE_SIG_ALL=y" in text
    assert "CONFIG_IMA_ARCH_POLICY=y" in text
    assert "INSTALL_MOD_STRIP=1 modules_install" in text
    assert "-name '*.ko' -o -name '*.ko.zst'" in text
    assert "Module signature appended" in text
    assert "rm -rf /tmp/tromso-modsign" in text
    assert text.index("rm -rf /tmp/tromso-modsign") < text.index("if grep -rlE")

    # BuildStream strips every *.ko after the install commands, and a strip
    # removes the appended signature, so the trailer check alone proves nothing.
    assert re.search(
        r"^ variables:\n(?:[ +].*\n)*?\+  strip-binaries: ''$", text, re.MULTILINE
    )
    # The initramfs input copies these modules and must not strip them either.
    copy = (REPO / "elements/kde-linux-system/initramfs/signed-modules.bst").read_text()
    assert re.search(r"^  strip-binaries: ''$", copy, re.MULTILINE)
    # The key scan must see the whole artifact, with the source tree in it.
    assert text.index('ln -sr "${targetdir}"') < text.index("if grep -rlE")


def test_push_runs_keep_their_checks():
    """A push to main must not evict an in-progress check and report it as
    cancelled. Cancellation stays limited to pull requests and manual redispatch."""
    workflows = REPO / ".github" / "workflows"
    expectations = {
        "test.yml": "github.event_name == 'pull_request'",
        "build-iso.yml": "github.event_name == 'workflow_dispatch'",
        "test-luks-install.yml": "github.event_name == 'pull_request'",
        "test-plain-install.yml": "github.event_name == 'pull_request'",
    }
    for name, condition in expectations.items():
        text = (workflows / name).read_text()
        assert "concurrency:" in text, f"{name} lacks a concurrency group"
        setting = re.search(r"^  cancel-in-progress:\s*(.+)$", text, re.MULTILINE)
        assert setting, f"{name} lacks cancel-in-progress"
        assert condition in setting[1], f"{name}: {setting[1]}"
    multi = (workflows / "build-tromso-multirunner.yml").read_text()
    assert "cancel-in-progress: false" in multi

    iso = (workflows / "build-iso.yml").read_text()
    assert "github.event.workflow_run.head_branch || github.ref_name" in iso, (
        "push and workflow_run ISO triggers must normalize to the same branch key"
    )


def test_multi_runner_is_the_only_buildstream_image_builder():
    """Prevent a second, non-convergent image builder from returning."""
    workflows = REPO / ".github" / "workflows"
    names = {path.name for path in workflows.glob("*.yml")}
    assert "build-tromso-multirunner.yml" in names
    assert "build-buildgrid.yml" not in names
    assert "pr-build-changed.yml" not in names

    multi = (workflows / "build-tromso-multirunner.yml").read_text()
    assert "multirunner:" in multi
    assert "build_final:" in multi
    # Final assembly for every architecture is the one reusable workflow.
    assert multi.count("uses: $/.github/workflows/build-final.yml") == 2
    assert "just export" not in multi
    assert "just export" in (workflows / "build-final.yml").read_text()


def test_build_workflows_disable_checkout_credential_persistence():
    """Issue #382: build workflows must disable checkout credential persistence
    to prevent GITHUB_TOKEN exposure in .git/config."""
    for name in ("build-iso.yml", "build-tromso-multirunner.yml", "build-final.yml"):
        workflow_path = REPO / ".github" / "workflows" / name
        lines = workflow_path.read_text().splitlines()
        found = 0
        for idx, line in enumerate(lines):
            if re.search(r"uses:\s+actions/checkout", line):
                found += 1
                step_block = "\n".join(lines[idx:idx + 10])
                assert "persist-credentials: false" in step_block, (
                    f"actions/checkout step at {name}:{idx + 1} lacks persist-credentials: false"
                )
        # build-tromso-multirunner.yml has no checkout of its own since #314:
        # its build steps live in build-final.yml, its signing jobs need none.
        if name != "build-tromso-multirunner.yml":
            assert found > 0, f"No actions/checkout steps found in {name}"


def _locked_actions():
    """Map each workflow path to the `owner/repo@tag` refs that
    .github/workflows/actions.lock pins to a commit (`gh actions-lock`)."""
    locked = {}
    workflow = None
    in_workflows = False
    lockfile = REPO / ".github" / "workflows" / "actions.lock"
    for line in lockfile.read_text().splitlines():
        if not line.startswith(" "):
            in_workflows = line.rstrip() == "workflows:"
            continue
        if not in_workflows:
            continue
        key = re.fullmatch(r" {4}'([^']+)':.*", line)
        if key:
            workflow = key.group(1)
            locked[workflow] = set()
            continue
        ref = re.fullmatch(r" {8}- '([^']+)'", line)
        if ref and workflow:
            locked[workflow].add(ref.group(1))
    return locked


def test_e2e_install_execution_is_read_only():
    """PR recipes must not receive write grants or persisted checkout credentials."""
    import yaml

    workflows = REPO / ".github/workflows"
    for name in ("test-plain-install.yml", "test-luks-install.yml"):
        workflow = yaml.safe_load((workflows / name).read_text())
        for job in workflow["jobs"].values():
            permissions = job.get("permissions", workflow["permissions"])
            assert all(value != "write" for value in permissions.values())
            for step in job["steps"]:
                if step.get("uses", "").startswith("actions/checkout@"):
                    assert step["with"]["persist-credentials"] is False
                assert "podman login" not in step.get("run", "")


def test_iso_signature_requires_verified_candidate():
    """A failed boot or a failed signature keeps nothing signed."""
    workflow = (REPO / ".github/workflows/build-iso.yml").read_text()
    steps = re.split(r"^      - name: ", workflow, flags=re.MULTILINE)
    boot = next(i for i, step in enumerate(steps) if step.startswith("Boot verification evidence"))
    sign = next(i for i, step in enumerate(steps) if step.startswith("Sign ISO"))
    keep = next(i for i, step in enumerate(steps) if step.startswith("Upload signature as artifact"))
    assert boot < sign < keep
    assert "id: boot_verify" in steps[boot]
    assert "continue-on-error:" not in workflow
    assert "success() && steps.boot_verify.outcome == 'success'" in steps[keep]
    assert "steps.sign.outcome == 'success'" in steps[keep]
    assert "if-no-files-found: error" in steps[keep]


def test_iso_workflows_never_use_r2():
    """James: no R2 anywhere. User media is the installer image on ghcr.io."""
    for name in ("build-iso.yml", "promote-stable.yml"):
        workflow = (REPO / ".github/workflows" / name).read_text()
        for word in ("rclone", "R2_", "r2_prefix", "Cloudflare", "secrets: inherit"):
            assert word not in workflow, (name, word)


def test_github_actions_use_immutable_references():
    """Remote actions and reusable workflows must not execute mutable tags.

    A workflow may name an action by tag only when actions.lock pins that tag
    to a commit for the same workflow. Composite actions and cross-repo
    reusable workflows are outside the lockfile and stay SHA-pinned."""
    locked = _locked_actions()
    for path in (REPO / ".github").rglob("*.y*ml"):
        rel = path.relative_to(REPO).as_posix()
        for ref in re.findall(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)", path.read_text(), re.M):
            if ref.startswith(("./", "$/")):
                continue
            if ref.startswith("docker://"):
                assert re.fullmatch(r"docker://[^@]+@sha256:[0-9a-f]{64}", ref), (path, ref)
            elif re.fullmatch(r"[^@]+@[0-9a-f]{40}", ref):
                continue
            else:
                assert "/.github/workflows/" not in ref, (path, ref)
                name, _, tag = ref.partition("@")
                action_repo = "/".join(name.split("/")[:2])
                assert f"{action_repo}@{tag}" in locked.get(rel, set()), (
                    f"{rel}: {ref} is neither SHA-pinned nor locked in actions.lock"
                )


def test_workflows_declare_top_level_permissions():
    """Job overrides must not leave other jobs with repository defaults (#321)."""
    for workflow in sorted((REPO / ".github/workflows").glob("*.y*ml")):
        assert re.search(r"^permissions:", workflow.read_text(), re.MULTILINE), workflow.name


def test_iso_signing_event_gates_fail_closed():
    """Evaluate the actual signer and keeper conditions for failed boots and other events."""
    from itertools import product

    workflow = (REPO / ".github/workflows/build-iso.yml").read_text()
    publish = workflow.split("\n  publish:\n", 1)[1]
    job_if = " ".join(re.search(r"^    if:\s*\$\{\{(.*?)\}\}", publish, re.M)[1].split())
    steps = re.split(r"^      - name: ", publish, flags=re.MULTILINE)
    gated = [step for step in steps if step.startswith(("Sign ISO", "Upload signature"))]
    assert len(gated) == 2
    for step in gated:
        condition = re.search(r"if:\s*(?:>-\s*)?\$\{\{(.*?)\}\}", step, re.S)[1]
        condition = f"({' '.join(job_if.split())}) && ({' '.join(condition.split())})"
        keeper = step.startswith("Upload signature")
        for boot, status, skip, event, ref, signed in product(
            ("success", "failure", "cancelled", "skipped"), (True, False),
            (True, False), ("pull_request", "workflow_run", "workflow_dispatch"),
            ("refs/heads/main", "refs/heads/other"),
            ("success", "failure", "skipped"),
        ):
            evaluated = condition.replace("success()", repr(status))
            evaluated = evaluated.replace("steps.boot_verify.outcome", repr(boot))
            evaluated = evaluated.replace("steps.sign.outcome", repr(signed))
            evaluated = evaluated.replace("inputs.skip_upload", repr(skip))
            evaluated = evaluated.replace("github.event_name", repr(event))
            evaluated = evaluated.replace("github.ref", repr(ref))
            evaluated = evaluated.replace("true", "True").replace("&&", " and ")
            admitted = eval(evaluated, {"__builtins__": {}})
            expected = not skip and event == "workflow_dispatch" and ref == "refs/heads/main"
            if keeper:
                expected = expected and status and boot == "success" and signed == "success"
            assert admitted == expected, (step.splitlines()[0], boot, status, skip, event, ref, signed)


def test_iso_is_signed_only_from_main():
    """A manual run on another branch must not sign the ISO."""
    workflow = (REPO / ".github/workflows/build-iso.yml").read_text()
    publish = workflow.split("\n  publish:\n", 1)[1]
    condition = re.search(r"^    if:\s*\$\{\{(.*?)\}\}", publish, re.MULTILINE)[1]
    assert "github.ref == 'refs/heads/main'" in condition
    assert "||" not in condition
    # The self-check is the README command: only a certificate from main passes.
    verify = publish.split("cosign verify-blob", 1)[1].split("- name:", 1)[0]
    assert r"build-iso\.yml@refs/heads/main\$" in verify


def test_iso_signing_preserves_detached_outputs_with_cosign3():
    """Cosign 3's bundle defaults reject the detached output paths."""
    workflow = (REPO / ".github/workflows/build-iso.yml").read_text()
    signing = workflow.split("cosign sign-blob", 1)[1].split("- name:", 1)[0]
    assert "--use-signing-config=false" in signing
    assert "--new-bundle-format=false" in signing
    for suffix in ("sig", "cert"):
        assert f'test -s "${{ISO}}.{suffix}"' in signing
    assert '--output-signature "${ISO}.sig"' in signing
    assert '--output-certificate "${ISO}.cert"' in signing
    # Fail closed before upload: verify with the consumer's detached inputs.
    verify = signing.split("cosign verify-blob", 1)[1]
    assert '--certificate "${ISO}.cert"' in verify
    assert '--signature "${ISO}.sig"' in verify
    assert "--certificate-oidc-issuer https://token.actions.githubusercontent.com" in verify
    assert signing.index("cosign verify-blob") < signing.index("sig_path=")


def test_release_workflows_enforce_guard():
    import yaml

    multi = yaml.safe_load((REPO / '.github/workflows/build-tromso-multirunner.yml').read_text())
    # Both architectures run the guarded steps of build-final.yml.
    for job in ('build_final', 'build_final_aarch64'):
        assert multi['jobs'][job]['uses'] == '$/.github/workflows/build-final.yml'
    for workflow, jobs in [('build-final.yml', ['build']),
                           ('build-iso.yml', ['build-and-publish'])]:
        data = yaml.safe_load((REPO / '.github/workflows' / workflow).read_text())
        for job in jobs:
            steps = data['jobs'][job]['steps']
            checks = [i for i, step in enumerate(steps)
                      if 'check-release-keys.py --release' in step.get('run', '')]
            assert len(checks) == 2
            assert all(
                'if' not in steps[i] or steps[i]['name'] in ('Stage unsigned image in GHCR', 'Push public tags')
                for i in checks
            )
            build = next(i for i, step in enumerate(steps)
                         if step.get('name') in ('Build Final Target', 'Build Live ISO'))
            assert checks[0] < build < checks[1]
    publish = yaml.safe_load(
        (REPO / '.github/workflows/build-final.yml').read_text()
    )['jobs']['publish']['steps']
    publish_guard = next(
        i for i, step in enumerate(publish)
        if 'check-release-keys.py --release' in step.get('run', '')
    )
    public_push = next(i for i, step in enumerate(publish)
                       if step.get('name') == 'Push public tags')
    assert publish_guard < public_push


def test_python_ci_installs_workflow_parser():
    """Workflow invariants need PyYAML even on a clean Python runner (#449)."""
    import shlex
    import yaml

    workflow = yaml.safe_load((REPO / '.github/workflows/test.yml').read_text())
    steps = workflow['jobs']['pytest']['steps']
    install = next(step['run'] for step in steps if step.get('name') == 'Install dependencies')
    assert 'pyyaml' in shlex.split(install.lower())


def test_python_ci_installs_hypothesis():
    """test_cas_pack_fuzz.py imports hypothesis at module level (#785).

    Without the install, collection of that module fails on a clean runner.
    """
    import shlex
    import yaml

    workflow = yaml.safe_load((REPO / '.github/workflows/test.yml').read_text())
    steps = workflow['jobs']['pytest']['steps']
    install = next(step['run'] for step in steps if step.get('name') == 'Install dependencies')
    assert 'hypothesis' in shlex.split(install.lower())


def test_iso_signing_has_swap_for_whole_iso_reads():
    """cosign reads the whole ISO into memory; the 16 GB runner needs swap."""
    workflow = (REPO / ".github/workflows/build-iso.yml").read_text()
    swap = workflow.index("- name: Add swap for ISO signing")
    assert "sudo swapon " in workflow[swap:workflow.index("cosign sign-blob")]
    assert swap < workflow.index("- name: Sign ISO (cosign keyless)")


def test_stale_publication_fails_after_alert_is_maintained():
    """A stale build must report red while still maintaining its alert."""
    workflow = (REPO / ".github/workflows/staleness-check.yml").read_text()
    marker = "- name: Block release readiness while publication is stale"
    gate = workflow.split(marker, 1)[1]
    assert "if: steps.stale.outputs.stale == 'true'" in gate
    assert "exit 1" in gate
    assert workflow.index("- name: Open or update stale-build alert") < workflow.index(marker)


def test_installer_is_built_in_without_a_flatpak_remote():
    """The installer comes from the digest-pinned OCI bundle, never from the
    tuna-os Flatpak remote (tunaos.org/flatpak), which TunaOS does not use."""
    assert re.search(r"ARG INSTALLER_OCI_DIGEST=sha256:[0-9a-f]{64}\n", CONTAINERFILE)
    assert f"ARG INSTALLER_REF=app/{INSTALLER_APP}/x86_64/master" in CONTAINERFILE
    assert "flatpak build-import-bundle --oci" in CONTAINERFILE
    assert "file:///installer-repo" in INSTALL_FLATPAKS
    assert "flatpak remote-delete --system --force installer-local" in INSTALL_FLATPAKS
    for path in [REPO / TARGET / "Containerfile", *sorted(q for q in SRC.rglob("*") if q.is_file())]:
        body = path.read_text(encoding="utf-8", errors="replace")
        assert "tunaos.org/flatpak" not in body, path
        assert "tuna-os.flatpakrepo" not in body, path


def test_image_installer_pins_one_tunaos_commit():
    """The called tunaOS workflow checks out its scripts by `tunaos_ref`, so a
    bump of only the `uses:` line runs the workflow with other scripts (#600)."""
    import yaml

    workflow = yaml.safe_load((REPO / ".github/workflows/image-installer.yml").read_text())
    job = workflow["jobs"]["e2e"]
    called, _, ref = job["uses"].partition("@")
    assert called == "tuna-os/tunaOS/.github/workflows/image-installer.yml"
    assert re.fullmatch(r"[0-9a-f]{40}", ref), ref
    assert job["with"]["tunaos_ref"] == ref
