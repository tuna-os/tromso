#!/usr/bin/env python3
"""Fail when a layer of an image lacks the tar end-of-archive marker.

Usage: podman save --format docker-archive IMAGE | check-layer-tar-eof.py

A tar archive ends with two 512-byte zero blocks. BuildStream's oci-builder
writes layers without them. bootc's composefs importer stops on such a layer
with "Unexpected EOF in splitstream" (bootc-dev/bootc#1703,
composefs/composefs-rs#210), so `bootc switch` and `bootc upgrade` fail for
composefs systems (tuna-os/tromso#600).

`podman save` replays each layer from its tar-split record, so a layer that
came from oci-builder without the marker comes out without it. The archive
streams through: nothing is written to disk.
"""

import sys
import tarfile

BLOCK = 512
EOF_MARKER = bytes(2 * BLOCK)
CHUNK = 4 << 20


def layer_tail(fileobj, size):
    """Return (is_tar, last 1024 bytes) of one archive member."""
    head = b""
    tail = b""
    remaining = size
    while remaining:
        data = fileobj.read(min(CHUNK, remaining))
        if not data:
            break
        remaining -= len(data)
        if len(head) < BLOCK:
            head += data[:BLOCK - len(head)]
        tail = (tail + data)[-len(EOF_MARKER):]
    is_tar = len(head) == BLOCK and head[257:262] == b"ustar"
    return is_tar, tail


def check(stream):
    """Return (layer names checked, names without the end marker)."""
    checked, bad = [], []
    with tarfile.open(fileobj=stream, mode="r|") as archive:
        for member in archive:
            if not member.isfile():
                continue
            is_tar, tail = layer_tail(archive.extractfile(member), member.size)
            if not is_tar:
                continue
            checked.append(member.name)
            if tail != EOF_MARKER:
                bad.append(member.name)
    return checked, bad


def main():
    checked, bad = check(sys.stdin.buffer)
    for name in checked:
        print(f"{'MISSING END MARKER' if name in bad else 'ok'}: {name}")
    if not checked:
        print("error: no tar layer in the input", file=sys.stderr)
        return 1
    if bad:
        print(f"error: {len(bad)} of {len(checked)} layers have no tar "
              "end-of-archive marker; composefs cannot import them",
              file=sys.stderr)
        return 1
    print(f"{len(checked)} layers end with the tar end-of-archive marker")
    return 0


if __name__ == "__main__":
    sys.exit(main())
