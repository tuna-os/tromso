"""
Mirror of invent.kde.org on github.com/KDE.

invent.kde.org puts each repository in a group (plasma/kwin.git), and GitHub
has no groups (KDE/kwin.git). A plain mirror only replaces the prefix, so this
plugin drops the group from the URL.
"""

from posixpath import basename

from buildstream import SourceMirror


class KdeGithubMirror(SourceMirror):
    BST_MIN_VERSION = "2.2"

    def configure(self, node):
        node.validate_keys(["aliases"])
        self.set_supported_aliases(node.get_str_list("aliases"))

    def translate_url(self, *, alias, alias_url, source_url, extra_data):
        return "https://github.com/KDE/" + basename(source_url)


def setup():
    return KdeGithubMirror
