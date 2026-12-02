"""The image opts in to bootc's dracut module (tuna-os/tromso#600).

bootc's 51bootc module never installs itself (check() returns 255); a base
image opts in with bootc's 10-bootc-base.conf. Tromso's own initramfs is not
a dracut one, but a dracut run in the image (the tunaOS live medium) made an
initramfs without bootc-root-setup.service, and switch-root failed.

Pure source inspection: stdlib only.
"""

import re
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SYSTEM_CONFIG = (REPO / "elements/tromso/system-config.bst").read_text()
CONF = "%{indep-libdir}/dracut/dracut.conf.d/10-bootc-base.conf"
INITRAMFS_BOOTC = (REPO / "files/kde-linux-system/generate-initramfs/modules"
                   / "50-bootc/module.sh").read_text()


def _heredoc(target):
    tail = SYSTEM_CONFIG[SYSTEM_CONFIG.index(target):]
    return textwrap.dedent(re.search(r"<<'EOF'\n(.*?)\n\s*EOF", tail, re.S)[1])


def test_dracut_conf_adds_the_bootc_module():
    conf = _heredoc(f'{CONF}" <<')
    modules = re.findall(r'^add_dracutmodules\+="([^"]*)"', conf, re.MULTILINE)
    assert modules, conf
    assert "bootc" in " ".join(modules).split()
    assert re.search(r"^hostonly=no$", conf, re.MULTILINE)


def test_dracut_conf_ships_in_the_runtime_domain():
    rules = SYSTEM_CONFIG[SYSTEM_CONFIG.index("split-rules:"):]
    assert f"- '{CONF}'" in rules


def test_tromso_initramfs_still_wants_bootc_root_setup():
    # The image's own initramfs takes the unit from the sandbox; keep both
    # paths in step.
    assert "/usr/lib/systemd/system/bootc-root-setup.service" in INITRAMFS_BOOTC
    assert "initrd-root-fs.target.wants/bootc-root-setup.service" in INITRAMFS_BOOTC
