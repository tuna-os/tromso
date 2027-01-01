#!/usr/bin/python3
"""List the paths in an initramfs: concatenated newc cpio archives, each
uncompressed or zstd-compressed, as oci/initramfs/image.bst writes them (the
microcode archive first, then the zstd one).

    initramfs-list.py <initramfs.img>

Prints one line per segment, "# segment <n> <uncompressed|zstd>", then that
segment's paths. Needs only python3 and, for zstd segments, zstd.
"""
import subprocess
import sys

ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"


def entries(data):
    """Yield (name, end offset) for each newc entry; stop after TRAILER!!!."""
    offset = 0
    while offset + 110 <= len(data):
        if data[offset:offset + 6] not in (b"070701", b"070702"):
            raise ValueError(f"no cpio header at {offset}")
        namesize = int(data[offset + 94:offset + 102], 16)
        filesize = int(data[offset + 54:offset + 62], 16)
        name = data[offset + 110:offset + 110 + namesize - 1].decode(errors="replace")
        offset = (offset + 110 + namesize + 3) & ~3
        offset = (offset + filesize + 3) & ~3
        if name == "TRAILER!!!":
            return offset
        yield name


def segments(data):
    n = 0
    while data:
        data = data.lstrip(b"\0")
        if not data:
            return
        n += 1
        if data.startswith(ZSTD_MAGIC):
            plain = subprocess.run(["zstd", "-dc"], input=data, stdout=subprocess.PIPE,
                                   check=True).stdout
            yield n, "zstd", plain
            # zstd -dc decodes every concatenated frame: nothing follows.
            return
        gen = entries(data)
        names = []
        while True:
            try:
                names.append(next(gen))
            except StopIteration as stop:
                end = stop.value
                break
        yield n, "uncompressed", names
        if end is None:
            return
        data = data[end:]


def main():
    data = open(sys.argv[1], "rb").read()
    for n, kind, content in segments(data):
        print(f"# segment {n} {kind}")
        if kind == "zstd":
            rest = content
            while rest:
                rest = rest.lstrip(b"\0")
                if not rest:
                    break
                gen = entries(rest)
                while True:
                    try:
                        print(next(gen))
                    except StopIteration as stop:
                        end = stop.value
                        break
                if end is None:
                    break
                rest = rest[end:]
        else:
            print("\n".join(content))


if __name__ == "__main__":
    main()
