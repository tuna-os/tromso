"""ruff runs on every pull request with an explicit rule set (tuna-os/tromso#779).

ruff.toml existed but no workflow ran it, so 23 hits piled up on main. The
tests pin the config, the job and the `changes` classifier; the run itself
is the `ruff` job in test.yml.
"""

import re
import tomllib
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "test.yml"
INSTALLER = "files/kde-linux-system/live/proto-installer/installer.py"


def _jobs():
    return yaml.safe_load(WORKFLOW.read_text())["jobs"]


def test_ruff_rule_set_is_explicit():
    lint = tomllib.loads((REPO / "ruff.toml").read_text())["lint"]
    assert lint["select"] == ["E4", "E7", "E9", "F"]


def test_vendored_installer_is_ignored_not_edited():
    # installer.py is a pinned upstream snapshot: the rules it breaks are
    # ignored in ruff.toml, and the file must keep its upstream imports.
    text = (REPO / INSTALLER).read_text()
    assert "from gi.repository import Gtk, Adw, GObject, Gio, GLib" in text


def test_installer_e402_is_ignored_per_file():
    lint = tomllib.loads((REPO / "ruff.toml").read_text())["lint"]
    assert lint["per-file-ignores"] == {INSTALLER: ["E402", "F401"]}


def test_ruff_job_runs_pinned_ruff_check_without_escape_hatch():
    job = _jobs()["ruff"]
    assert "paths" not in (yaml.safe_load(WORKFLOW.read_text())[True].get("pull_request") or {})
    script = "\n".join(s.get("run", "") for s in job["steps"])
    assert re.search(r"pip install ruff==\d+\.\d+\.\d+\b", script)
    assert re.search(r"^\s*ruff check \.\s*$", script, re.M)
    assert "||" not in script
    assert "continue-on-error" not in job


def test_ruff_job_is_gated_by_the_python_classifier():
    jobs = _jobs()
    assert "python" in jobs["changes"]["outputs"]
    assert "needs.changes.outputs.python == 'true'" in jobs["ruff"]["if"]
    classify = next(s for s in jobs["changes"]["steps"] if s.get("id") == "classify")
    assert re.search(r"case \"\$f\" in .*\*\.py.*python=true", classify["run"])
    assert "ruff.toml" in classify["run"].split("python=true", 1)[0].rsplit("\n", 1)[-1]
