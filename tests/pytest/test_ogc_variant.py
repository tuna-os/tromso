"""The OGC variant must stay pinned, separate and complete (docs/OGC.md).

Source inspection and small shell fixtures: no BuildStream, no network.
"""

import json
import os
import re
import subprocess
import textwrap
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
OGC = REPO / "elements" / "ogc"
GAMESCOPE = (OGC / "gamescope.bst").read_text()
MANIFEST = json.loads((REPO / "files/ogc/manifest.json").read_text())
LINUX = (OGC / "linux.bst").read_text()
DOC = (REPO / "docs/OGC.md").read_text()
WORKFLOW = (REPO / ".github/workflows/build-tromso-ogc.yml").read_text()
DEFAULT = (REPO / ".github/workflows/build-tromso-multirunner.yml").read_text()
FINAL = (REPO / ".github/workflows/build-final.yml").read_text()
JOBS = yaml.safe_load(WORKFLOW)["jobs"]
FINAL_JOBS = yaml.safe_load(FINAL)["jobs"]
DEFAULT_JOBS = yaml.safe_load(DEFAULT)["jobs"]
# The only jobs that can write anything, and only on main.
RELEASE_JOBS = {"publish", "sign_final"}

GAMESCOPE_REF = "4246b87f49d6116d5f863131dcc401fc52840644"
GAMESCOPE_OPTIONS = {
    "pipewire",
    "rt_cap",
    "drm_backend",
    "sdl2_backend",
    "avif_screenshots",
    "input_emulation",
    "enable_gamescope",
    "enable_gamescope_wsi_layer",
    "enable_openvr_support",
    "enable_tests",
    "enable_zenity",
    "benchmark",
}
BOOSTER_LINK_DEPENDS = {
    "kde/frameworks/breeze-icons.bst",
    "kde/frameworks/karchive.bst",
    "kde/frameworks/kcoreaddons.bst",
    "kde/frameworks/kglobalaccel.bst",
    "kde/frameworks/ki18n.bst",
    "kde/frameworks/kio.bst",
    "kde/frameworks/kjobwidgets.bst",
    "kde/frameworks/knotifications.bst",
    "kde/frameworks/kpackage.bst",
    "kde/frameworks/kservice.bst",
    "kde/frameworks/ksvg.bst",
    "kde/libs/libcanberra.bst",
    "kde/plasma/libplasma.bst",
    "kde/plasma/plasma-activities.bst",
    "kde-buildstream.bst:qt/qtdeclarative.bst",
    "kde-buildstream.bst:qt/qtsvg.bst",
    "kde-buildstream.bst:qt/qtwayland.bst",
}
GAMESCOPE_FALLBACKS = {"wlroots", "vkroots", "libliftoff", "glm", "stb"}
GAMESCOPE_PACKAGEFILES = {
    "subprojects/packagefiles/glm",
    "subprojects/packagefiles/stb",
}
GAMESCOPE_CONFIGURE_DEPENDS = {
    "freedesktop-sdk.bst:components/libavif.bst",
    "freedesktop-sdk.bst:components/libcap.bst",
    "freedesktop-sdk.bst:components/libdecor.bst",
    "freedesktop-sdk.bst:components/libdrm.bst",
    "freedesktop-sdk.bst:components/libei.bst",
    "freedesktop-sdk.bst:components/libinput.bst",
    "freedesktop-sdk.bst:components/libseat.bst",
    "freedesktop-sdk.bst:components/libxkbcommon.bst",
    "freedesktop-sdk.bst:components/pipewire.bst",
    "freedesktop-sdk.bst:components/pixman.bst",
    "freedesktop-sdk.bst:components/sdl2-compat.bst",
    "freedesktop-sdk.bst:components/systemd-libs.bst",
    "freedesktop-sdk.bst:components/vulkan-icd-loader.bst",
    "freedesktop-sdk.bst:components/wayland.bst",
    "freedesktop-sdk.bst:components/xorg-lib-x11.bst",
    "freedesktop-sdk.bst:components/xorg-lib-xcb.bst",
    "freedesktop-sdk.bst:components/xorg-lib-xcomposite.bst",
    "freedesktop-sdk.bst:components/xorg-lib-xcursor.bst",
    "freedesktop-sdk.bst:components/xorg-lib-xdamage.bst",
    "freedesktop-sdk.bst:components/xorg-lib-xext.bst",
    "freedesktop-sdk.bst:components/xorg-lib-xfixes.bst",
    "freedesktop-sdk.bst:components/xorg-lib-xi.bst",
    "freedesktop-sdk.bst:components/xorg-lib-xrender.bst",
    "freedesktop-sdk.bst:components/xorg-lib-xtst.bst",
    "freedesktop-sdk.bst:components/xorg-lib-xxf86vm.bst",
    "gnome-build-meta.bst:core-deps/libdisplay-info.bst",
    "gnome-build-meta.bst:core-deps/xorg-lib-xmu.bst",
    "ogc/libxres.bst",
    "ogc/luajit.bst",
}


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
    for name, job in JOBS.items():
        if name not in RELEASE_JOBS:
            assert "write" not in job.get("permissions", {}).values(), name
    assert yaml.safe_load(WORKFLOW)["permissions"] == {"contents": "read"}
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
        REPO / "patches/freedesktop-sdk-ogc/0001-mesa-Add-the-Open-Gaming-Collective-patches.patch"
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
    for e in ("mesa/mesa-extra", "ogc/wpctl", "components/xwayland"):
        assert e in patched
        assert e not in _job("userland")
    assert "needs: [kernel, userland]" in _job("boot_on_published_base")


def test_the_ogc_junction_patches_leave_the_keys_of_qt_alone():
    """A patch in the junction queue changes the cache key of each element above.

    qtbase builds against sdk.bst, and that reaches WirePlumber through
    xdg-desktop-portal. A patched wireplumber.bst gave Qt and KDE new keys, so
    the image job could not pull them from the default build and ran out of time
    (run 51481275313). Before you add an element here, compare the full keys of
    both flavors (docs/OGC.md).
    """
    patched = set()
    for patch in (REPO / "patches/freedesktop-sdk-ogc").glob("*.patch"):
        patched |= set(re.findall(r"^diff --git a/(elements/\S+)", patch.read_text(), re.MULTILINE))
    assert patched == {
        "elements/components/xwayland.bst",
        "elements/extensions/mesa/mesa.bst",
        "elements/extensions/mesa/mesa-extra.bst",
    }


def test_the_patched_wpctl_replaces_only_the_one_of_the_junction():
    wpctl = (OGC / "wpctl.bst").read_text()
    assert "path: patches/ogc-wireplumber" in wpctl
    assert list((REPO / "patches/ogc-wireplumber").glob("*.patch"))
    # A runtime dependency is staged first, so this wpctl wins the overlap.
    depends = wpctl.split("\ndepends:\n", 1)[1].split("\n\n", 1)[0]
    assert "- freedesktop-sdk.bst:components/wireplumber.bst" in depends
    assert "- '%{bindir}/wpctl'" in wpctl
    install = wpctl.split("  install-commands:\n", 1)[1].split("\nsources:", 1)[0]
    assert re.findall(r"%\{install-root\}[^' \n]*", install) == ["%{install-root}%{bindir}"]
    assert "- ogc/wpctl.bst\n" in (OGC / "deps.bst").read_text()
    assert "- patches/ogc-wireplumber/**\n" in WORKFLOW
    # The policy step of the full image proves which wpctl it has.
    message = "is disabled when run from Steam"
    patch = next((REPO / "patches/ogc-wireplumber").glob("*.patch")).read_text()
    assert message in patch
    assert f"sudo grep -qa '{message}' \"$mnt/usr/bin/wpctl\"" in _job("image")


def _boot_step(name, job="boot_on_published_base"):
    """The shell script of one step of a job."""
    steps = re.split(r"(?m)^      - ", _job(job))
    (step,) = [t for t in steps if t.startswith(f"name: {name}\n")]
    block = step.split("        run: |\n", 1)[1]
    return textwrap.dedent("".join(re.findall(r"(?m)^(?:          .*)?\n", block)))


def test_boot_job_downloads_only_the_cas_that_it_uses():
    body = _job("boot_on_published_base")
    downloads = re.findall(
        r"uses: actions/download-artifact@.*\n        with:\n((?:          .*\n)+)", body
    )
    assert [textwrap.dedent(d) for d in downloads] == [
        f"name: {name}\npath: extra-cas/{name}\n"
        for name in ("ogc-kernel-cas", "ogc-userland-cas")
    ]


def test_boot_job_frees_the_cas_between_the_last_bst_call_and_the_compose():
    body = _job("boot_on_published_base")
    free = body.index("rm -rf /cache/cas /cache/artifacts /cache/sources")
    assert body.rindex("just bst ") < free < body.index("podman build ")
    # The evidence upload reads the BuildStream logs.
    assert "/cache/logs" not in body


REPORTED_STEPS = {
    "Compose the test image": "logs/compose.log",
    "Boot it": "logs/boot-step.log",
}


def _run_boot_step(name, tree, sudo):
    """Run a step as the runner does (`bash -e`), with a stub for sudo."""
    stubs = tree / "stubs"
    stubs.mkdir()
    (stubs / "sudo").write_text("#!/bin/bash\n" + sudo)
    (stubs / "sudo").chmod(0o755)
    (tree / "parts").mkdir()
    summary = tree / "summary.md"
    summary.touch()
    env = {
        **os.environ,
        "PATH": f"{stubs}:{os.environ['PATH']}",
        "GITHUB_STEP_SUMMARY": str(summary),
    }
    result = subprocess.run(
        ["bash", "-e", "-c", _boot_step(name)],
        cwd=tree, env=env, capture_output=True, text=True, check=False,
    )
    return result, (tree / REPORTED_STEPS[name]).read_text(), summary.read_text()


@pytest.mark.parametrize("name", REPORTED_STEPS)
def test_a_failed_boot_job_step_reports_its_error(name, tmp_path):
    # Only the first command fails: a later success must not hide it.
    sudo = (
        "[ -e failed ] && exit 0\n"
        "touch failed\n"
        "for i in $(seq 200); do echo \"line $i\"; done\n"
        "echo 'disk 100% full' >&2\n"
        "exit 7\n"
    )
    result, log, summary = _run_boot_step(name, tmp_path, sudo)
    assert result.returncode == 7
    assert log.endswith("line 200\ndisk 100% full\n")
    assert log in result.stdout
    assert "Filesystem" in result.stdout

    (error,) = [t for t in result.stdout.splitlines() if t.startswith("::error::")]
    assert "exit 7" in error
    tail = "%0A".join([f"line {i}" for i in range(182, 201)] + ["disk 100%25 full"])
    assert f"%0A{tail}" in error
    assert "line 181%0A" not in error

    assert "line 52\n" in summary and "disk 100% full" in summary
    assert "line 51\n" not in summary


@pytest.mark.parametrize("name", REPORTED_STEPS)
def test_a_good_boot_job_step_reports_no_error(name, tmp_path):
    result, log, summary = _run_boot_step(name, tmp_path, 'echo "ran $*"\n')
    assert result.returncode == 0, result.stderr
    assert "ran " in log
    assert "::error::" not in result.stdout
    assert summary == ""


def test_unpack_deletes_each_archive_before_the_next_one(tmp_path):
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    (stubs / "zstd").write_text("#!/bin/bash\nls extra-cas/*/*.tar.zst >>seen\necho >>seen\n")
    (stubs / "tar").write_text("#!/bin/bash\ncat >/dev/null\n")
    for stub in stubs.iterdir():
        stub.chmod(0o755)
    archives = [f"extra-cas/{part}/{part}.tar.zst" for part in ("a", "b")]
    for archive in archives:
        (tmp_path / archive).parent.mkdir(parents=True)
        (tmp_path / archive).touch()
    subprocess.run(
        ["bash", "-e", "-c", _boot_step("Unpack the kernel and the userland")],
        cwd=tmp_path, check=True,
        env={**os.environ, "HOME": str(tmp_path), "PATH": f"{stubs}:{os.environ['PATH']}"},
    )
    seen = (tmp_path / "seen").read_text().split("\n\n")
    assert seen == ["\n".join(archives), archives[1], ""]


def test_compose_frees_the_parts_and_the_base_after_the_build(tmp_path):
    _, log, _ = _run_boot_step("Compose the test image", tmp_path, 'echo "ran $*"\n')
    order = [
        log.index(f"ran {command}")
        for command in ("podman build ", "rm -rf parts", "podman rmi ghcr.io/", "podman run ")
    ]
    assert order == sorted(order)


def test_compose_keeps_the_directory_modes_of_the_image(tmp_path):
    """`cp -a part/. /` also copies the mode of the part's top directories. With
    a closed / or /etc, service users could not read /etc/resolv.conf (#550)."""
    compose = _boot_step("Compose the test image")
    (body,) = re.findall(r"(?m)^RUN (stat (?:.*\\\n)+.*)$", compose)

    root = tmp_path / "root"
    modes = {".": 0o755, "etc": 0o751, "usr": 0o755, "var": 0o775}
    part = root / "tmp/parts/config"
    for name in modes:
        (root / name).mkdir(exist_ok=True)
        (part / name).mkdir(parents=True, exist_ok=True)
    (root / "usr/lib/modules/1.0").mkdir(parents=True)
    (root / "usr/lib/os-release").write_text('IMAGE_NAME="tromso"\nIMAGE_FLAVOR="main"\n')
    (part / "etc/new.conf").write_text("new\n")
    for name, mode in modes.items():
        (root / name).chmod(mode)
        (part / name).chmod(0o700)

    stubs = tmp_path / "stubs"
    stubs.mkdir()
    for tool in ("ldconfig", "depmod"):
        (stubs / tool).write_text("#!/bin/sh\n")
        (stubs / tool).chmod(0o755)
    # Each absolute path of the command goes below the temporary root.
    body = re.sub(r"(?<=[\s<>])/", f"{root}/", body)
    result = subprocess.run(
        ["sh", "-c", body],
        env={**os.environ, "PATH": f"{stubs}:{os.environ['PATH']}"},
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert (root / "etc/new.conf").read_text() == "new\n"
    release = (root / "usr/lib/os-release").read_text()
    assert release == 'IMAGE_NAME="tromso-ogc"\nIMAGE_FLAVOR="ogc"\n'
    assert {name: (root / name).stat().st_mode & 0o7777 for name in modes} == modes


def test_a_change_of_a_gate_script_starts_the_workflow():
    paths = WORKFLOW.split("    paths:\n", 1)[1].split("  workflow_dispatch:", 1)[0]
    boot_test = (REPO / "scripts/ogc-boot-test.sh").read_text()
    used = set(re.findall(r"scripts/[\w.-]+", WORKFLOW.split("\njobs:\n", 1)[1]))
    used |= {f"scripts/{s}" for s in re.findall(r'\$\(dirname "\$0"\)/([\w.-]+)', boot_test)}
    # The CAS transport is shared with the default build. A change of it alone
    # does not justify the hours of a kernel build.
    used -= {
        "scripts/cas-restore-stream.sh",
        "scripts/cas-pack-artifacts.py",
        "scripts/one-machine-build.sh",
    }
    assert {"scripts/ogc-boot-test.sh", "scripts/signed-update-ssh-credentials.sh"} <= used
    assert used <= set(re.findall(r"(?m)^      - (scripts/\S+)$", paths))


def test_every_bst_build_step_handles_timeout_exit_code():
    for job in ("kernel", "userland", "patched", "boot_on_published_base", "image"):
        body = _job(job)
        assert not re.search(r"^\s+timeout \d+m just bst", body, re.M)
        assert "bst_build " in body
        assert '-eq 124' in body and "timed out after" in body
        assert "df -h /" in body and "GITHUB_STEP_SUMMARY" in body


def _has_locked_oras(text, lock):
    """Whether `text` pins setup-oras to a commit that actions.lock records."""
    locked = lock["workflows"][".github/workflows/build-tromso-ogc.yml"]
    return any(
        ref in locked and lock["dependencies"][ref]["commit"] == f"sha1-{sha}"
        for ref, sha in re.findall(r"(oras-project/setup-oras@([0-9a-f]{40}))\b", text)
    )


def test_the_oras_pin_follows_the_lockfile_not_one_release():
    """A Renovate bump moves the SHA and actions.lock together (#771)."""
    sha, other = "a" * 40, "b" * 40
    ref = f"oras-project/setup-oras@{sha}"
    lock = {"workflows": {".github/workflows/build-tromso-ogc.yml": [ref]},
            "dependencies": {ref: {"commit": f"sha1-{sha}"}}}
    assert _has_locked_oras(f"uses: {ref}  # v9.9.9", lock)
    assert not _has_locked_oras("uses: oras-project/setup-oras@v9.9.9", lock)
    assert not _has_locked_oras(f"uses: oras-project/setup-oras@{other}", lock)
    lock["dependencies"][ref]["commit"] = f"sha1-{other}"
    assert not _has_locked_oras(f"uses: {ref}", lock)


def test_every_cas_restore_has_oras_and_packages_read():
    lock = yaml.safe_load((REPO / ".github/workflows/actions.lock").read_text())
    for job in ("kernel", "userland", "patched", "boot_on_published_base"):
        body = _job(job)
        restore = body.index("scripts/cas-restore-stream.sh")
        before = body[:restore]
        assert _has_locked_oras(before, lock), job
        assert "oras login ghcr.io" in before, job
        assert "packages: read" in body, job
        assert "command -v oras" in body and "::error::oras is not installed" in body, job


def test_the_kernel_image_is_installed_under_modules():
    assert re.search(r"%\{indep-libdir\}/modules/\$\(make -s kernelrelease\)/vmlinuz", LINUX)
    assert "install -Dm644" in LINUX


def test_every_job_reads_the_whole_bst_error_and_keeps_the_task_logs():
    for job in ("kernel", "userland", "patched", "boot_on_published_base", "image"):
        body = _job(job)
        flags = re.findall(r"BST_FLAGS: (.*)", body)
        assert flags, job
        for f in flags:
            assert "--error-lines 400" in f and "--message-lines 400" in f, job
        assert "~/.cache/buildstream/logs" in body, job
        assert "last 300 lines of the task log" in body, job


def test_gamescope_options_and_subprojects_match_pinned_source():
    """Keep local Meson configuration aligned with the pinned upstream tree."""
    assert GAMESCOPE_REF in GAMESCOPE
    meson_local = re.search(
        r"(?ms)^  meson-local: >-\n((?:^    .*\n)+)", GAMESCOPE
    ).group(1)
    options = set(re.findall(r"(?:^|\s)-D([A-Za-z0-9_-]+)=", meson_local))
    assert options == {
        "drm_backend",
        "rt_cap",
        "sdl2_backend",
        "pipewire",
        "input_emulation",
        "avif_screenshots",
        "enable_openvr_support",
        "enable_tests",
        "benchmark",
    }
    assert options <= GAMESCOPE_OPTIONS

    fallback_entries = set(
        ",".join(re.findall(r"--force-fallback-for=([^\s]+)", meson_local)).split(",")
    )
    assert fallback_entries == GAMESCOPE_FALLBACKS

    packagefile_sources = set(
        re.findall(r"\bcp\s+-r\s+(subprojects/packagefiles/[^/\s]+)/\.", GAMESCOPE)
    )
    assert packagefile_sources == GAMESCOPE_PACKAGEFILES
    assert "CPATH: '%{build-root}/vulkan-headers-new/include'" in GAMESCOPE
    assert "directory: vulkan-headers-new" in GAMESCOPE
    assert (
        "ln -sfn %{includedir}/spirv "
        "thirdparty/SPIRV-Headers/include/spirv"
    ) in GAMESCOPE


def test_gamescope_configure_dependencies_are_in_build_depends():
    """The listing convention of AGENTS.md: a configure dependency is also in
    build-depends.

    BuildStream stages the entries under `depends:` for the build too, so this
    test does not prove that Meson could not find them.
    """
    block = GAMESCOPE.split("\ndepends:", 1)[0].split("build-depends:\n", 1)[1]
    build_depends = set(re.findall(r"^- (.+)$", block, re.MULTILINE))
    assert GAMESCOPE_CONFIGURE_DEPENDS <= build_depends


def test_booster_link_dependencies_are_in_build_depends():
    """The linker resolves the symbols of the libraries behind libtaskmanager.

    libtaskmanager comes from plasma-workspace.bst, which declares no runtime
    dependencies. BuildStream therefore stages none of these libraries for the
    booster unless the booster lists them itself, and the link of
    foreground_booster stops with undefined references (KService::exec).
    """
    booster = (OGC / "plasma-foreground-booster-dmemcg.bst").read_text()
    block = booster.split("\ndepends:", 1)[0].split("build-depends:\n", 1)[1]
    build_depends = set(re.findall(r"^- (.+)$", block, re.MULTILINE))
    assert BOOSTER_LINK_DEPENDS <= build_depends


def test_gamescope_version_does_not_need_git():
    """The sandbox has no git, so the version must come from the pinned tag."""
    configure = GAMESCOPE.split("  configure-commands:\n", 1)[1].split(
        "  install-commands:\n", 1
    )[0]
    tag = re.search(
        r"^# Tag (\S+) of OpenGamingCollective/gamescope", GAMESCOPE, re.MULTILINE
    ).group(1)

    replacement = re.search(
        r"""sed -i "s\|\^vcs_tag = run_command\(\.\*\|vcs_tag = '([^']+)'\|" """
        r"src/meson\.build",
        configure,
    )
    assert replacement, "configure-commands must replace the git call"
    assert replacement.group(1) == tag

    before = (
        'grep -qxF "vcs_tag = run_command(vcs_tag_cmd, check: false)'
        '.stdout().strip()" src/meson.build'
    )
    after = f"""grep -qxF "vcs_tag = '{tag}'" src/meson.build"""
    assert before in configure[: replacement.start()]
    assert after in configure[replacement.end() :]


def run_gamescope_version_commands(tree, vcs_tag_line):
    """Run the version commands of the element on a src/meson.build."""
    configure = GAMESCOPE.split("  configure-commands:\n", 1)[1].split(
        "  install-commands:\n", 1
    )[0]
    blocks = re.findall(r"(?m)^    - \|\n((?:^      .*\n)+)", configure)
    (block,) = [b for b in blocks if "vcs_tag" in b]
    meson_build = tree / "src" / "meson.build"
    meson_build.parent.mkdir()
    meson_build.write_text(
        "vcs_tag_cmd = ['git', 'describe', '--always', '--tags', '--dirty=+']\n"
        f"{vcs_tag_line}\n"
        "version_tag = vcs_tag + ' (' + compiler_name + ')'\n"
    )
    # BuildStream runs each command as `sh -c -e <command>`.
    result = subprocess.run(
        ["sh", "-c", "-e", textwrap.dedent(block)], cwd=tree, check=False
    )
    return result.returncode, meson_build.read_text().splitlines()


def test_gamescope_version_commands_replace_only_the_git_call(tmp_path):
    # The line of src/meson.build at GAMESCOPE_REF.
    code, lines = run_gamescope_version_commands(
        tmp_path, "vcs_tag = run_command(vcs_tag_cmd, check: false).stdout().strip()"
    )
    tag = re.search(r"(?m)^# Tag (\S+) of OpenGamingCollective/gamescope", GAMESCOPE)
    assert code == 0
    assert lines == [
        "vcs_tag_cmd = ['git', 'describe', '--always', '--tags', '--dirty=+']",
        f"vcs_tag = '{tag.group(1)}'",
        "version_tag = vcs_tag + ' (' + compiler_name + ')'",
    ]


def test_gamescope_sandbox_has_the_tools_of_the_version_commands():
    """The meson stack has bash and coreutils only. Run 51079012226 stopped
    with `grep: command not found`."""
    build_depends = GAMESCOPE.split("build-depends:\n", 1)[1].split("\ndepends:\n", 1)[0]
    for tool in ("grep", "sed"):
        assert f"- freedesktop-sdk.bst:components/{tool}.bst\n" in build_depends + "\n", tool


def test_gamescope_version_commands_fail_when_upstream_changes_the_line(tmp_path):
    changed = "vcs_tag = run_command(vcs_tag_cmd, check: true).stdout().strip()"
    code, lines = run_gamescope_version_commands(tmp_path, changed)
    assert code != 0
    assert changed in lines


def test_the_image_job_composes_checks_and_boots_the_full_image():
    body = _job("image")
    assert "needs: [kernel, userland, patched]" in body
    for part in ("ogc-kernel-cas", "ogc-userland-cas", "ogc-patched-cas"):
        assert f"name: {part}\n" in body, part
    order = [
        body.index(text)
        for text in (
            "just generate-image-version",
            "scripts/one-machine-build.sh pull",
            "bst_build 240 ogc-image.log oci/tromso.bst",
            "just bst artifact checkout oci/tromso.bst",
            "rm -rf /cache/cas /cache/artifacts /cache/sources",
            "just export",
            "just verify-image",
            "scripts/check-ogc-image.py",
            "scripts/ogc-boot-test.sh localhost/tromso-ogc:latest",
        )
    ]
    assert order == sorted(order)
    # Every part of the variant is in this image: nothing is left out.
    assert "--not" not in body
    # The caches and the exported image have different names.
    assert "IMAGE_NAME: tromso\n" in body
    assert "BUILD_IMAGE_NAME: tromso-ogc\n" in body


FETCH_ERROR = "spectacle.bst: failed to fetch: unexpected http resp 403"
# The tar, zip and remote sources have another message than git_repo and cargo2.
DOWNLOAD_ERROR = (
    "FAILURE tar source at ogc/linux.bst [line 3 column 2]: Error mirroring "
    "https://cdn.kernel.org/x.tar.xz: <urlopen error [Errno 111] Connection refused>"
)


def _run_image_build(tree, attempts, waits="0 0"):
    """Run the image build. `attempts` has the exit code and the log line of
    each bst call. Returns the result, the number of calls and the summary."""
    stubs = tree / "stubs"
    stubs.mkdir()
    for i, (code, line) in enumerate(attempts, 1):
        (stubs / f"code.{i}").write_text(str(code))
        (stubs / f"line.{i}").write_text(line + "\n")
    # Called as: just bst --log-file /src/logs/<name> build <element>
    (stubs / "just").write_text(
        "#!/bin/bash\n"
        f"cd '{stubs}'\n"
        "echo \"$*\" >>calls\n"
        "n=$(wc -l <calls)\n"
        "cp \"line.$n\" \"../logs/${3##*/}\"\n"
        "exit \"$(cat \"code.$n\")\"\n"
    )
    (stubs / "just").chmod(0o755)
    summary = tree / "summary.md"
    summary.touch()
    result = subprocess.run(
        ["bash", "-e", "-c", _boot_step("Build the image", "image")],
        cwd=tree, capture_output=True, text=True, check=False, timeout=30,
        env={
            **os.environ,
            "HOME": str(tree),
            "PATH": f"{stubs}:{os.environ['PATH']}",
            "GITHUB_STEP_SUMMARY": str(summary),
            "FETCH_RETRY_WAITS": waits,
        },
    )
    calls = (stubs / "calls").read_text().splitlines()
    return result, len(calls), summary.read_text()


@pytest.mark.parametrize("message", [FETCH_ERROR, DOWNLOAD_ERROR], ids=["git", "download"])
def test_the_image_build_retries_a_fetch_failure(message, tmp_path):
    result, calls, summary = _run_image_build(tmp_path, [(255, message), (0, "built")])
    assert result.returncode == 0, result.stderr
    assert calls == 2
    assert result.stdout.count("::warning::") == 1
    assert "::error::" not in result.stdout
    assert summary == ""
    # The log of the failed attempt is still there.
    logs = tmp_path / "logs"
    assert (logs / "ogc-image.log").read_text() == message + "\n"
    assert (logs / "ogc-image.attempt2.log").read_text() == "built\n"


def test_the_image_build_stops_after_three_fetch_failures(tmp_path):
    attempts = [(255, f"{FETCH_ERROR} #{i}") for i in range(1, 5)]
    result, calls, summary = _run_image_build(tmp_path, attempts)
    assert result.returncode == 255
    assert calls == 3
    assert result.stdout.count("::warning::") == 2
    assert "::error::bst failed (exit 255)" in result.stdout
    assert f"{FETCH_ERROR} #3" in summary
    assert len(list((tmp_path / "logs").iterdir())) == 3


@pytest.mark.parametrize(
    ("code", "line", "error"),
    [
        (255, "FAILURE kwin.bst: build failed", "::error::bst failed (exit 255)"),
        # BuildStream repeated a download itself, with success. The build failed.
        (255, "FAILURE Try #1 failed, retrying\nFAILURE kwin.bst: build failed",
         "::error::bst failed (exit 255)"),
        (124, FETCH_ERROR, "::error::ogc-image.log timed out after 240 minutes"),
    ],
    ids=["build failure", "build failure after a good download", "timeout"],
)
def test_the_image_build_does_not_retry_other_failures(code, line, error, tmp_path):
    result, calls, summary = _run_image_build(tmp_path, [(code, line), (0, "built")])
    assert result.returncode == code
    assert calls == 1
    assert "::warning::" not in result.stdout
    assert error in result.stdout and error in summary


def test_the_image_build_does_not_wait_past_its_time_budget(tmp_path):
    result, calls, _ = _run_image_build(
        tmp_path, [(255, FETCH_ERROR), (0, "built")], waits="14400 0"
    )
    assert result.returncode == 255
    assert calls == 1


def test_the_fetch_retry_waits_are_60_and_300_seconds():
    assert "${FETCH_RETRY_WAITS:-60 300}" in _job("image")


def test_no_other_job_publishes_anything():
    """Pull requests run these jobs only: publish and sign are gated to main."""
    for name, job in JOBS.items():
        if name in RELEASE_JOBS:
            continue
        text = yaml.safe_dump(job)
        for command in ("podman push", "buildah push", "skopeo copy", "oras push", "cosign",
                        "id-token", "one-machine-build.sh watch", "secrets.", "secrets:"):
            assert command not in text, f"{name}: {command}"
        assert "write" not in job.get("permissions", {}).values(), name
    calls = {name: job["uses"] for name, job in JOBS.items() if "uses" in job}
    assert calls == {
        "plain_install": "$/.github/workflows/test-plain-install.yml",
        "luks_install": "$/.github/workflows/test-luks-install.yml",
        "publish": "$/.github/workflows/build-final.yml",
    }
    for job in ("plain_install", "luks_install"):
        assert JOBS[job]["permissions"] == {"contents": "read", "actions": "read"}, job


def test_publish_runs_on_main_only_and_after_the_boot_gate():
    job = JOBS["publish"]
    assert job["needs"] == ["kernel", "userland", "patched", "image"]
    # No status function: a failed or skipped need skips the publish.
    assert " ".join(job["if"].split()) == (
        "github.ref == 'refs/heads/main' && "
        "(github.event_name == 'schedule' || github.event_name == 'workflow_dispatch')"
    )
    assert job["with"] == {
        "image_name": "tromso-ogc",
        "bst_options": "-o flavor ogc",
        "extra_cas_artifacts": "ogc-kernel-cas ogc-userland-cas ogc-patched-cas",
        "architecture": "x86_64",
        "runner": "ubuntu-24.04",
        "channel_ownership": True,
        "final_target": "oci/tromso.bst",
        "matrix_keys": "[]",
        "cache_keys": "{}",
        "push_image": True,
        "skip_cas_merge": True,
    }
    assert job["secrets"] == {
        name: f"${{{{ secrets.{name} }}}}" for name in ("TUNAOS_SB_KEY", "TUNAOS_SB_CERT")
    }
    assert job["permissions"] == {
        "contents": "read", "packages": "write", "security-events": "write",
    }


def _sign_step(job, name):
    (step,) = [s for s in job["steps"] if s.get("name") == name]
    return step


def test_signing_is_that_of_the_default_image():
    job = JOBS["sign_final"]
    assert job["needs"] == "publish"
    assert "needs.publish.result == 'success'" in job["if"]
    assert "needs.publish.outputs.digest != ''" in job["if"]
    assert job["environment"] == "release"
    assert job["permissions"] == {"contents": "read", "packages": "write", "id-token": "write"}
    assert job["env"]["IMAGE_NAME"] == "tromso-ogc"
    for name in ("Sign image (cosign keyless)", "Sign image (cosign key)"):
        step = _sign_step(job, name)
        assert step["run"] == _sign_step(DEFAULT_JOBS["sign_final"], name)["run"]
        assert step["env"]["IMAGE_DIGEST"] == "${{ needs.publish.outputs.digest }}"
    # No checkout, no release candidate: stable promotion does not see it.
    text = yaml.safe_dump(job)
    for word in ("actions/checkout", "upload-artifact", "release-candidate"):
        assert word not in text, word


def test_signing_fails_without_the_private_key(tmp_path):
    cosign = tmp_path / "cosign"
    cosign.write_text("#!/bin/sh\nexit 0\n")
    cosign.chmod(0o755)
    result = subprocess.run(
        ["bash", "-e", "-c", _sign_step(JOBS["sign_final"], "Sign image (cosign key)")["run"]],
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}",
             "COSIGN_PRIVATE_KEY": "", "IMAGE_DIGEST": "sha256:example"},
        capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0
    assert "COSIGN_PRIVATE_KEY is required" in result.stderr


def _final_step(name):
    return _sign_step(FINAL_JOBS["build"], name)


def test_the_cas_merge_is_off_only_on_request():
    inputs = yaml.safe_load(FINAL)[True]["workflow_call"]["inputs"]
    assert inputs["skip_cas_merge"]["default"] is False
    assert "!inputs.skip_cas_merge" in _final_step("Download and Merge CAS Chunks")["if"]
    for name in ("Restore the junction sources", "Pull every element GHCR has"):
        assert _final_step(name)["if"] == (
            "inputs.one_machine_runner != '' || inputs.skip_cas_merge"
        ), name
    names = [step.get("name") for step in FINAL_JOBS["build"]["steps"]]
    assert names.index("Generate image version") < names.index("Pull every element GHCR has")
    assert names.index("Pull every element GHCR has") < names.index("Build Final Target")
    # The default callers keep the merge.
    assert "skip_cas_merge" not in DEFAULT


@pytest.mark.parametrize(("runner", "calls"), [("", ["pull"]), ("big", ["pull", "watch"])])
def test_only_the_large_machine_pushes_elements(runner, calls, tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "one-machine-build.sh").write_text('#!/bin/sh\necho "$1 $IMAGE_NAME" >>calls\n')
    (scripts / "one-machine-build.sh").chmod(0o755)
    (tmp_path / "oras").write_text("#!/bin/sh\n")
    (tmp_path / "oras").chmod(0o755)
    step = _final_step("Pull every element GHCR has")
    # The variant pulls the elements of the default image.
    assert step["env"]["IMAGE_NAME"] == "${{ env.CACHE_IMAGE }}"
    assert step["env"]["ONE_MACHINE_RUNNER"] == "${{ inputs.one_machine_runner }}"
    subprocess.run(
        ["bash", "-e", "-c", step["run"]], cwd=tmp_path, check=True,
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}",
             "IMAGE_NAME": "tromso", "ONE_MACHINE_RUNNER": runner},
    )
    assert (tmp_path / "calls").read_text().splitlines() == [f"{c} tromso" for c in calls]


def test_the_parts_unpack_into_an_empty_cache_one_by_one(tmp_path):
    """Without the CAS merge, no earlier step makes the cache directory."""
    names = ("ogc-kernel-cas", "ogc-userland-cas")
    for name in names:
        (tmp_path / "extra-cas" / name).mkdir(parents=True)
        (tmp_path / "extra-cas" / name / f"{name}.tar.zst").touch()
    (tmp_path / "zstd").write_text("#!/bin/bash\nls extra-cas/*/*.tar.zst >>seen\necho >>seen\n")
    (tmp_path / "tar").write_text('#!/bin/bash\n[ -d "${@: -1}" ] && cat >/dev/null\n')
    for stub in ("zstd", "tar"):
        (tmp_path / stub).chmod(0o755)
    subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c",
         _final_step("Unpack the CAS artifacts of this run")["run"]],
        cwd=tmp_path, check=True,
        env={**os.environ, "HOME": str(tmp_path), "EXTRA_CAS": " ".join(names),
             "PATH": f"{tmp_path}:{os.environ['PATH']}"},
    )
    seen = (tmp_path / "seen").read_text().split("\n\n")
    assert [block.count(".tar.zst") for block in seen if block] == [2, 1]


def test_the_published_variant_passes_the_checks_of_the_image_job():
    # `just lint` takes the image name from this variable.
    assert _final_step("Verify + lint")["env"]["BUILD_IMAGE_NAME"] == "${{ inputs.image_name }}"
    verify = _final_step("Verify the OGC parts")["run"]
    assert "sudo grep -qa 'is disabled when run from Steam' \"$mnt/usr/bin/wpctl\"" in verify
    assert " skopeo" in _final_step("Boot the OGC image")["run"]


def test_the_document_names_the_signed_image():
    assert "build-tromso-ogc\\.yml@refs/heads/main$" in (REPO / "README.md").read_text()
    assert "- [x] Publish and sign the image" in DOC
    assert "actions/runs/51841273253" in DOC


@pytest.mark.parametrize(
    ("name", "broken"),
    [
        ("Check out the artifact and free the CAS", "just"),
        ("Check out the artifact and free the CAS", "podman"),
        ("Export the image", "just"),
        ("Run the image policy tests", "just"),
        ("Run the image policy tests", "sudo"),
        ("Boot the image", "sudo"),
    ],
)
def test_a_failed_image_step_fails_and_the_report_shows_its_error(name, broken, tmp_path):
    """`tee` must not hide the exit code, and the annotation has the last lines."""
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    for tool in ("just", "sudo", "podman"):
        # The checkout makes this directory. Only the first call of the broken
        # tool fails: a later success must not hide it.
        (stubs / tool).write_text(
            "#!/bin/bash\nmkdir -p .build-out\n"
            f"[ {tool} != {broken} ] || [ -e failed ] && exit 0\ntouch failed\n"
            "echo 'disk 100% full' >&2\nexit 7\n"
        )
        (stubs / tool).chmod(0o755)
    (tmp_path / "logs").mkdir()
    old = tmp_path / "logs/ogc-image.log"
    old.write_text("the build log\n")
    os.utime(old, (0, 0))
    summary = tmp_path / "summary.md"
    env = {
        **os.environ,
        "PATH": f"{stubs}:{os.environ['PATH']}",
        "GITHUB_STEP_SUMMARY": str(summary),
    }

    def run(step):
        return subprocess.run(
            ["bash", "-e", "-c", _boot_step(step, "image")],
            cwd=tmp_path, env=env, capture_output=True, text=True, check=False,
        )

    assert run(name).returncode == 7
    report = run("Report the error")
    assert report.returncode == 0, report.stderr
    (error,) = [t for t in report.stdout.splitlines() if t.startswith("::error::")]
    assert "disk 100%25 full" in error and "the build log" not in error
    assert "disk 100% full" in summary.read_text()


def test_the_manifest_has_the_real_name_of_the_foreground_booster():
    """CMakeLists.txt at the pinned ref installs the target foreground_booster,
    and its systemd unit starts that name."""
    booster = (OGC / "plasma-foreground-booster-dmemcg.bst").read_text()
    assert "ref: 295961729f8eccbbbd2b81af12f04291318225fa" in booster
    assert "usr/bin/foreground_booster" in MANIFEST["files"]
    assert "usr/bin/plasma-foreground-booster" not in MANIFEST["files"]
    assert "--not usr/bin/foreground_booster " in _job("boot_on_published_base")


CONFIG = REPO / "files/ogc/config"
SESSION = CONFIG / "usr/share/wayland-sessions/steam-gamescope.desktop"


def test_the_manifest_lists_every_config_file():
    """check-ogc-image.py sees only what the manifest names."""
    shipped = {p.relative_to(CONFIG).as_posix() for p in CONFIG.rglob("*") if p.is_file()}
    assert shipped - set(MANIFEST["files"]) == set()


def test_the_handheld_session_needs_no_native_steam():
    """The image has no 32-bit userspace, so Steam is the Flatpak."""
    entry = dict(
        line.split("=", 1) for line in SESSION.read_text().splitlines() if "=" in line
    )
    compositor, client = entry["Exec"].split(" -- ")
    assert compositor.split() == ["gamescope", "--steam"]
    assert client.split()[:3] == ["flatpak", "run", "com.valvesoftware.Steam"]
    # SDDM hides the entry until the preinstall service has installed Steam.
    assert entry["TryExec"] == "/var/lib/flatpak/exports/bin/com.valvesoftware.Steam"
    assert "com.valvesoftware.Steam" in (OGC / "config.bst").read_text()


def test_plasma_is_the_default_without_a_last_session():
    """Without a last session, SDDM selects the first entry by name. Nothing in
    the variant may select a session or log a user in."""
    assert SESSION.name > "plasma.desktop"
    for path in CONFIG.rglob("*"):
        assert "sddm" not in path.name.lower() and "sddm" not in path.parent.name.lower(), path


def test_the_way_back_to_plasma_names_the_session_menu():
    """SDDM preselects the last session, so a new login alone starts gamescope
    again. The limit must be in each place that calls Plasma the default."""
    section = DOC.split("\n## Handheld parts\n", 1)[1].split("\n## ", 1)[0]
    (way_back,) = [p for p in section.split("\n\n") if "go back to Plasma" in " ".join(p.split())]
    way_back = " ".join(way_back.split())
    assert "select Plasma in the session menu" in way_back
    assert "preselects the last session" in way_back
    comment = " ".join(
        line.lstrip("# ") for line in SESSION.read_text().splitlines() if line.startswith("#")
    )
    assert "no last session" in comment
    for text in (" ".join(section.split()), comment):
        assert "Plasma stays the default" not in text


def test_the_document_records_the_handheld_choice():
    section = DOC.split("\n## Handheld parts\n", 1)[1].split("\n## ", 1)[0]
    for name in ("steam-gamescope.desktop", "65-ogc-memory.conf", "ogc-steaminput.conf"):
        assert f"`{name}`" in section, name
        assert any(f.endswith(f"/{name}") for f in MANIFEST["files"]), name
    assert "not tested on a real device" in " ".join(section.split())
