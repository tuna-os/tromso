"""scripts/check-aurora-image.py against a small made-up OCI layout."""

import hashlib
import importlib.util
import io
import json
import pathlib
import tarfile
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("check_image", ROOT / "scripts/check-aurora-image.py")
check_image = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_image)

K = "usr/lib/modules/7.0.0-aurora"
FRONT = "usr/libexec/tunaos/aurora-bootbin"
UNITS = "usr/lib/systemd/system"
# Only the functions of Aurora's updater that the check calls.
BOOTCHAIN = """
from datetime import datetime
UBOOT_MINIMUMS = (((1, 0), '20261220000000', 'e03891d1'),)
def aura_tag(image):
    return image[len(b'aura '):].decode() if image.startswith(b'aura ') else None
def aura_release(version, aura=False):
    return tuple(map(int, version.split('.'))) if version else None
def uboot_source(uboot):
    if not uboot.startswith(b'u-boot '):
        return None
    return datetime.strptime(uboot[len(b'u-boot '):].decode(), '%Y%m%d%H%M%S'), None
"""
BODIES = {
    f"{K}/config": "CONFIG_ARCH_APPLE=y\nCONFIG_ARM64_CTXR_EXECMEM=y\n",
    "usr/libexec/aurora/bootchain.py": BOOTCHAIN,
    "usr/lib/aurora-boot/aura.bin": "aura 1.0",
    "usr/lib/aurora-boot/u-boot-nodtb.bin": "u-boot 20261223000000",
    "etc/sysconfig/update-aura": f"PATH=/{FRONT}:$PATH\n",
    f"{UNITS}/aurora-stage2-commit.service.d/50-tunaos-bootbin.conf": f"ExecStartPost=/{FRONT}/refresh\n",
}
LINKS = {f"{K}/dtb": "dtbs", "usr/sbin": "bin"}
FILES = [
    f"{K}/vmlinuz", f"{K}/dtbs/apple/t8103-j274.dtb", f"{K}/kernel/nvme-apple.ko.zst",
    f"{K}/kernel/appledrm.ko.zst", f"{K}/initramfs.img",
    "usr/lib/aarch64-linux-gnu/GL/default/lib/libvulkan_aurora.so",
    "usr/lib/aarch64-linux-gnu/GL/default/lib/dri/apple_dri.so",
    "usr/lib/aarch64-linux-gnu/GL/default/lib/vulkan/icd.d/aurora_icd.aarch64.json",
    "usr/lib/aurora-boot/aura.bin", "usr/lib/aurora-boot/u-boot-nodtb.bin",
    *check_image.UPDATER, *(f"usr/bin/{command}" for command in check_image.COMMANDS),
    f"{K}/dtb-abi", "usr/libexec/aurora/aurora-load-vendor-firmware",
    "usr/lib/modprobe.d/aurora-blacklist.conf", "usr/lib/bootc/kargs.d/10-aurora.toml",
]
INITRAMFS = [
    "nvme-apple.ko", "appledrm.ko", "dockchannel-hid.ko", "spi-hid-apple-of.ko",
    "aurora-load-vendor-firmware", "aurora-blacklist.conf", "aurora-firmware-initrd.service",
]


def layout(root, names, bodies, links):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as tar:
        for name in dict.fromkeys(names + [f"{K}/config"]):
            body = bodies.get(name, "").encode()
            info = tarfile.TarInfo("./" + name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
        for name, target in links.items():
            info = tarfile.TarInfo("./" + name)
            info.type, info.linkname = tarfile.SYMTYPE, target
            tar.addfile(info)

    def put(body):
        digest = hashlib.sha256(body).hexdigest()
        (root / "blobs/sha256").mkdir(parents=True, exist_ok=True)
        (root / "blobs/sha256" / digest).write_bytes(body)
        return {"digest": "sha256:" + digest}

    manifest = put(json.dumps({"layers": [put(data.getvalue())]}).encode())
    (root / "index.json").write_text(json.dumps({"manifests": [manifest]}))


class CheckImage(unittest.TestCase):
    def errors(self, names, initramfs=INITRAMFS, bodies={}, links=LINKS):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp) / "image"
            scratch = pathlib.Path(temp) / "scratch"
            scratch.mkdir(parents=True)
            layout(root, names, BODIES | bodies, links)
            image = check_image.read_image(check_image.image_layers(root), scratch)
            return check_image.check(*image, lister=lambda _: initramfs)

    def test_complete(self):
        self.assertEqual(self.errors(FILES), [])

    def test_each_missing_part_is_reported(self):
        for name in FILES:
            with self.subTest(name):
                self.assertTrue(self.errors([f for f in FILES if f != name]))

    def test_each_missing_link_is_reported(self):
        for name in LINKS:
            with self.subTest(name):
                rest = {k: v for k, v in LINKS.items() if k != name}
                self.assertTrue(self.errors(FILES, links=rest))

    def test_wrong_contents_are_reported(self):
        cases = {
            "no CTXR_EXECMEM": (f"{K}/config", "CONFIG_ARCH_APPLE=y\n"),
            "unversioned aura": ("usr/lib/aurora-boot/aura.bin", "m1n1"),
            "U-Boot of unknown source": ("usr/lib/aurora-boot/u-boot-nodtb.bin", "U-Boot"),
            "U-Boot older than aura needs": ("usr/lib/aurora-boot/u-boot-nodtb.bin", "u-boot 20261201000000"),
            "front not on PATH": ("etc/sysconfig/update-aura", "# PATH=\n"),
            "no refresh at boot": (f"{UNITS}/aurora-stage2-commit.service.d/50-tunaos-bootbin.conf", "[Service]\n"),
        }
        for label, (name, body) in cases.items():
            with self.subTest(label):
                self.assertEqual(len(self.errors(FILES, bodies={name: body})), 1)

    def test_initramfs_without_the_disk_driver(self):
        self.assertIn("nvme-apple.ko is not in the initramfs", self.errors(FILES, INITRAMFS[1:]))


if __name__ == "__main__":
    unittest.main()
