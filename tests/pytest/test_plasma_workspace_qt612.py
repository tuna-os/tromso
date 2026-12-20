"""plasma-workspace must adapt appmenu.cpp to the Qt 6.12 private Wayland API."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_appmenu_set_last_input_device_uses_surface():
    data = yaml.safe_load((ROOT / "elements/kde/plasma/plasma-workspace.bst").read_text())
    cmds = "\n".join(data["config"]["configure-commands"]["(<)"])
    assert "appmenu/appmenu.cpp" in cmds
    assert "waylandWindow->waylandSurface()" in cmds
