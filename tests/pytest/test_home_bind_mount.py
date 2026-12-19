"""The installed system's /home is writable: /var/home is bound onto it.

tromso:latest ships /home as a plain directory on the read-only composefs
root (the tromso layer's /home hides the base stack's /home -> /var/home
link). The installer wrote /home/tester to /etc/passwd, systemd-tmpfiles
could not create it ("Read-only file system") and the screen stayed blank
after the login (tunaOS image-installer run 48740689074). Dakota binds
/var/home onto /home with a mount unit; tromso/bindmounts.bst does the same.

The first version build-depended only on runtime-minimal, which has no sh,
and the image build stopped at it: "Staged artifacts do not provide command
'sh'" (tromso build 48815260490), as kexec-disable did before #660. Every
manual element in elements/tromso now has to build-depend on runtime-gnu.

Falsification: drop tromso/bindmounts.bst from tromso/deps.bst, change
home.mount's What= or Where=, or drop runtime-gnu from any manual element's
build-depends, and a test below fails.
"""

from __future__ import annotations

import configparser
from pathlib import Path

import pytest
import yaml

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


MANUAL = sorted(
    path
    for path in (ROOT / "elements/tromso").glob("*.bst")
    if (yaml.safe_load(path.read_text()) or {}).get("kind") == "manual"
)


@pytest.mark.parametrize("path", MANUAL, ids=lambda p: p.name)
def test_manual_elements_have_a_shell_to_run_their_commands(path):
    element = yaml.safe_load(path.read_text())
    assert "freedesktop-sdk.bst:public-stacks/runtime-gnu.bst" in element.get(
        "build-depends", []
    ), f"{path.name}: runtime-minimal has no sh; build-depend on runtime-gnu"
