"""The initramfs modules carry the signer of the image's kernel and modules (#789).

Each kernel build makes a new module-signing key with the same CN, so only the
certificate serial number (or key id) can show a stale initramfs. The fixtures
are synthetic: hand-made DER, newc cpio archives and a fake kernel. They need
no openssl and no root. Tests that need the zstd binary skip without it.
"""

import gzip
import lzma
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/check-initramfs-signers.py"
needs_zstd = pytest.mark.skipif(not shutil.which("zstd"), reason="no zstd binary")

VERSION = "6.18.0"
MODULE = "kernel/drivers/block/virtio_blk.ko.zst"
OLD = bytes.fromhex("11" * 20)
NEW = bytes.fromhex("22" * 20)
MAGIC = b"~Module signature appended~\n"


def der(tag, *parts):
    body = b"".join(parts)
    if len(body) < 128:
        return bytes([tag, len(body)]) + body
    size = len(body).to_bytes((len(body).bit_length() + 7) // 8, "big")
    return bytes([tag, 0x80 | len(size)]) + size + body


def signed(serial, key_id=False, body=b"\x7fELF module"):
    """A module with an appended PKCS#7 signature, as sign-file writes it."""
    cn = der(0x0C, b"Tromso default kernel build-time module key")
    name = der(0x30, der(0x31, der(0x30, der(0x06, b"\x55\x04\x03"), cn)))
    sid = der(0x80, serial) if key_id else der(0x30, name, der(0x02, serial))
    signer = der(0x30, der(0x02, b"\x01"), sid, der(0x04, b"s" * 512))
    signed_data = der(0x30, der(0x02, b"\x01"), der(0x31), der(0x30),
                      der(0x31, signer))
    pkcs7 = der(0x30, der(0x06, b"\x2a\x86\x48\x86\xf7\x0d\x01\x07\x02"),
                der(0xA0, signed_data))
    info = struct.pack(">BBBBB3xI", 0, 0, 2, 0, 0, len(pkcs7))
    return body + pkcs7 + info + MAGIC


def zstd(data):
    return subprocess.run(["zstd", "-q", "-c"], input=data,
                          capture_output=True, check=True).stdout


def cpio(files):
    out = bytearray()
    for name, data in [*files.items(), ("TRAILER!!!", b"")]:
        fields = [0, 0o100644, 0, 0, 1, 0, len(data), 0, 0, 0, 0,
                  len(name) + 1, 0]
        out += b"070701" + b"".join(b"%08X" % field for field in fields)
        out += name.encode() + b"\0"
        out += b"\0" * (-len(out) % 4)
        out += data
        out += b"\0" * (-len(out) % 4)
    out += b"\0" * (-len(out) % 512)
    return bytes(out)


def kernel(serial, compress=zstd):
    """A boot stub, the compressed payload, and the size the build appends."""
    cert = b"\x02" + bytes([len(serial)]) + serial + b"\x04\x14" + serial
    payload = b"\x7fELF" + b"\0" * 64 + cert + b"\0" * 64
    if compress is None:
        return payload
    return b"MZ" + b"\0" * 510 + compress(payload) + struct.pack("<I", len(payload))


def image(root, initramfs_modules, image_modules=None, vmlinuz=None,
          microcode=False):
    moddir = root / "usr/lib/modules" / VERSION
    moddir.mkdir(parents=True)
    if image_modules is None:
        image_modules = initramfs_modules
    for name, data in image_modules.items():
        path = moddir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(zstd(data) if name.endswith(".zst") else data)
    files = {"usr/lib/modules": b""}
    for name, data in initramfs_modules.items():
        files[f"usr/lib/modules/{VERSION}/{name}"] = (
            zstd(data) if name.endswith(".zst") else data)
    prefix = cpio({"kernel/x86/microcode/AuthenticAMD.bin": b"u" * 7}) if microcode else b""
    (moddir / "initramfs.img").write_bytes(prefix + zstd(cpio(files)))
    (moddir / "vmlinuz").write_bytes(vmlinuz if vmlinuz is not None else kernel(NEW))


def check(root):
    return subprocess.run([sys.executable, str(SCRIPT), str(root)],
                          capture_output=True, text=True, check=False)


def assert_fails(root, *messages):
    result = check(root)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "Traceback" not in result.stderr
    for message in messages:
        assert message in result.stdout


@needs_zstd
@pytest.mark.parametrize("name", [MODULE, "kernel/fs/erofs.ko"])
@pytest.mark.parametrize("key_id", [False, True])
def test_matching_signers_pass(tmp_path, name, key_id):
    image(tmp_path, {name: signed(NEW, key_id)})
    result = check(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr


@needs_zstd
@pytest.mark.parametrize("compress", [
    gzip.compress, lzma.compress, None,
], ids=["gzip", "xz", "uncompressed"])
def test_kernel_payload_formats(tmp_path, compress):
    image(tmp_path, {MODULE: signed(NEW)}, vmlinuz=kernel(NEW, compress))
    result = check(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr


@needs_zstd
def test_microcode_prefix(tmp_path):
    image(tmp_path, {MODULE: signed(OLD)}, {MODULE: signed(NEW)}, microcode=True)
    assert_fails(tmp_path, MODULE, "differs")


@needs_zstd
@pytest.mark.parametrize("key_id", [False, True])
def test_other_serial_with_same_cn_fails(tmp_path, key_id):
    image(tmp_path, {MODULE: signed(OLD, key_id)}, {MODULE: signed(NEW, key_id)})
    assert_fails(tmp_path, MODULE, "differs")


@needs_zstd
def test_stale_modules_that_agree_fail_against_the_kernel(tmp_path):
    image(tmp_path, {MODULE: signed(OLD)})
    assert_fails(tmp_path, MODULE, "not built into the kernel")


@needs_zstd
def test_unsigned_initramfs_module_fails(tmp_path):
    image(tmp_path, {MODULE: b"\x7fELF module"}, {MODULE: signed(NEW)})
    assert_fails(tmp_path, MODULE, "no signature")


@needs_zstd
def test_unsigned_image_module_fails(tmp_path):
    image(tmp_path, {MODULE: signed(NEW)}, {MODULE: b"\x7fELF module"})
    assert_fails(tmp_path, MODULE, "no signature")


@needs_zstd
def test_truncated_signature_fails(tmp_path):
    broken = b"x" + struct.pack(">BBBBB3xI", 0, 0, 2, 0, 0, 1) + MAGIC
    image(tmp_path, {MODULE: broken})
    assert_fails(tmp_path, MODULE, "signature")


@needs_zstd
def test_module_missing_from_image_fails(tmp_path):
    image(tmp_path, {MODULE: signed(NEW)}, {})
    assert_fails(tmp_path, MODULE, "not in the image")


@needs_zstd
def test_initramfs_without_modules_fails(tmp_path):
    image(tmp_path, {"extra/other.ko": signed(NEW)})
    assert_fails(tmp_path, "no kernel modules")


@needs_zstd
def test_unknown_module_compression_fails(tmp_path):
    image(tmp_path, {MODULE: signed(NEW), "kernel/a.ko.lz4": b"x"})
    assert_fails(tmp_path, "kernel/a.ko.lz4")


@needs_zstd
def test_unreadable_kernel_payload_fails(tmp_path):
    image(tmp_path, {MODULE: signed(NEW)}, vmlinuz=b"MZ" + b"\0" * 600)
    assert_fails(tmp_path, "cannot decompress")


@needs_zstd
def test_missing_initramfs_fails(tmp_path):
    image(tmp_path, {MODULE: signed(NEW)})
    (tmp_path / "usr/lib/modules" / VERSION / "initramfs.img").unlink()
    assert_fails(tmp_path, "initramfs.img")


def test_image_without_a_kernel_fails(tmp_path):
    assert_fails(tmp_path, "no kernel")
