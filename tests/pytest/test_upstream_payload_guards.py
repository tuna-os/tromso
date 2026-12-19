"""Guards on the two upstream payload elements (tuna-os/tromso#487).

Pure source inspection plus a run of the guard script against fixture trees.
"""

import re
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
ELEMENTS = REPO / "elements" / "tromso"
UPSTREAM = ("bluefin-common.bst", "image-overlay.bst")
SHIPPED = REPO / "files" / "tromso" / "aurora-common" / "system_files" / "shared"
PATHS = REPO / "files" / "tromso" / "aurora-common.paths"


def test_paths_list_matches_the_reviewed_tree():
    expected = sorted(
        "/" + p.relative_to(SHIPPED).as_posix()
        for p in SHIPPED.rglob("*")
        if p.is_file() or p.is_symlink()
    )
    assert PATHS.read_text().splitlines() == expected


@pytest.mark.parametrize("name", UPSTREAM)
def test_guards_are_present(name):
    text = (ELEMENTS / name).read_text()
    doc = yaml.safe_load(text)
    assert {
        "kind": "local",
        "path": "files/tromso/aurora-common.paths",
        "directory": "reviewed",
    } in doc["sources"], name
    assert "done < reviewed/aurora-common.paths" in text, name
    assert "reviewed copy wins:" in text, name
    assert 'rm -rf "%{install-root}$path"' in text, name
    assert ('grep -rn "NOPASS""WD"') in text, name
    assert '[ "$bad" = 0 ] || exit 1' in text, name
    assert "sensitive upstream path:" in text, name
    for pattern in (
        "/etc/sudoers*",
        "/etc/polkit-1/*",
        "/usr/share/polkit-1/*",
        "/usr/lib/systemd/system/*",
        "/usr/share/ublue-os/*-setup.hooks.d/*",
        "/usr/bin/*",
    ):
        assert pattern in text, (name, pattern)


def test_bluefin_common_does_not_use_find():
    text = (ELEMENTS / "bluefin-common.bst").read_text()
    assert not re.search(r"^\s*find\s", text, re.M)


def _guard_script(name, root, paths):
    doc = yaml.safe_load((ELEMENTS / name).read_text())
    cmds = [c for c in doc["config"]["install-commands"] if "reviewed copy wins" in c]
    assert len(cmds) == 1
    return cmds[0].replace("%{install-root}", str(root)).replace("%{sysconfdir}", "/etc")


@pytest.mark.parametrize("name", UPSTREAM)
def test_guard_script_behaviour(name, tmp_path):
    root = tmp_path / "root"
    (root / "etc/sudoers.d").mkdir(parents=True)
    (root / "usr/bin").mkdir(parents=True)
    (root / "usr/bin/ujust").write_text("x")
    (root / "usr/bin/other").write_text("x")
    work = tmp_path / "work"
    (work / "reviewed").mkdir(parents=True)
    (work / "reviewed/aurora-common.paths").write_text("/usr/bin/ujust\n/usr/bin/absent\n")
    script = _guard_script(name, root, None)
    run = lambda: subprocess.run(["sh", "-ec", script], cwd=work, capture_output=True, text=True)

    result = run()
    assert result.returncode == 0, result.stderr
    assert "reviewed copy wins: /usr/bin/ujust" in result.stdout
    assert not (root / "usr/bin/ujust").exists()
    assert (root / "usr/bin/other").exists()
    assert "sensitive upstream path: /usr/bin/other" in result.stdout

    (root / "etc/sudoers.d/90-x").write_text("%wheel ALL=(ALL) NOPASS" + "WD: ALL\n")
    result = run()
    assert result.returncode == 1
    assert "passwordless sudo grant" in result.stdout
