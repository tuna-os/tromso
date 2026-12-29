"""The ``kde`` alias must have a GitHub mirror, because invent.kde.org answers
some CI runners with HTTP 403 (run 51387371469).

github.com/KDE has no groups in its paths, so a prefix mirror cannot map
``plasma/kactivitymanagerd.git``. ``plugins/kde_github_mirror.py`` drops the
group.

BuildStream is not installed in the pytest job, so a stub replaces it. There
is no network access.
"""

import importlib.util
import re
import sys
import types
from pathlib import Path
from posixpath import basename

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "kde_github_mirror.py"
KDE_URL = re.compile(r"""^\s*(?:-\s+)?url:\s*["']?kde:([^\s"']+)""", re.MULTILINE)


def _project():
    return yaml.safe_load((REPO / "project.conf").read_text(encoding="utf-8"))


@pytest.fixture
def mirror(monkeypatch):
    stub = types.ModuleType("buildstream")
    stub.SourceMirror = type("SourceMirror", (), {})
    monkeypatch.setitem(sys.modules, "buildstream", stub)
    spec = importlib.util.spec_from_file_location("kde_github_mirror", PLUGIN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.setup()()


def test_plugin_has_the_local_origin():
    # Mirrors are needed to load the junctions, so the plugin must not come
    # from a junction.
    origins = [p for p in _project()["plugins"] if "kde_github_mirror" in p.get("source-mirrors", [])]
    assert [(p["origin"], p.get("path")) for p in origins] == [("local", "plugins")]


def test_kde_alias_uses_the_plugin():
    # The only mirror plugin: a second one for the same alias makes BuildStream
    # try the same URL twice before it falls back to invent.kde.org.
    entries = [(m["kind"], m.get("config")) for m in _project()["mirrors"] if "kind" in m]
    assert entries == [("kde_github_mirror", {"aliases": ["kde"]})]


def test_configure_supports_the_configured_aliases(mirror):
    class Node:
        def validate_keys(self, keys):
            assert keys == ["aliases"]

        def get_str_list(self, key):
            assert key == "aliases"
            return ["kde"]

    supported = []
    mirror.set_supported_aliases = supported.extend
    mirror.configure(Node())
    assert supported == ["kde"]


@pytest.mark.parametrize(
    ("source_url", "expected"),
    [
        ("plasma/kactivitymanagerd.git", "https://github.com/KDE/kactivitymanagerd.git"),
        ("frameworks/kio.git", "https://github.com/KDE/kio.git"),
    ],
)
def test_translate_url_drops_the_group(mirror, source_url, expected):
    url = mirror.translate_url(
        alias="kde",
        alias_url="https://invent.kde.org/",
        source_url=source_url,
        extra_data=None,
    )
    assert url == expected


def test_kde_repository_names_are_unique():
    # The mirror drops the group, so a repeated name would fetch the wrong
    # repository.
    groups = {}
    for path in (REPO / "elements").rglob("*.bst"):
        for url in KDE_URL.findall(path.read_text(encoding="utf-8")):
            groups.setdefault(basename(url).removesuffix(".git"), set()).add(url)
    assert groups, "no kde: URL found in elements/"
    repeated = {name: sorted(urls) for name, urls in groups.items() if len(urls) > 1}
    assert not repeated, repeated
