#!/usr/bin/env python3
"""Fail when the initramfs modules do not match the kernel's signing key (#789).

Each kernel build signs its modules with a new key, but the initramfs has its
own cache entry. A stale initramfs (or stale image modules) makes Secure Boot
refuse the modules. The signer CN is the same on every build, so this compares
the certificate serial number or key id.

Usage: check-initramfs-signers.py ROOT   (ROOT is a mounted image)

Only modules below kernel/ are checked: others may use a different key.
"""

import lzma
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path

MAGIC = b"~Module signature appended~\n"
# struct module_signature: algo, hash, id_type, signer_len, key_id_len, pad, sig_len
INFO = struct.Struct(">BBBBB3xI")
ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"


class CheckError(Exception):
    pass


def unzstd(data):
    return subprocess.run(["zstd", "-dcq"], input=data, capture_output=True,
                          check=False)


def decompress_zstd(data, what):
    result = unzstd(data)
    if result.returncode:
        raise CheckError(f"{what}: zstd failed: {result.stderr.decode().strip()}")
    return result.stdout


def cpio_entries(data):
    """Yield (name, content) of one newc archive; return the offset after it."""
    offset = 0
    while True:
        header = data[offset:offset + 110]
        if len(header) < 110 or header[:6] not in (b"070701", b"070702"):
            raise CheckError("initramfs.img: bad or truncated cpio archive")
        size = int(header[54:62], 16)
        name_size = int(header[94:102], 16)
        name_end = offset + 110 + name_size
        name = data[offset + 110:name_end - 1].decode()
        start = (name_end + 3) & ~3
        offset = (start + size + 3) & ~3
        if name == "TRAILER!!!":
            return offset
        yield name, data[start:start + size]


def initramfs_entries(data):
    """Skip the uncompressed microcode archive, then read the zstd one."""
    while data.startswith(b"0707"):
        entries = cpio_entries(data)
        try:
            while True:
                next(entries)
        except StopIteration as end:
            data = data[end.value:].lstrip(b"\0")
    if not data.startswith(ZSTD_MAGIC):
        raise CheckError("initramfs.img: no zstd-compressed cpio archive")
    yield from cpio_entries(decompress_zstd(data, "initramfs.img"))


def der(data, offset=0):
    """Return (tag, content, whole element, next offset) of a DER element."""
    tag, length = data[offset], data[offset + 1]
    start = offset + 2
    if length & 0x80:
        count = length & 0x7F
        length = int.from_bytes(data[start:start + count], "big")
        start += count
    end = start + length
    if end > len(data):
        raise IndexError
    return tag, data[start:end], data[offset:end], end


def children(data):
    offset = 0
    while offset < len(data):
        tag, content, whole, offset = der(data, offset)
        yield tag, content, whole


def signer(module, what):
    """Return (identifier, bytes that the signer's certificate holds)."""
    if not module.endswith(MAGIC):
        raise CheckError(f"{what}: module has no signature")
    try:
        end = len(module) - len(MAGIC) - INFO.size
        sig_len = INFO.unpack_from(module, end)[-1]
        pkcs7 = der(module[end - sig_len:end])[1]
        signed_data = der(list(children(pkcs7))[1][1])[1]
        signer_infos = list(children(signed_data))[-1][1]
        tag, sid, whole = list(children(der(signer_infos)[1]))[1]
        if tag == 0x30:  # IssuerAndSerialNumber
            needle = list(children(sid))[1][2]
        elif tag == 0x80:  # SubjectKeyIdentifier
            needle = der(b"\x04" + whole[1:])[2]
        else:
            raise IndexError
    except (IndexError, struct.error):
        raise CheckError(f"{what}: cannot parse the module signature") from None
    return whole, needle


def read_module(name, data):
    if name.endswith(".zst"):
        return decompress_zstd(data, name)
    return data


def kernel_payloads(vmlinuz):
    """The kernel image and each payload that decompresses out of it.

    bzImage, EFI zboot and plain compressed images all hold a normal zstd,
    gzip or xz stream. Data follows the stream, so a decompressor may report
    an error after it wrote the whole payload.
    """
    payloads = [vmlinuz]
    magics = b"|".join(map(re.escape, (ZSTD_MAGIC, b"\x1f\x8b\x08", b"\xfd7zXZ\0")))
    for match in re.finditer(magics, vmlinuz):
        stream = vmlinuz[match.start():]
        try:
            if match[0] == ZSTD_MAGIC:
                payload = unzstd(stream).stdout
            elif match[0].startswith(b"\x1f"):
                payload = zlib.decompressobj(wbits=31).decompress(stream)
            else:
                payload = lzma.LZMADecompressor().decompress(stream)
        except (zlib.error, lzma.LZMAError):
            continue
        if payload:
            payloads.append(payload)
    # ELF, or the arm64 Image header: nothing to decompress
    if len(payloads) == 1 and not (vmlinuz.startswith(b"\x7fELF")
                                   or vmlinuz[56:60] == b"ARM\x64"):
        raise CheckError("vmlinuz: cannot decompress the kernel payload")
    return payloads


def check_version(moddir):
    """Return the number of initramfs modules checked."""
    version = moddir.name
    prefix = f"usr/lib/modules/{version}/"
    payloads = kernel_payloads((moddir / "vmlinuz").read_bytes())
    built_in = {}
    count = 0
    for entry, data in initramfs_entries((moddir / "initramfs.img").read_bytes()):
        entry = entry.removeprefix("./")
        relative = entry.removeprefix(prefix)
        if relative == entry or not relative.startswith("kernel/"):
            continue
        if not re.search(r"\.ko(\.\w+)?$", relative):
            continue
        what = f"initramfs {entry}"
        if not relative.endswith((".ko", ".ko.zst")):
            raise CheckError(f"{what}: unsupported module compression")
        identifier, needle = signer(read_module(entry, data), what)
        in_image = moddir / relative
        if not in_image.is_file():
            raise CheckError(f"{what}: module is not in the image")
        image_identifier, _ = signer(
            read_module(relative, in_image.read_bytes()), f"image {entry}")
        if identifier != image_identifier:
            raise CheckError(f"{what}: signer differs from the image's module")
        if needle not in built_in:
            built_in[needle] = any(needle in payload for payload in payloads)
        if not built_in[needle]:
            raise CheckError(f"{what}: signing key is not built into the kernel")
        count += 1
    if not count:
        raise CheckError(f"initramfs of {version} holds no kernel modules")
    return count


def main(argv):
    if len(argv) != 2:
        print(f"usage: {argv[0]} ROOT", file=sys.stderr)
        return 2
    try:
        versions = sorted(p for p in Path(argv[1], "usr/lib/modules").glob("*")
                          if p.is_dir())
        if not versions:
            raise CheckError("no kernel in usr/lib/modules")
        for moddir in versions:
            count = check_version(moddir)
            print(f"{moddir.name}: {count} initramfs modules match the kernel's key")
    except (CheckError, OSError) as error:
        print(f"::error::{error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
