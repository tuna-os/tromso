"""Checks for the Apple Silicon (`aurora` option) elements and boot tool."""

import gzip
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOL = ROOT / "files/aurora/boot/aurora-update-boot"


class OptIn(unittest.TestCase):
    def test_option_defaults_off(self):
        conf = (ROOT / "project.conf").read_text()
        block = conf.split("\n  aurora:\n", 1)[1].split("\n(?):", 1)[0]
        self.assertIn("default: false", block)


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


class UpdateBoot(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = pathlib.Path(temp.name)
        self.write("boot/aura.bin", b"AURA")
        self.write("boot/u-boot-nodtb.bin", b"UBOOT")
        self.write("modules/1.0/dtbs/apple/t8103-j274.dtb", b"DTB1")
        self.write("modules/1.0/dtbs/apple/t6000-j314s.dtb", b"DTB0")
        self.write("compatible", b"apple,j274\0apple,t8103\0apple,arm-platform\0")
        self.write("esp/m1n1/boot.bin", b"OLD")

    def write(self, name, data):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def run_tool(self, *args):
        env = dict(
            os.environ,
            AURORA_BOOT_DIR=str(self.tmp / "boot"),
            AURORA_MODULES_DIR=str(self.tmp / "modules"),
            AURORA_DT_COMPATIBLE=str(self.tmp / "compatible"),
        )
        return subprocess.run(
            ["bash", str(TOOL), "--kernel", "1.0", *args],
            env=env, capture_output=True, text=True,
        )

    def assert_stage2(self, data):
        self.assertTrue(data.startswith(b"AURADTB0DTB1"), data)
        self.assertEqual(gzip.decompress(data[len(b"AURADTB0DTB1"):]), b"UBOOT")

    def test_output(self):
        result = self.run_tool("--output", str(self.tmp / "out.bin"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_stage2((self.tmp / "out.bin").read_bytes())

    def test_install_keeps_the_previous_image(self):
        result = self.run_tool("--install", str(self.tmp / "esp"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_stage2((self.tmp / "esp/m1n1/boot.bin").read_bytes())
        self.assertEqual((self.tmp / "esp/m1n1/boot.bin.old").read_bytes(), b"OLD")

    def test_install_refuses(self):
        cases = {
            "not a Mac": ("compatible", b"linux,dummy-virt\0"),
            "ctxr chip": ("compatible", b"apple,j614s\0apple,t8132\0"),
            "trial pending": ("esp/aura-try", b""),
        }
        for label, (name, data) in cases.items():
            with self.subTest(label):
                self.setUp()
                self.write(name, data)
                result = self.run_tool("--install", str(self.tmp / "esp"))
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual((self.tmp / "esp/m1n1/boot.bin").read_bytes(), b"OLD")


if __name__ == "__main__":
    unittest.main()
