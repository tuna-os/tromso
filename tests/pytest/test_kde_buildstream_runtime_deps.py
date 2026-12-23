"""What the switch to kde-buildstream leaf components must not lose.

Step 10 (tuna-os/tromso#533) replaced local elements with upstream ones whose
recipes differ in ways ``bst show`` cannot see: libraries listed only as build
dependencies, a second Imath, no ``/etc/shells`` entry for zsh, other install
paths and other build options. Tromsø carries the difference in
``kde/deps.bst`` and in small local elements around the upstream ones.

Pure source inspection: no BuildStream, no network.
"""

from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
ELEMENTS = REPO / "elements"
UPSTREAM = "kde-buildstream.bst:components/"
FDSDK = "freedesktop-sdk.bst:components/"
ZSH = "kde-linux-deps/zsh.bst"
IMATH = "kde-linux-deps/imath.bst"
RUNTIME_GNU = "freedesktop-sdk.bst:public-stacks/runtime-gnu.bst"
BUILDSYSTEM = "freedesktop-sdk.bst:public-stacks/buildsystem-"
OPENRAZER = "kde-linux-deps/openrazer-daemon.bst"

# Local recipes that step 10 group 3 deleted. Only the local fprintd used
# pam-wrapper, and upstream has no such component in its place.
GROUP_3 = ("fastfetch", "fprintd", "libfprint", "openvpn", "python-pyudev")
DELETED = (*GROUP_3, "pam-wrapper")

# Components that stay local on purpose, and the element that ships each.
KEPT_LOCAL = {
    "nfs-utils": "kde/deps.bst",
    "noto-fonts": "tromso/deps.bst",
    "udev-hid-bpf": "kde/deps.bst",
}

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
        "freedesktop-sdk.bst:bootstrap/pcre2.bst",
        FDSDK + "e2fsprogs.bst",
    ],
    "libratbag": [
        FDSDK + "json-c.bst",
        FDSDK + "json-glib.bst",
        FDSDK + "libevdev.bst",
        FDSDK + "libgudev.bst",
        FDSDK + "libunistring.bst",
    ],
    "fastfetch": [
        FDSDK + "dbus.bst",
        FDSDK + "libdrm.bst",
        FDSDK + "libva.bst",
        FDSDK + "sqlite.bst",
        FDSDK + "vulkan-icd-loader.bst",
        FDSDK + "wayland.bst",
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


def _users(reference):
    """Elements whose YAML content names ``reference``; comments do not count."""
    return [
        path.relative_to(ELEMENTS).as_posix()
        for path in sorted(ELEMENTS.rglob("*.bst"))
        if any(
            reference in text
            for text in _strings(yaml.safe_load(path.read_text(encoding="utf-8")))
        )
    ]


def test_local_imath_is_gone():
    # Upstream openexr brings its own Imath (components/openexr-imath.bst).
    assert not (ELEMENTS / IMATH).exists()
    users = _users(IMATH)
    assert not users, f"{IMATH} would ship a second Imath: {users}"


@pytest.mark.parametrize("component", DELETED)
def test_group_3_local_recipe_is_gone(component):
    local = f"kde-linux-deps/{component}.bst"
    assert not (ELEMENTS / local).exists()
    assert not _users(local), f"{local} was deleted"


@pytest.mark.parametrize(
    ("component", "user"),
    [
        ("fastfetch", "kde/deps.bst"),
        ("openvpn", "kde-linux-deps/NetworkManager-openvpn.bst"),
        ("python-pyudev", "kde/deps.bst"),
        ("python-pyudev", OPENRAZER),
        # Upstream fprintd pulls the upstream libfprint.
        ("fprintd", "tromso/hardware-enablement.bst"),
    ],
)
def test_group_3_comes_from_upstream(component, user):
    assert f"{UPSTREAM}{component}.bst" in _load(user)["depends"]


@pytest.mark.parametrize("component", sorted(KEPT_LOCAL))
def test_local_exceptions_stay_local(component):
    # docs/UPSTREAM-ALIGNMENT.md, "Status of step 10", gives the reasons.
    local = f"kde-linux-deps/{component}.bst"
    assert (ELEMENTS / local).exists()
    assert local in _load(KEPT_LOCAL[component])["depends"]
    assert not _users(f"{UPSTREAM}{component}.bst")


def test_openrazer_has_libudev_for_pyudev():
    # pyudev loads libudev with ctypes, and upstream python-pyudev does not
    # list it.
    element = _load(OPENRAZER)
    assert f"{UPSTREAM}python-pyudev.bst" in element["build-depends"]
    assert FDSDK + "systemd-libs.bst" in element["depends"]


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


def _assert_wrapped(component):
    """kde/deps.bst uses the local element, which pulls the upstream one."""
    local = f"kde-linux-deps/{component}.bst"
    assert f"{UPSTREAM}{component}.bst" in _load(local)["depends"]
    depends = _load("kde/deps.bst")["depends"]
    assert local in depends
    assert f"{UPSTREAM}{component}.bst" not in depends


def test_manual_wrappers_can_run_their_commands():
    # Upstream leaves have the shell and coreutils only as build dependencies,
    # which are not passed on, and the default strip-binaries runs a stripper
    # that is not in the sandbox. An element that builds from source with a
    # buildsystem stack (openrazer-daemon) has all of these from the stack.
    wrappers = {}
    for path in (ELEMENTS / "kde-linux-deps").glob("*.bst"):
        element = yaml.safe_load(path.read_text(encoding="utf-8"))
        if element["kind"] == "manual" and any(
            text.startswith(UPSTREAM) for text in _strings(element)
        ):
            if any(
                text.startswith(BUILDSYSTEM)
                for text in _strings(element.get("build-depends", []))
            ):
                continue
            wrappers[path.name] = element
    assert "kmscon.bst" in wrappers
    for name, element in wrappers.items():
        assert RUNTIME_GNU in element.get("build-depends", []), name
        assert element.get("variables", {}).get("strip-binaries") == "", name


def test_no_payload_overrides_the_upstream_zsh_configuration():
    # Upstream zsh reads /etc/zsh/* and installs a zprofile there that sources
    # /etc/profile. A zshenv next to it can switch that off (noglobalrcs).
    shipped = [
        path.relative_to(REPO).as_posix()
        for path in (REPO / "files").rglob("etc/zsh/*")
    ]
    assert not shipped, f"these replace or disable upstream's zprofile: {shipped}"


def test_jxrlib_commands_are_on_path():
    # Upstream installs them in /usr/lib/jxrlib/bin.
    _assert_wrapped("jxrlib")
    commands = "\n".join(
        _load("kde-linux-deps/jxrlib.bst")["config"]["install-commands"]
    )
    for app in ("JxrEncApp", "JxrDecApp"):
        assert (
            f'ln -s ../lib/jxrlib/bin/{app} "%{{install-root}}%{{bindir}}/{app}"'
            in (commands)
        )


def test_btrfs_maintenance_stays_opt_in():
    # Upstream installs the units where systemd finds them, and systemd enables
    # every unit without a preset at first boot.
    _assert_wrapped("btrfsmaintenance")
    element = _load("kde-linux-deps/btrfsmaintenance.bst")
    assert element["config"]["target"] == "/usr/lib/systemd/system-preset"
    (source,) = element["sources"]
    lines = (REPO / source["path"]).read_text(encoding="utf-8").splitlines()
    directives = {line for line in lines if line and not line.startswith("#")}
    assert directives == {
        "disable btrfsmaintenance-refresh.path",
        "disable btrfs-balance.timer",
        "disable btrfs-defrag.timer",
        "disable btrfs-scrub.timer",
        "disable btrfs-trim.timer",
    }


def test_udev_hid_bpf_keeps_the_stable_quirks():
    # Upstream builds with the default -Dbpfs=testing,userhacks, so the quirks
    # in "stable" are missing. The local element ships both sets.
    depends = _load("kde/deps.bst")["depends"]
    assert "kde-linux-deps/udev-hid-bpf.bst" in depends
    assert UPSTREAM + "udev-hid-bpf.bst" not in depends
    commands = "\n".join(
        _load("kde-linux-deps/udev-hid-bpf.bst")["config"]["install-commands"]
    )
    for section in ("stable", "testing"):
        assert f"81-hid-bpf-{section}.hwdb" in commands
