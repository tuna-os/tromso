#!/usr/bin/python3
"""Check that a built `-o aurora true` image has what an Apple Silicon Mac needs.

    check-aurora-image.py <OCI layout directory>

Reads the layers, then looks for the Aurora kernel and device trees, Aurora's
Mesa driver, the boot chain and its updater, the firmware handoff and the
initramfs contents. The image's own updater reads the image's aura and U-Boot,
to show that it can order them. It does not boot anything. Needs python3 and,
for the initramfs, zstd.
"""
import importlib.util
import json
import posixpath
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

INITRAMFS_LIST = Path(__file__).resolve().with_name("initramfs-list.py")

BOOTCHAIN = "usr/libexec/aurora/bootchain.py"
AURA = "usr/lib/aurora-boot/aura.bin"
UBOOT = "usr/lib/aurora-boot/u-boot-nodtb.bin"
SYSCONFIG = "etc/sysconfig/update-aura"
COMMIT_DROPIN = "usr/lib/systemd/system/aurora-stage2-commit.service.d/50-tunaos-bootbin.conf"
FRONT = "usr/libexec/tunaos/aurora-bootbin"

# update-aura, the bootc front, and the units that run them at boot.
UPDATER = (
    "usr/bin/update-aura",
    BOOTCHAIN,
    "usr/libexec/aurora/aurora-stage2-commit",
    "usr/libexec/aurora/mount-system-esp.sh",
    f"{FRONT}/aurora_bootbin.py",
    f"{FRONT}/python3",
    f"{FRONT}/refresh",
    SYSCONFIG,
    COMMIT_DROPIN,
    "usr/lib/systemd/system/aurora-stage2-commit.service",
    "usr/lib/systemd/system/aurora-stage2-guard.service",
    "usr/lib/systemd/system/aurora-stage2-guard.timer",
    "usr/lib/systemd/system/multi-user.target.wants/aurora-stage2-commit.service",
    "usr/lib/systemd/system/timers.target.wants/aurora-stage2-guard.timer",
    "usr/share/aura/monitor-free",
)
# The programs they run.
COMMANDS = (
    "bash", "blockdev", "dtc", "fdtget", "findmnt", "flock", "grep", "lsblk",
    "mount", "mountpoint", "python3", "umount",
)


def blob(layout, digest):
    algorithm, _, value = digest.partition(":")
    return layout / "blobs" / algorithm / value


def image_layers(layout):
    node = json.loads((layout / "index.json").read_text())
    while "manifests" in node:
        node = json.loads(blob(layout, node["manifests"][0]["digest"]).read_text())
    return [blob(layout, layer["digest"]) for layer in node["layers"]]


def read_image(layers, scratch):
    """Paths of the merged filesystem, its symlinks, and copies of the files to look into."""
    paths, links, kept = set(), {}, {}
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
                if member.issym():
                    links[name] = member.linkname
                else:
                    links.pop(name, None)
                wanted = (
                    base == "initramfs.img" or (base == "config" and "/modules/" in name)
                    or name in (BOOTCHAIN, AURA, UBOOT, SYSCONFIG, COMMIT_DROPIN)
                )
                if wanted and member.isfile():
                    target = scratch / str(len(kept))
                    with tar.extractfile(member) as source, open(target, "wb") as out:
                        while chunk := source.read(1 << 20):
                            out.write(chunk)
                    kept[name] = target
    return paths, links, kept


def stage2_versions(kept):
    """Errors if the image's updater cannot order the image's aura and U-Boot.

    update-aura keeps the boot.bin on the ESP when the new one carries a U-Boot
    of unknown source, so an image that fails here would never update it.
    """
    if not all(name in kept for name in (BOOTCHAIN, AURA, UBOOT)):
        return []  # reported as missing
    spec = importlib.util.spec_from_loader("bootchain", loader=None)
    bootchain = importlib.util.module_from_spec(spec)
    exec(compile(kept[BOOTCHAIN].read_bytes(), BOOTCHAIN, "exec"), bootchain.__dict__)
    errors = []
    release = bootchain.aura_release(bootchain.aura_tag(kept[AURA].read_bytes()), aura=True)
    if release is None:
        errors.append(f"update-aura reads no aura version from {AURA}")
    source = bootchain.uboot_source(kept[UBOOT].read_bytes())
    if source is None:
        errors.append(f"update-aura cannot tell the source of {UBOOT}, so it would keep the old boot.bin")
    if release is None or source is None:
        return errors
    for minimum, stamp, commit in bootchain.UBOOT_MINIMUMS:
        if release >= minimum:
            if source[0].strftime("%Y%m%d%H%M%S") < stamp:
                errors.append(f"{UBOOT} is older than the U-Boot {commit} that this aura needs")
            break
    return errors


def initramfs_paths(image):
    result = subprocess.run(
        [sys.executable, "-I", str(INITRAMFS_LIST), str(image)],
        check=True, capture_output=True, text=True,
    )
    return result.stdout.splitlines()


def check(paths, links, kept, lister=initramfs_paths):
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
    text = config.read_text() if config else ""
    # CTXR_EXECMEM: what an aura without the monitor needs of the kernel.
    for option in ("CONFIG_ARCH_APPLE=y", "CONFIG_ARM64_CTXR_EXECMEM=y"):
        if f"{option}\n" not in text:
            errors.append(f"{modules}/config does not set {option}")
    if links.get(f"{modules}/dtb") != "dtbs":
        errors.append(f"{modules}/dtb is not a link to dtbs, where update-aura looks for the device trees")
    for path in (f"{modules}/dtbs/apple/t8103-j274.dtb", f"{modules}/dtb-abi"):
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
        AURA,
        UBOOT,
        *UPDATER,
        *(f"usr/bin/{command}" for command in COMMANDS),
        "usr/libexec/aurora/aurora-load-vendor-firmware",
        "usr/lib/modprobe.d/aurora-blacklist.conf",
        "usr/lib/bootc/kargs.d/10-aurora.toml",
    ):
        if path not in paths:
            errors.append(f"missing {path}")

    # aurora-stage2-commit runs /usr/sbin/update-aura.
    if links.get("usr/sbin") not in ("bin", "/usr/bin") and "usr/sbin/update-aura" not in paths:
        errors.append("/usr/sbin/update-aura does not resolve")
    for name, line in (
        (SYSCONFIG, f"PATH=/{FRONT}:$PATH"),
        (COMMIT_DROPIN, f"ExecStartPost=/{FRONT}/refresh"),
    ):
        if name in kept and line not in kept[name].read_text().splitlines():
            errors.append(f"{name} does not have the line {line}")
    errors += stage2_versions(kept)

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
        paths, links, kept = read_image(image_layers(layout), Path(scratch))
        errors = check(paths, links, kept)
    for error in errors:
        print(f"::error::{error}")
    print(f"{len(paths)} paths, {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
