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
FILES = [
    f"{K}/vmlinuz", f"{K}/dtbs/apple/t8103-j274.dtb", f"{K}/kernel/nvme-apple.ko.zst",
    f"{K}/kernel/appledrm.ko.zst", f"{K}/initramfs.img",
    "usr/lib/aarch64-linux-gnu/GL/default/lib/libvulkan_aurora.so",
    "usr/lib/aarch64-linux-gnu/GL/default/lib/dri/apple_dri.so",
    "usr/lib/aarch64-linux-gnu/GL/default/lib/vulkan/icd.d/aurora_icd.aarch64.json",
    "usr/lib/aurora-boot/aura.bin", "usr/lib/aurora-boot/u-boot-nodtb.bin",
    "usr/bin/aurora-update-boot", "usr/libexec/aurora/aurora-load-vendor-firmware",
    "usr/lib/modprobe.d/aurora-blacklist.conf", "usr/lib/bootc/kargs.d/10-aurora.toml",
]
INITRAMFS = [
    "nvme-apple.ko", "appledrm.ko", "dockchannel-hid.ko", "spi-hid-apple-of.ko",
    "aurora-load-vendor-firmware", "aurora-blacklist.conf", "aurora-firmware-initrd.service",
]


def layout(root, names):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as tar:
        for name in names + [f"{K}/config"]:
            body = b"CONFIG_ARCH_APPLE=y\n"
            info = tarfile.TarInfo("./" + name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))

    def put(body):
        digest = hashlib.sha256(body).hexdigest()
        (root / "blobs/sha256").mkdir(parents=True, exist_ok=True)
        (root / "blobs/sha256" / digest).write_bytes(body)
        return {"digest": "sha256:" + digest}

    manifest = put(json.dumps({"layers": [put(data.getvalue())]}).encode())
    (root / "index.json").write_text(json.dumps({"manifests": [manifest]}))


class CheckImage(unittest.TestCase):
    def errors(self, names, initramfs=INITRAMFS):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp) / "image"
            scratch = pathlib.Path(temp) / "scratch"
            scratch.mkdir(parents=True)
            layout(root, names)
            paths, kept = check_image.read_image(check_image.image_layers(root), scratch)
            return check_image.check(paths, kept, lister=lambda _: initramfs)

    def test_complete(self):
        self.assertEqual(self.errors(FILES), [])

    def test_each_missing_part_is_reported(self):
        for name in FILES:
            with self.subTest(name):
                self.assertTrue(self.errors([f for f in FILES if f != name]))

    def test_initramfs_without_the_disk_driver(self):
        self.assertIn("nvme-apple.ko is not in the initramfs", self.errors(FILES, INITRAMFS[1:]))


if __name__ == "__main__":
    unittest.main()
