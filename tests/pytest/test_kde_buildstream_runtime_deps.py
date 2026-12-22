"""What the switch to kde-buildstream leaf components must not lose.

Step 10 (tuna-os/tromso#533) replaced local elements with upstream ones whose
recipes differ in ways ``bst show`` cannot see: libraries listed only as build
dependencies, a second Imath, and no ``/etc/shells`` entry for zsh. Tromsø
carries the difference in ``kde/deps.bst`` and in a small zsh stack.

Pure source inspection: no BuildStream, no network.
"""

from pathlib import Path

import pytest
import yaml

ELEMENTS = Path(__file__).resolve().parents[2] / "elements"
UPSTREAM = "kde-buildstream.bst:components/"
FDSDK = "freedesktop-sdk.bst:components/"
ZSH = "kde-linux-deps/zsh.bst"
IMATH = "kde-linux-deps/imath.bst"

# Runtime dependencies the pinned upstream recipes omit.
RUNTIME_DEPS = {
    "yubikey-manager": [
        FDSDK + "python3-click.bst",
        FDSDK + "python3-cryptography.bst",
        FDSDK + "libfido2.bst",
        "kde-linux-deps/python-fido2.bst",
        "kde-linux-deps/python-keyring.bst",
        "kde-linux-deps/python-pskc.bst",
        "kde-linux-deps/pyscard.bst",
    ],
    "android-tools": [
        FDSDK + "protobuf.bst",
        FDSDK + "abseil-cpp.bst",
        FDSDK + "brotli.bst",
        FDSDK + "lz4.bst",
        FDSDK + "zstd.bst",
        FDSDK + "libusb.bst",
        FDSDK + "e2fsprogs.bst",
    ],
    "libratbag": [
        FDSDK + "json-c.bst",
        FDSDK + "json-glib.bst",
        FDSDK + "libevdev.bst",
        FDSDK + "libgudev.bst",
        FDSDK + "libunistring.bst",
    ],
}


def _load(name):
    return yaml.safe_load((ELEMENTS / name).read_text(encoding="utf-8"))


def _strings(node):
    """Every string in a parsed YAML document, mapping keys included."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _strings(key)
            yield from _strings(value)
    elif isinstance(node, list):
        for item in node:
            yield from _strings(item)
    elif isinstance(node, str):
        yield node


@pytest.mark.parametrize("component", sorted(RUNTIME_DEPS))
def test_omitted_runtime_dependencies_are_explicit(component):
    depends = _load("kde/deps.bst")["depends"]
    assert f"{UPSTREAM}{component}.bst" in depends
    missing = [dep for dep in RUNTIME_DEPS[component] if dep not in depends]
    assert not missing, f"{component} needs these at runtime: {missing}"


def test_local_imath_is_gone():
    # Upstream openexr brings its own Imath (components/openexr-imath.bst).
    assert not (ELEMENTS / IMATH).exists()
    users = [
        path.relative_to(ELEMENTS).as_posix()
        for path in ELEMENTS.rglob("*.bst")
        if any(
            IMATH in text
            for text in _strings(yaml.safe_load(path.read_text(encoding="utf-8")))
        )
    ]
    assert not users, f"{IMATH} would ship a second Imath: {users}"


def test_zsh_is_registered_as_a_login_shell():
    assert (ELEMENTS / ZSH).exists()
    zsh = _load(ZSH)
    assert zsh["kind"] == "stack"
    assert UPSTREAM + "zsh.bst" in zsh["depends"]
    assert (
        "echo %{bindir}/zsh >> /etc/shells"
        in zsh["public"]["bst"]["integration-commands"]
    )
    depends = _load("kde/deps.bst")["depends"]
    assert ZSH in depends
    assert UPSTREAM + "zsh.bst" not in depends
