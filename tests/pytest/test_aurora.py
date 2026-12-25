"""Checks for the Apple Silicon (`aurora` option) elements and boot updater."""

import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BOOTBIN = ROOT / "files/aurora/bootbin"


class OptIn(unittest.TestCase):
    def test_option_defaults_off(self):
        conf = (ROOT / "project.conf").read_text()
        block = conf.split("\n  aurora:\n", 1)[1].split("\n(?):", 1)[0]
        self.assertIn("default: false", block)


class Updater(unittest.TestCase):
    """files/aurora/bootbin on a stand-in for Aurora's package.

    tunaOS tests the front itself against Aurora's real updater
    (tests/aurora_updater/bootbin.py).
    """

    def test_pins(self):
        element = (ROOT / "elements/aurora/update-aura.bst").read_text()
        self.assertRegex(element, r"releases/download/[^/]+/update-aura-\S+\.rpm")
        self.assertRegex(element, r"\n  ref: [0-9a-f]{64}\n")

    def test_install_puts_the_front_on_the_command(self):
        with tempfile.TemporaryDirectory() as temp:
            image = pathlib.Path(temp)
            for name, text in {
                "usr/bin/update-aura": "source /etc/sysconfig/update-aura\npython3 /usr/libexec/aurora/bootchain.py\n",
                "usr/lib/systemd/system/aurora-stage2-commit.service": "[Service]\n",
                "etc/sysconfig/update-aura": "# Aurora's\n",
            }.items():
                (image / name).parent.mkdir(parents=True, exist_ok=True)
                (image / name).write_text(text)
            subprocess.run(
                ["bash", str(BOOTBIN / "install-aurora-bootbin.sh")],
                env={**os.environ, "DESTDIR": str(image)}, check=True,
            )
            front = "usr/libexec/tunaos/aurora-bootbin"
            self.assertIn(f"\nPATH=/{front}:$PATH\n", (image / "etc/sysconfig/update-aura").read_text())
            for name in ("aurora_bootbin.py", "python3", "refresh"):
                self.assertTrue(os.access(image / front / name, os.X_OK), name)


class Mesa(unittest.TestCase):
    def test_auto_features_stay_auto(self):
        """project.conf enables every auto feature, which made meson require libdisplay-info."""
        lines = (ROOT / "elements/aurora/mesa.bst").read_text().splitlines()
        meson_global = [l for l in lines if l.lstrip().startswith("meson-global:")]
        self.assertEqual(len(meson_global), 1)
        self.assertNotIn("--auto-features", meson_global[0])


class MesaSubprojects(unittest.TestCase):
    def test_mesa_brings_the_wayland_protocols_it_needs(self):
        """This freedesktop-sdk's wayland-protocols is older than Aurora's Mesa accepts."""
        text = (ROOT / "elements/aurora/mesa.bst").read_text()
        self.assertIn("directory: subprojects/wayland-protocols-1.50\n", text)


if __name__ == "__main__":
    unittest.main()
