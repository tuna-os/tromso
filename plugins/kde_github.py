"""
Source mirror for the `kde:` alias: KDE's own read-only mirror on GitHub.

A plain `aliases:` mirror only replaces the start of a URL. That cannot work
here: the paths on invent.kde.org have a group (`plasma/spectacle.git`), and
the mirror has all repositories in one organisation (`KDE/spectacle.git`).
"""

from buildstream import SourceMirror


def github_url(path):
    """The GitHub URL for a repository path on invent.kde.org."""
    return "https://github.com/KDE/" + path.rsplit("/", 1)[-1]


class KdeGithubMirror(SourceMirror):

    BST_MIN_VERSION = "2.5"

    def configure(self, node):
        node.validate_keys([])
        self.set_supported_aliases(["kde"])

    def translate_url(self, *, alias, alias_url, source_url, extra_data):
        return github_url(source_url)


def setup():
    return KdeGithubMirror
