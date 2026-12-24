#!/usr/bin/python3
"""Check that a built `-o aurora true` image has what an Apple Silicon Mac needs.

    check-aurora-image.py <OCI layout directory>

Reads the layers, then looks for the Aurora kernel and device trees, Aurora's
Mesa driver, the boot chain, the firmware handoff and the initramfs contents.
It does not boot anything. Needs python3 and, for the initramfs, zstd.
"""
import json
import posixpath
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

INITRAMFS_LIST = Path(__file__).resolve().with_name("initramfs-list.py")


def blob(layout, digest):
    algorithm, _, value = digest.partition(":")
    return layout / "blobs" / algorithm / value


def image_layers(layout):
    node = json.loads((layout / "index.json").read_text())
    while "manifests" in node:
        node = json.loads(blob(layout, node["manifests"][0]["digest"]).read_text())
    return [blob(layout, layer["digest"]) for layer in node["layers"]]


def read_image(layers, scratch):
    """Paths of the merged filesystem, and copies of the files to look into."""
    paths, kept = set(), {}
    for layer in layers:
        with tarfile.open(layer, "r:*") as tar:
            for member in tar:
                name = posixpath.normpath(member.name).lstrip("/")
                base = posixpath.basename(name)
                parent = posixpath.dirname(name)
                if base.startswith(".wh."):
                    gone = posixpath.join(parent, base[4:])
                    paths = {p for p in paths if p != gone and not p.startswith(gone + "/")}
                    continue
                paths.add(name)
                wanted = base == "initramfs.img" or (base == "config" and "/modules/" in name)
                if wanted and member.isfile():
                    target = scratch / str(len(kept))
                    with tar.extractfile(member) as source, open(target, "wb") as out:
                        while chunk := source.read(1 << 20):
                            out.write(chunk)
                    kept[name] = target
    return paths, kept


def initramfs_paths(image):
    result = subprocess.run(
        [sys.executable, "-I", str(INITRAMFS_LIST), str(image)],
        check=True, capture_output=True, text=True,
    )
    return result.stdout.splitlines()


def check(paths, kept, lister=initramfs_paths):
    """The list of what is missing or wrong; empty when the image is complete."""
    errors = []

    def has(suffix):
        return any(p == suffix or p.endswith("/" + suffix) for p in paths)

    kernels = sorted(
        p.split("/")[-2] for p in paths if p.startswith("usr/lib/modules/") and p.endswith("/vmlinuz")
    )
    if len(kernels) != 1 or "aurora" not in kernels[0]:
        return [f"expected one Aurora kernel in usr/lib/modules, found {kernels}"]
    modules = f"usr/lib/modules/{kernels[0]}"

    config = kept.get(f"{modules}/config")
    if config is None or "CONFIG_ARCH_APPLE=y\n" not in config.read_text():
        errors.append(f"{modules}/config does not set CONFIG_ARCH_APPLE=y")
    for path in (f"{modules}/dtbs/apple/t8103-j274.dtb",):
        if path not in paths:
            errors.append(f"missing {path}")
    for driver in ("nvme-apple.ko", "appledrm.ko"):
        if not any(p.startswith(modules + "/") and posixpath.basename(p).startswith(driver) for p in paths):
            errors.append(f"missing kernel module {driver}")

    for name in ("GL/default/lib/libvulkan_aurora.so", "GL/default/lib/dri/apple_dri.so"):
        if not has(name):
            errors.append(f"missing Mesa driver {name}")
    if not any("GL/default/lib/vulkan/icd.d/aurora_icd" in p for p in paths):
        errors.append("missing the aurora Vulkan ICD manifest")

    for path in (
        "usr/lib/aurora-boot/aura.bin",
        "usr/lib/aurora-boot/u-boot-nodtb.bin",
        "usr/bin/aurora-update-boot",
        "usr/libexec/aurora/aurora-load-vendor-firmware",
        "usr/lib/modprobe.d/aurora-blacklist.conf",
        "usr/lib/bootc/kargs.d/10-aurora.toml",
    ):
        if path not in paths:
            errors.append(f"missing {path}")

    initramfs = kept.get(f"{modules}/initramfs.img")
    if initramfs is None:
        errors.append(f"missing {modules}/initramfs.img")
        return errors
    listing = "\n".join(lister(initramfs))
    for name in (
        "nvme-apple.ko", "appledrm.ko", "dockchannel-hid.ko", "spi-hid-apple-of.ko",
        "aurora-load-vendor-firmware", "aurora-blacklist.conf", "aurora-firmware-initrd.service",
    ):
        if name not in listing:
            errors.append(f"{name} is not in the initramfs")
    return errors


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    layout = Path(argv[1])
    with tempfile.TemporaryDirectory(dir=layout.parent) as scratch:
        paths, kept = read_image(image_layers(layout), Path(scratch))
        errors = check(paths, kept)
    for error in errors:
        print(f"::error::{error}")
    print(f"{len(paths)} paths, {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
