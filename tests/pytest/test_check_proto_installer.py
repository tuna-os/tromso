"""Unit tests for scripts/check-proto-installer.py.

The script compares the vendored proto-installer tree to a pinned upstream
commit of gnome-build-meta. CI runs it against the live upstream
(.github/workflows/proto-installer-upstream.yml); these tests run it against a
throwaway local Git repository so each exit path is exercised without network.
"""

import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "check_proto_installer", REPO / "scripts/check-proto-installer.py")
check_proto_installer = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_proto_installer)

UPSTREAM_PATH = "files/gnomeos/live/proto-installer"


def _git(repo, *args):
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
    }
    return subprocess.check_output(
        ["git", "-C", str(repo), *args], env=env, text=True).strip()


def _commit(repo, files):
    """Write files (name -> (bytes, executable)) under UPSTREAM_PATH and commit."""
    for name, (data, executable) in files.items():
        path = repo / UPSTREAM_PATH / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(0o755 if executable else 0o644)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "c")
    return _git(repo, "rev-parse", "HEAD")


FILES = {
    "installer.py": (b"print('hi')\n", True),
    "data/style.css": (b"a{}\n", False),
}


@pytest.fixture
def upstream(tmp_path):
    repo = tmp_path / "gbm"
    repo.mkdir()
    _git(repo, "init", "-q")
    return repo


@pytest.fixture
def vendor(tmp_path, monkeypatch):
    """A vendored tree that starts empty; tests fill it and write upstream.json."""
    root = tmp_path / "vendor"
    root.mkdir()
    monkeypatch.setattr(check_proto_installer, "VENDOR", root)
    return root


def _vendor_files(root, files, commit):
    for name, (data, executable) in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(0o755 if executable else 0o644)
    (root / "README.md").write_text("ignored")
    (root / "__pycache__").mkdir(exist_ok=True)
    (root / "__pycache__" / "x.pyc").write_bytes(b"ignored")
    (root / "upstream.json").write_text(json.dumps(
        {"commit": commit, "path": UPSTREAM_PATH}))


def _run(monkeypatch, upstream, *extra):
    monkeypatch.setattr(
        "sys.argv", ["check-proto-installer.py", str(upstream), *extra])
    return check_proto_installer.main()


def test_tree_strips_the_path_prefix_and_records_mode_and_blob(upstream):
    commit = _commit(upstream, FILES)
    result = check_proto_installer.tree(upstream, commit, UPSTREAM_PATH)
    assert set(result) == {"installer.py", "data/style.css"}
    assert result["installer.py"][0] == "100755"
    assert result["data/style.css"][0] == "100644"


def test_tree_rejects_a_revision_without_installer_files(upstream):
    commit = _commit(upstream, FILES)
    with pytest.raises(ValueError, match="No installer files"):
        check_proto_installer.tree(upstream, commit, "files/missing")


def test_tree_rejects_a_non_blob_entry(upstream):
    _commit(upstream, FILES)
    sub = upstream / UPSTREAM_PATH / "pinned"
    sub.mkdir()
    _git(upstream, "update-index", "--add", "--cacheinfo",
         f"160000,{'1' * 40},{UPSTREAM_PATH}/pinned")
    _git(upstream, "commit", "-q", "-m", "gitlink")
    with pytest.raises(ValueError, match="Unexpected upstream entry"):
        check_proto_installer.tree(upstream, "HEAD", UPSTREAM_PATH)


def test_differences_reports_added_removed_and_changed_names():
    left = {"a": ("100644", "1"), "b": ("100644", "2"), "c": ("100644", "3")}
    right = {"a": ("100644", "1"), "b": ("100755", "2"), "d": ("100644", "4")}
    assert check_proto_installer.differences(left, right) == ["b", "c", "d"]


def test_matching_vendor_tree_passes(monkeypatch, capsys, upstream, vendor):
    commit = _commit(upstream, FILES)
    _vendor_files(vendor, FILES, commit)
    assert _run(monkeypatch, upstream) == 0
    out = capsys.readouterr().out
    assert f"All 2 vendored files match {commit}" in out


def test_edited_vendor_file_is_reported_as_drift(
        monkeypatch, capsys, upstream, vendor):
    commit = _commit(upstream, FILES)
    _vendor_files(vendor, {**FILES, "installer.py": (b"print('x')\n", True)}, commit)
    assert _run(monkeypatch, upstream) == 1
    out = capsys.readouterr().out
    assert "Local drift from pin:\ninstaller.py" in out


def test_mode_change_alone_is_drift(monkeypatch, capsys, upstream, vendor):
    commit = _commit(upstream, FILES)
    _vendor_files(vendor, {**FILES, "installer.py": (b"print('hi')\n", False)}, commit)
    assert _run(monkeypatch, upstream) == 1
    assert "Local drift from pin:\ninstaller.py" in capsys.readouterr().out


def test_extra_and_missing_vendor_files_are_drift(
        monkeypatch, capsys, upstream, vendor):
    commit = _commit(upstream, FILES)
    _vendor_files(vendor, {"installer.py": FILES["installer.py"],
                           "extra.py": (b"x\n", False)}, commit)
    assert _run(monkeypatch, upstream) == 1
    out = capsys.readouterr().out
    assert "data/style.css" in out and "extra.py" in out


def test_unchanged_tip_passes(monkeypatch, capsys, upstream, vendor):
    commit = _commit(upstream, FILES)
    _vendor_files(vendor, FILES, commit)
    assert _run(monkeypatch, upstream, "--tip", "HEAD") == 0
    assert "Upstream changes requiring review" not in capsys.readouterr().out


def test_upstream_change_at_tip_fails_and_prints_the_diff(
        monkeypatch, capsys, upstream, vendor):
    commit = _commit(upstream, FILES)
    _vendor_files(vendor, FILES, commit)
    _commit(upstream, {"installer.py": (b"print('new')\n", True)})
    assert _run(monkeypatch, upstream, "--tip", "HEAD") == 1
    out = capsys.readouterr().out
    assert "Upstream changes requiring review:\ninstaller.py" in out
