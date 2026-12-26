"""How the bootc front reads deployments (files/aurora/bootbin), over a stand-in.

tunaOS tests the front against Aurora's real updater
(tests/aurora_updater/bootbin.py). These cases cover what the front refuses.
"""

import importlib.util
import pathlib
import subprocess
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "aurora_front", ROOT / "files/aurora/bootbin/aurora-bootbin/aurora_bootbin.py"
)
front = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(front)

BOOTED, OTHER = "b" * 128, "a" * 128
RELEASE = "7.3.0-aurora"


class Refused(Exception):
    pass


BC = types.SimpleNamespace(Refused=Refused, subprocess=subprocess, aura_tag=lambda data: b"aura" in data or None)


class Base:
    def __init__(self, root, env):
        self.root, self.env = root, env

    def path(self, path):
        return self.root / str(path).lstrip("/")

    def validate_version(self, version):
        pass

    def generation(self, key):
        marker = self.path(f"/usr/lib/modules/{key}/dtb-abi")
        return int(marker.read_text()) if marker.is_file() else 1

    def plan(self):
        return "planned"

    def target(self):
        return self.root / "esp/boot.bin"

    def aura_path(self):
        return self.root / "aura.bin"

    def apply(self):
        return "applied"


def write(root, name, text=""):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def composefs_root(root):
    write(root, "proc/cmdline", f"composefs={BOOTED} rw\n")
    write(root, "proc/self/mountinfo", f"30 1 0:28 / / ro shared:1 - overlay composefs:{BOOTED} ro\n")
    for digest in (BOOTED, OTHER):
        write(root, f"sysroot/state/deploy/{digest}/{digest}.origin")
        write(root, f"sysroot/composefs/images/{digest}")
    return root


def test_composefs_names_the_booted_deployment_first(tmp_path):
    root = composefs_root(tmp_path)
    assert front.composefs_karg(root)
    assert front.composefs_booted(BC, root) == (BOOTED, False)
    assert front.composefs_states(BC, root, BOOTED) == [BOOTED, OTHER]


@pytest.mark.parametrize(
    "name, text, says",
    [
        ("proc/self/mountinfo", "30 1 8:3 / / rw shared:1 - ext4 /dev/sda rw\n", "not a composefs deployment"),
        ("proc/cmdline", f"composefs={OTHER}\n", "soft reboot"),
    ],
)
def test_composefs_refuses_a_root_it_cannot_identify(tmp_path, name, text, says):
    write(composefs_root(tmp_path), name, text)
    with pytest.raises(Refused, match=says):
        front.composefs_booted(BC, tmp_path)


@pytest.mark.parametrize(
    "name, text, says",
    [
        ("sysroot/state/deploy/half/x", "", "not a complete deployment"),
        ("run/composefs/staged-deployment", "{", "cannot read"),
        ("run/composefs/staged-deployment", '{"depl_id": "c"}', "has no directory"),
    ],
)
def test_composefs_refuses_deployments_it_cannot_check(tmp_path, name, text, says):
    write(composefs_root(tmp_path), name, text)
    with pytest.raises(Refused, match=says):
        front.composefs_states(BC, tmp_path, BOOTED)


def test_composefs_refuses_no_state_and_an_unknown_booted_deployment(tmp_path):
    with pytest.raises(Refused, match="not a bootc composefs system"):
        front.composefs_states(BC, tmp_path, BOOTED)
    with pytest.raises(Refused, match="booted deployment has no directory"):
        front.composefs_states(BC, composefs_root(tmp_path), "c" * 128)


def test_ostree_names_the_booted_deployment_first(tmp_path):
    root = tmp_path.resolve()
    for name in ("old.0", "new.0"):
        write(root, f"sysroot/ostree/deploy/default/deploy/{name}/x")
    write(root, "proc/cmdline", "ostree=/ostree/deploy/default/deploy/new.0\n")
    (root / "sysroot/ostree/deploy/default/deploy/link").symlink_to("new.0")
    assert [name for name, _ in front.ostree_deployments(BC, root)] == ["new.0", "old.0"]
    write(root, "proc/cmdline", "ostree=/ostree/gone\n")
    with pytest.raises(Refused, match="cannot find the booted deployment"):
        front.ostree_deployments(BC, root)
    write(root, "proc/cmdline", "rw\n")
    with pytest.raises(Refused, match="names no ostree deployment"):
        front.ostree_deployments(BC, root)


def update(root, deployments, composefs=True):
    """The front's class, with `deployments` as {name: [kernel release]}."""
    for name, releases in deployments.items():
        for release in releases:
            write(root, f"trees/{name}/usr/lib/modules/{release}/vmlinuz", "kernel")
    found = front.bootc_class(BC, Base, composefs)(root, {})
    found.directories = lambda: [(name, root / "trees" / name) for name in deployments]
    return found


def test_every_deployment_counts_and_the_booted_one_keeps_its_release(tmp_path):
    found = update(tmp_path, {"booted": [RELEASE], "rollback": [RELEASE]})
    assert list(found.deployments()) == [RELEASE, f"{RELEASE}+1.rollback"]
    images = found.kernel_images()
    assert images[RELEASE] == tmp_path / f"trees/booted/usr/lib/modules/{RELEASE}/vmlinuz"
    assert found.path(f"/usr/lib/modules/{RELEASE}/dtb") == tmp_path / f"trees/booted/usr/lib/modules/{RELEASE}/dtb"
    assert found.boot_menu(images)[0] == (RELEASE, RELEASE, "")
    assert found.select_kernel(images, []) == RELEASE
    assert found.path("/etc/aura.conf") == tmp_path / "etc/aura.conf"
    assert not found.path("/boot/dtb").is_relative_to(tmp_path)
    assert found.plan() == "planned"


@pytest.mark.parametrize(
    "deployments, says",
    [
        ({"booted": []}, "has no kernel"),
        ({"booted": ["6.19.0-asahi"]}, "not an Aurora kernel"),
        ({"booted": [RELEASE, "7.4.0-aurora"]}, "more than one kernel"),
    ],
)
def test_a_deployment_it_cannot_check_is_refused(tmp_path, deployments, says):
    with pytest.raises(Refused, match=says):
        update(tmp_path, deployments).deployments()


def test_mixed_generations_and_aurora_refusals_keep_stage2(tmp_path, monkeypatch):
    found = update(tmp_path, {"booted": [RELEASE], "staged": ["7.4.0-aurora"]})
    write(tmp_path, "trees/staged/usr/lib/modules/7.4.0-aurora/dtb-abi", "2")
    with pytest.raises(Refused, match="generation"):
        found.plan()

    def refuse(self):
        raise Refused("no")

    monkeypatch.setattr(Base, "plan", refuse)
    with pytest.raises(Refused, match="ostree system"):
        update(tmp_path / "one", {"booted": [RELEASE]}).plan()


def test_apply_only_replaces_an_aura_boot_bin(tmp_path):
    found = update(tmp_path, {"booted": [RELEASE]})
    with pytest.raises(Refused, match="no boot.bin"):
        found.apply()
    target = write(tmp_path, "esp/boot.bin", "m1n1")
    with pytest.raises(Refused, match="Asahi"):
        found.apply()
    target.write_text("aura")
    write(tmp_path, "aura.bin", "other")
    with pytest.raises(Refused, match="no aura version"):
        found.apply()
    write(tmp_path, "aura.bin", "aura")
    assert found.apply() == "applied"


def test_sanity_looks_at_the_physical_root(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(subprocess, "check_output", lambda args, **kwargs: asked.append(args) or "")

    def sanity(self):
        subprocess.check_output(["findmnt", "-nro", "SOURCE", "--target", "/"])

    monkeypatch.setattr(Base, "sanity", sanity, raising=False)
    update(tmp_path, {"booted": [RELEASE]}).sanity()
    assert asked[0][-1] == "/sysroot"


@pytest.mark.parametrize("fails", [None, "erofs", "overlay"])
def test_images_mount_read_only_and_are_removed(tmp_path, monkeypatch, fails):
    root = composefs_root(tmp_path)
    (root / "run").mkdir()
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        return types.SimpleNamespace(returncode=int(command[2:3] == [fails]), stderr="bad")

    monkeypatch.setattr(front.subprocess, "run", run)
    images = front.Images(BC, root)
    if fails:
        with pytest.raises(Refused, match="cannot mount"):
            images.mount(BOOTED, False)
    else:
        tree = images.mount(BOOTED, False)
        assert tree.name == BOOTED[:16]
        assert "verity=require" in commands[1][-2]
    images.close()
    assert not list((root / "run").iterdir())


@pytest.mark.parametrize("system", ["composefs", "ostree", "other"])
def test_main_wraps_the_updater_only_on_bootc(tmp_path, monkeypatch, system):
    if system == "ostree":
        write(tmp_path, "run/ostree-booted")
    write(tmp_path, "proc/cmdline", f"composefs={BOOTED}\n" if system == "composefs" else "rw\n")
    bc = types.SimpleNamespace(Refused=Refused, Update=Base)
    bc.main = lambda argv, root, env: bc.Update
    monkeypatch.setattr(front, "load", lambda name: bc)
    monkeypatch.setattr(front, "AURORA_DIR", tmp_path)
    chosen = front.main([], root=tmp_path, env={})
    assert (chosen is Base) == (system == "other")
