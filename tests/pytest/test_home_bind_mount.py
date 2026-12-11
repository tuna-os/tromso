"""The installed system's /home is writable: /var/home is bound onto it.

tromso:latest ships /home as a plain directory on the read-only composefs
root (the tromso layer's /home hides the base stack's /home -> /var/home
link). The installer wrote /home/tester to /etc/passwd, systemd-tmpfiles
could not create it ("Read-only file system") and the screen stayed blank
after the login (tunaOS image-installer run 48740689074). Dakota binds
/var/home onto /home with a mount unit; tromso/bindmounts.bst does the same.

Falsification: drop tromso/bindmounts.bst from tromso/deps.bst, or change
home.mount's What= or Where=, and a test below fails.
"""

from __future__ import annotations

import configparser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_home_mount_binds_var_home_onto_home():
    unit = configparser.ConfigParser()
    unit.read(ROOT / "files/bindmounts/home.mount")
    assert unit["Mount"]["What"] == "/var/home"
    assert unit["Mount"]["Where"] == "/home"
    assert "bind" in unit["Mount"]["Options"].split(",")


def test_bindmounts_element_enables_the_unit():
    element = (ROOT / "elements/tromso/bindmounts.bst").read_text()
    assert "path: files/bindmounts/home.mount" in element
    assert "local-fs.target.wants" in element
    assert "ln -s ../home.mount" in element


def test_tromso_deps_pull_in_bindmounts():
    deps = (ROOT / "elements/tromso/deps.bst").read_text()
    assert "  - tromso/bindmounts.bst\n" in deps
