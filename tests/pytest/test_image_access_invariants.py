"""The installed image ships no development access defaults (tuna-os/tromso#760).

Two checks, for the same class of defect:

* Source: no element, and no file that an element stages, may write a sudo rule
  with no password, set or blank a password, log a user in automatically, or
  add a member to nopasswdlogin. The live ISO (tromso/src/) needs these and is
  out of scope.
* Image: `just lint` runs three scripts on the exported image, which also
  covers what a junction or an upstream payload brings in.

Templates: tuna-os/brussels (brussels#290).
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
AUTOLOGIN = "check-autologin.sh"
PASSWORDS = "check-empty-passwords.sh"
SUDO = "check-sudo-rules.sh"

# --- Source check -----------------------------------------------------------

RULES = {
    "sudo with no password": re.compile(
        r"NOPASSWD|!\s*authenticate|sudo-nopasswd\.bst"
    ),
    "sets or blanks a password": re.compile(
        r"\bpasswd\s+(?:\S+\s+)*(?:-\w*d\w*|--delete)(?!\S)"
        r"|\bchpasswd\b"
        r"|--root-?passw(?:or)?d\b"
        r"|\b(?:useradd|usermod)\b.*\s(?:-p|--password)\b"
        r"|(?:\bsed\b|\btee\b|>).*etc/shadow\b"
        r"|\bRootPassword="
        r"|\bpasswd\.(?:plaintext|hashed)-password\."
    ),
    # Not the bare word: SDDM's own PAM service is named sddm-autologin.
    "logs a user in automatically": re.compile(
        r"\[autologin\]|--group\s+autologin\b"
        r"|--autologin\b|\bagetty\b.*\s-a\b|\bagetty\.autologin\b"
        r"|AutomaticLogin|TimedLogin|\binitial_session\b",
        re.IGNORECASE,
    ),
    "adds a member to nopasswdlogin": re.compile(
        r"^\s*(?:- )?m\s+\S+\s+nopasswdlogin\b"
        r"|\b(?:useradd|usermod|gpasswd|adduser|groupmems)\b.*\bnopasswdlogin\b"
        r"|\bnopasswdlogin:[^:]*:[^:]*:\w"
    ),
}


def violations(text):
    """The rules that the non-comment lines break. A `\\` joins two lines."""
    code = "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("#")
    )
    lines = re.sub(r"\\\n\s*", " ", code).splitlines()
    return [
        f"{rule}: {line.strip()}"
        for line in lines
        for rule, regex in RULES.items()
        if regex.search(line)
    ]


def test_no_element_or_staged_file_ships_an_access_default():
    # Elements stage local files from files/ and from elements/kde/config/.
    paths = {
        path
        for root in ("elements", "files")
        for path in (REPO / root).rglob("*")
        if path.is_file()
    }
    assert {
        REPO / "elements/oci/tromso.bst",
        REPO / "elements/kde/config/50-plasma.preset",
        REPO / "files/kde/config/10-sddm-wayland.conf",
    } <= paths
    found = {
        path.relative_to(REPO).as_posix(): bad
        for path in sorted(paths)
        if (bad := violations(path.read_text(errors="replace")))
    }
    assert not found, f"development access default in the installed image: {found}"


@pytest.mark.parametrize("line", [
    "echo '%wheel ALL=(ALL) NOPASSWD: ALL' > /layer/etc/sudoers.d/dev",
    "Defaults !authenticate",
    "- freedesktop-sdk.bst:vm/config/sudo-nopasswd.bst",
    "prepare-image.sh --sysroot /sysroot --rootpasswd root",
    "systemd-firstboot --root /layer --root-password=root",
    "- passwd -d root",
    "passwd --root /layer --delete root",
    "echo root:root | chpasswd",
    "useradd -m -p '' dev",
    "usermod -p '' root",
    "sed -i 's/^root:[^:]*:/root::/' \\\n  /layer/etc/shadow",
    "RootPassword=root",
    "[Autologin]",
    "printf '[Autologin]\\nUser=dev\\n' > /etc/sddm.conf.d/dev.conf",
    "kwriteconfig6 --file /etc/sddm.conf --group Autologin --key User dev",
    "AutomaticLogin=dev",
    "[initial_session]",
    "ExecStart=-/usr/bin/agetty --autologin root - $TERM",
    "ExecStart=-/usr/bin/agetty -a root - $TERM",
    "m dev nopasswdlogin",
    "usermod -aG nopasswdlogin dev",
    "nopasswdlogin:x:970:dev",
])
def test_the_source_rules_find_each_default(line):
    assert violations(line)


@pytest.mark.parametrize("line", [
    "    # no NOPASSWD rule here",
    "# [Autologin]",
    "%wheel ALL=(ALL) ALL",
    "g nopasswdlogin - -",
    "nopasswdlogin:x:970:",
    "password include system-auth",
    "passwd -l root",
    "getent passwd \"$PKEXEC_UID\" | cut -d: -f1",
    "%{install-root}%{sysconfdir}/pam.d/sddm-autologin",
    "ExecStart=-/usr/bin/agetty --noreset --noclear - ${TERM}",
])
def test_the_source_rules_accept_ordinary_lines(line):
    assert not violations(line)


# --- Image check ------------------------------------------------------------

UNITS = "usr/lib/systemd/system"
DM_LINK = "etc/systemd/system/display-manager.service"
SDDM_CONF = "etc/sddm.conf.d/wayland.conf"
WAYLAND = "[General]\nDisplayServer=wayland\n"
WHEEL = "%wheel ALL=(ALL) ALL\n"
SUDOERS = "root ALL=(ALL:ALL) ALL\n@includedir /etc/sudoers.d\n"
PASSWD = "root:x:0:0:root:/root:/bin/bash\nsddm:x:970:970::/:/usr/bin/nologin\n"
SHADOW = "root:!unprovisioned:15289::::::\nsddm:!*:15289::::::\n"

# The files the published image has, cut down.
IMAGE = {
    "etc/group": "wheel:x:997:\nnopasswdlogin:x:970:\n",
    "etc/passwd": PASSWD,
    "etc/shadow": SHADOW,
    "etc/sudoers": SUDOERS,
    "etc/sudoers.d/wheel": WHEEL,
    SDDM_CONF: WAYLAND,
    f"{UNITS}/sddm.service": "[Service]\nExecStart=/usr/bin/sddm\n",
    f"{UNITS}/getty@.service":
        "[Service]\nExecStart=-/usr/bin/agetty --noreset --noclear - ${TERM}\n",
    f"{UNITS}/kmsconvt@.service":
        "[Service]\nExecStart=kmscon --login -- /sbin/agetty -8 "
        "-o '-p -- \\\\u' --noclear -- - $$TERM\n",
}


def write_image(root, files, display_manager="sddm.service"):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    if display_manager:
        link = root / DM_LINK
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(f"/{UNITS}/{display_manager}")
    return root


def check(script, root):
    return subprocess.run(
        [REPO / "scripts" / script, root], text=True, capture_output=True, check=False
    )


@pytest.mark.parametrize("script, extra", [
    (AUTOLOGIN, {}),
    (AUTOLOGIN, {"etc/sddm.conf": "[Autologin]\nUser=\n#User=dev\nSession=\n"}),
    (AUTOLOGIN, {"etc/sddm.conf": "[Users]\nUser=dev\n"}),
    (AUTOLOGIN, {f"{UNITS}/x.service": "[Service]\n#ExecStart=agetty --autologin a\n"}),
    (PASSWORDS, {}),
    (SUDO, {}),
    (SUDO, {"etc/sudoers.d/note": "# NOPASSWD is not allowed here\n"}),
])
def test_a_good_image_passes(tmp_path, script, extra):
    result = check(script, write_image(tmp_path, IMAGE | extra))
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("script, extra", [
    # Every place that SDDM 0.21 reads, and a drop-in with any name.
    (AUTOLOGIN, {"etc/sddm.conf": "[Autologin]\nUser=dev\nSession=plasma\n"}),
    (AUTOLOGIN, {"etc/sddm.conf.d/99-dev": "[Autologin]\n User = dev"}),
    (AUTOLOGIN, {"usr/lib/sddm/sddm.conf.d/dev.conf": "[Autologin]\nUser=dev\n"}),
    (AUTOLOGIN, {"etc/group": "nopasswdlogin:x:970:dev\n"}),
    (AUTOLOGIN, {"etc/systemd/system/getty@tty1.service.d/dev.conf":
                 "[Service]\nExecStart=-/sbin/agetty --autologin root - $TERM\n"}),
    (AUTOLOGIN, {"etc/systemd/system/getty@tty1.service.d/dev.conf":
                 "[Service]\nExecStart=-/sbin/agetty \\\n  -a root - $TERM\n"}),
    (AUTOLOGIN, {"usr/lib/credstore/tty.virtual.tty1.agetty.autologin": "root"}),
    (PASSWORDS, {"etc/shadow": SHADOW + "dev::15289::::::\n"}),
    (PASSWORDS, {"etc/shadow": SHADOW.replace("!unprovisioned", "")}),
    (PASSWORDS, {"etc/passwd": PASSWD + "dev::1000:1000::/home/dev:/bin/bash\n"}),
    # The rule that the image of 2026-12-17 shipped.
    (SUDO, {"etc/sudoers.d/001-bootc":
            "%wheel ALL=(ALL) NOPASSWD: /usr/bin/bootc upgrade\n"}),
    (SUDO, {"etc/sudoers": SUDOERS + "Defaults !authenticate\n"}),
    # `#` and digits is a user ID, not a comment.
    (SUDO, {"etc/sudoers.d/uid": "#1000 ALL=(ALL) NOPASSWD: ALL\n"}),
    # sudo-rs reads this file in place of /etc/sudoers.
    (SUDO, {"etc/sudoers-rs": "%wheel ALL=(ALL) NOPASSWD: ALL\n"}),
    (SUDO, {"etc/sudoers.d/wheel": "# no rule for administrators\n"}),
])
def test_a_bad_image_fails(tmp_path, script, extra):
    result = check(script, write_image(tmp_path, IMAGE | extra))
    assert result.returncode == 1, result.stderr
    assert result.stderr.startswith("::error::")


@pytest.mark.parametrize("script, missing", [
    (AUTOLOGIN, "etc/group"),
    (AUTOLOGIN, SDDM_CONF),
    (AUTOLOGIN, f"{UNITS}/sddm.service"),
    (AUTOLOGIN, f"{UNITS}/getty@.service"),
    (PASSWORDS, "etc/passwd"),
    (PASSWORDS, "etc/shadow"),
    (SUDO, "etc/sudoers"),
    (SUDO, "etc/sudoers.d/wheel"),
])
def test_a_tree_without_an_expected_file_fails(tmp_path, script, missing):
    """A check that reads nothing must not pass."""
    files = {name: text for name, text in IMAGE.items() if name != missing}
    result = check(script, write_image(tmp_path, files))
    assert result.returncode == 2, result.stderr


@pytest.mark.parametrize("script, name", [
    (AUTOLOGIN, SDDM_CONF),
    (AUTOLOGIN, f"{UNITS}/kmsconvt@.service"),
    (PASSWORDS, "etc/shadow"),
    (SUDO, "etc/sudoers.d/wheel"),
])
@pytest.mark.skipif(os.geteuid() == 0, reason="root reads every file")
def test_an_unreadable_file_fails(tmp_path, script, name):
    root = write_image(tmp_path, IMAGE)
    (root / name).chmod(0)
    assert check(script, root).returncode == 2


@pytest.mark.parametrize("script, name", [
    (AUTOLOGIN, "etc/sddm.conf.d/dev.conf"),
    (PASSWORDS, "etc/shadow"),
    (SUDO, "etc/sudoers.d/dev"),
])
def test_a_symlink_is_not_read_from_the_host(tmp_path, script, name):
    root = write_image(tmp_path, IMAGE)
    (root / name).unlink(missing_ok=True)
    (root / name).symlink_to("/etc/hostname")
    assert check(script, root).returncode == 2


@pytest.mark.parametrize("display_manager", ["plasmalogin.service", None])
def test_a_display_manager_the_check_does_not_know_fails(tmp_path, display_manager):
    """A new display manager has its own autologin settings to read."""
    root = write_image(tmp_path, IMAGE, display_manager)
    assert check(AUTOLOGIN, root).returncode == 2


@pytest.mark.parametrize("extra, ok", [
    ({}, True),
    ({"etc/group": "nopasswdlogin:x:970:dev\n"}, False),
    ({"etc/shadow": "root::15289::::::\n"}, False),
    ({"etc/sudoers.d/dev": "%wheel ALL=(ALL) NOPASSWD: ALL\n"}, False),
])
def test_just_lint_runs_the_checks_on_the_image(tmp_path, extra, ok):
    """Run the body of the lint recipe with a fake podman."""
    justfile = (REPO / "Justfile").read_text()
    body = re.search(r"^lint:\n((?:    .*\n|\n)+)", justfile, re.MULTILINE)[1]
    body = re.sub(r"^    ", "", body, flags=re.MULTILINE)
    body = body.replace("{{image_name}}", "tromso").replace("{{image_tag}}", "latest")
    assert "{{" not in body
    root = write_image(tmp_path / "root", IMAGE | extra)
    log = tmp_path / "log"
    fakes = tmp_path / "bin"
    fakes.mkdir()
    for name, script in {
        "podman": f'echo "$*" >> "{log}"\n'
                  f'[ "$1 $2" != "image mount" ] || echo "{root}"\n',
        "sudo": 'exec "$@"\n',
    }.items():
        (fakes / name).write_text("#!/usr/bin/env bash\n" + script)
        (fakes / name).chmod(0o755)
    env = os.environ | {"PATH": f"{fakes}:{os.environ['PATH']}"}
    result = subprocess.run(
        ["bash", "-c", body], cwd=REPO, env=env,
        text=True, capture_output=True, check=False,
    )
    assert (result.returncode == 0) is ok, result.stderr
    calls = log.read_text()
    assert "bootc container lint" in calls
    assert "image mount tromso:latest" in calls
    assert "image umount tromso:latest" in calls, "the image stays mounted"
