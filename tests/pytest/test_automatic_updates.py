"""uupd is the only automatic updater in the image (tuna-os/tromso#801).

Pure source inspection.
"""

from pathlib import Path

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
