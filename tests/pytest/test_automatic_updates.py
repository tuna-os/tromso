"""uupd is the only automatic updater in the image (tuna-os/tromso#801).

Source inspection, plus the `ujust` update recipes run against stub commands.
"""

import re
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
ELEMENTS = REPO / "elements" / "tromso"
SHIPPED = REPO / "files" / "tromso" / "aurora-common" / "system_files" / "shared"


def _element(name):
    return yaml.safe_load((ELEMENTS / name).read_text(encoding="utf-8"))


def _commands(name, key="install-commands"):
    return "\n".join(_element(name)["config"][key])


def test_uupd_is_in_the_image_stack():
    assert "tromso/uupd.bst" in _element("deps.bst")["depends"]
    assert '"%{install-root}%{bindir}/uupd"' in _commands("uupd.bst")


def test_uupd_ships_only_the_program():
    # projectbluefin/common owns the units, preset, config and polkit rule.
    # Overlaps are not fatal (project.conf), so a second copy here would win or
    # lose by staging order, and an /etc polkit rule would hide Common's.
    commands = _commands("uupd.bst")
    for path in ("systemd", "polkit", "config.json", "%{sysconfdir}"):
        assert path not in commands, path
    assert "tromso/bluefin-common.bst" in _element("deps.bst")["depends"]
    preset = SHIPPED / "usr/lib/systemd/system-preset/01-uupd.preset"
    assert "enable uupd.timer" in preset.read_text(encoding="utf-8").splitlines()


def test_bootc_auto_apply_timer_is_masked():
    # `bootc upgrade --apply` restarts the machine without asking. A mask in
    # /etc wins over a preset and over an enablement link that already exists.
    mask = (
        'ln -sf /dev/null "%{install-root}/etc/systemd/system/bootc-fetch-apply-updates.timer"'
    )
    lines = [line.strip() for line in _commands("system-config.bst", "commands").splitlines()]
    assert mask in lines
    runtime = _element("system-config.bst")["public"]["bst"]["split-rules"]["runtime"]["(>)"]
    assert "%{sysconfdir}/systemd/system/bootc-fetch-apply-updates.timer" in runtime


def _run_recipe(tmp_path, name, choice=""):
    """Run one update.just recipe; return every command it gave the system."""
    text = (SHIPPED / "usr/share/ublue-os/just/update.just").read_text(encoding="utf-8")
    recipe = re.search(rf"^{name}\b.*:\n((?:(?:    .*)?\n)+)", text, re.M).group(1)
    script = tmp_path / "recipe.sh"
    script.write_text(re.sub(r"^    ", "", recipe, flags=re.M), encoding="utf-8")

    log = tmp_path / "log"
    log.touch()
    # A Tromsø system: there is no rpm-ostree on PATH, and no update is running.
    stubs = {
        "sudo": '"$@"',
        "bootc": 'echo "bootc $*" >>"$LOG"',
        "flatpak": "true",
        "gum": f'echo "{choice}"',
        "systemctl": 'echo "systemctl $*" >>"$LOG"; [ "$1" != is-active ]',
        "grep": '/usr/bin/grep "$@"',
    }
    for stub, body in stubs.items():
        path = tmp_path / stub
        path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        path.chmod(0o755)
    env = {"PATH": str(tmp_path), "LOG": str(log)}
    subprocess.run(["/bin/bash", str(script)], env=env, check=True)
    return log.read_text(encoding="utf-8").splitlines()


def test_ujust_update_stages_with_bootc_and_does_not_restart(tmp_path):
    # tuna-os/tromso#808: no `--apply`, so the new image waits for a reboot.
    calls = _run_recipe(tmp_path, "update")
    assert [call for call in calls if call.startswith("bootc")] == ["bootc upgrade"]
    assert not [call for call in calls if "reboot" in call]


@pytest.mark.parametrize(
    "choice,expected",
    (
        # uupd-resume.timer is only enabled, not started: starting it would run
        # an update 20 minutes later, though the machine did not sleep.
        (
            "Enable",
            [
                "systemctl enable uupd.timer uupd-resume.timer",
                "systemctl start uupd.timer",
            ],
        ),
        ("Disable", ["systemctl disable --now uupd.timer uupd-resume.timer"]),
    ),
)
def test_toggle_updates_changes_both_uupd_timers(tmp_path, choice, expected):
    calls = _run_recipe(tmp_path, "toggle-updates", choice)
    assert [c for c in calls if c.split()[1] in ("enable", "disable", "start")] == expected


def test_update_recipes_do_not_call_rpm_ostree():
    text = (SHIPPED / "usr/share/ublue-os/just/update.just").read_text(encoding="utf-8")
    assert "rpm-ostree" not in text


def test_uupd_builds_without_cgo():
    # Go defaults to CGO_ENABLED=1, and the element has no C compiler, so
    # `runtime/cgo` fails to build.
    commands = _commands("uupd.bst", "build-commands")
    builds = [line.strip() for line in commands.splitlines() if "go build" in line]
    assert builds
    assert all(line.startswith("CGO_ENABLED=0 go build ") for line in builds), builds


def test_uupd_links_internally_without_cgo():
    # freedesktop-sdk's default go_ldflags carries `-linkmode=external`, which
    # needs cgo. With CGO_ENABLED=0 Go rejects it, so the element overrides it.
    element = _element("uupd.bst")
    ldflags = element["variables"]["go_ldflags"]
    assert "-linkmode=external" not in ldflags
    assert "-compressdwarf=false" in ldflags
    assert "-linkmode=external" not in _commands("uupd.bst", "build-commands")
    assert "-linkmode=external" not in str(element["variables"].get("GOFLAGS", ""))
