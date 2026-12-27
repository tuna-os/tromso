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
    assert {
        "kind": "local",
        "path": "files/tromso/upstream-payload.allowed",
        "directory": "reviewed",
    } in doc["sources"], name
    assert "unreviewed upstream path:" in text, name
    assert "reviewed/upstream-payload.allowed" in text, name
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


@pytest.mark.parametrize("name", UPSTREAM)
def test_grep_is_in_the_build_sandbox(name):
    """The minimal sandbox has no grep, so the guards need it named (#735)."""
    doc = yaml.safe_load((ELEMENTS / name).read_text())
    assert "freedesktop-sdk.bst:components/grep.bst" in doc["build-depends"], name


@pytest.mark.parametrize("name", UPSTREAM)
def test_guard_stops_when_grep_is_missing(name, tmp_path):
    """Without grep the passwordless-sudo check finds nothing (#735)."""
    root = tmp_path / "root"
    (root / "etc/sudoers.d").mkdir(parents=True)
    (root / "etc/sudoers.d/90-x").write_text("%wheel ALL=(ALL) NOPASS" + "WD: ALL\n")
    work = tmp_path / "work"
    (work / "reviewed").mkdir(parents=True)
    (work / "reviewed/aurora-common.paths").write_text("")
    (work / "reviewed/upstream-payload.allowed").write_text("/etc/sudoers.d/90-x\n")
    empty = tmp_path / "bin"
    empty.mkdir()
    result = subprocess.run(
        ["/bin/sh", "-ec", _guard_script(name, root, None)],
        cwd=work,
        env={"PATH": str(empty)},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "payload guard: grep is missing" in result.stdout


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
    (work / "reviewed/upstream-payload.allowed").write_text("/usr/bin/other\n")
    script = _guard_script(name, root, None)

    def run():
        return subprocess.run(["sh", "-ec", script], cwd=work, capture_output=True, text=True)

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


def test_allowlist_is_sorted_and_disjoint_from_reviewed_copy():
    allowed = (REPO / "files/tromso/upstream-payload.allowed").read_text().splitlines()
    assert allowed == sorted(set(allowed))
    assert not set(allowed) & set(PATHS.read_text().splitlines())


@pytest.mark.parametrize("name", UPSTREAM)
def test_unreviewed_sensitive_path_fails(name, tmp_path):
    root = tmp_path / "root"
    (root / "usr/bin").mkdir(parents=True)
    (root / "usr/bin/new-tool").write_text("x")
    work = tmp_path / "work"
    (work / "reviewed").mkdir(parents=True)
    (work / "reviewed/aurora-common.paths").write_text("")
    (work / "reviewed/upstream-payload.allowed").write_text("/usr/bin/other\n")
    script = _guard_script(name, root, None)
    result = subprocess.run(["sh", "-ec", script], cwd=work, capture_output=True, text=True)
    assert result.returncode == 1
    assert "unreviewed upstream path: /usr/bin/new-tool" in result.stdout


def test_bluefin_common_drops_the_passwordless_bootc_sudoers():
    text = (ELEMENTS / "bluefin-common.bst").read_text()
    assert 'rm -f "%{install-root}%{sysconfdir}/sudoers.d/001-bootc"' in text


@pytest.mark.parametrize("name", UPSTREAM)
def test_upstream_payload_does_not_ship_zsh_configuration(name):
    """Upstream zsh (kde-linux-deps/zsh.bst) owns /etc/zsh (#533)."""
    doc = yaml.safe_load((ELEMENTS / name).read_text())
    copy = 'cp -r system_files/shared/etc/./ "%{install-root}%{sysconfdir}/"'
    cmds = [c for c in doc["config"]["install-commands"] if copy in c]
    assert len(cmds) == 1, name
    lines = [line.strip() for line in cmds[0].splitlines()]
    remove = 'rm -rf "%{install-root}%{sysconfdir}/zsh"'
    assert remove in lines, name
    assert lines.index(remove) > lines.index(copy), name
