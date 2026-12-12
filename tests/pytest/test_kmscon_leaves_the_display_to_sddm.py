"""kmscon must not take the virtual terminals on the installed system.

kmsconvt@.service installs itself as the autovt@.service alias. Enabled, it
holds /dev/dri/card0 and SDDM's kwin_wayland cannot open the device ("Device
or resource busy"), so the greeter and the user session stay blank. That is
what tuna-os/tromso image-installer run 48931992421 showed at stages 5 to 7
(first-boot-setup, desktop-status, switch-rollback). The live medium masks
kmsconvt@ for the same reason (tromso/src/configure-live.sh); the installed
system disables it by preset so autovt@ falls back to getty@.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRESET = ROOT / "files" / "kmscon" / "91-kmscon.preset"
ELEMENT = ROOT / "elements" / "kde-linux-deps" / "kmscon.bst"


def directives(path):
    lines = (line.split("#", 1)[0].split() for line in path.read_text().splitlines())
    return [tuple(words) for words in lines if words]


def test_the_preset_disables_the_kmscon_virtual_terminals():
    assert ("disable", "kmsconvt@.service") in directives(PRESET)


def test_no_preset_enables_them():
    for preset in ROOT.rglob("*.preset"):
        for words in directives(preset):
            assert not (words[0] == "enable" and words[1].startswith("kmsconvt")), preset


def test_the_element_installs_that_preset():
    text = ELEMENT.read_text()
    assert "path: files/kmscon/91-kmscon.preset" in text
    assert "system-preset" in text and "91-kmscon.preset" in text
