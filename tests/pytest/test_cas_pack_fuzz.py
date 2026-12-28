"""Property tests of the protobuf scanner in scripts/cas-pack-artifacts.py.

The script decodes BuildStream artifact protos by hand, so arbitrary bytes
must only ever end in ValueError (which digests() turns into "no digests"),
never in IndexError, RecursionError or anything else (tuna-os/tromso#785).
A few thousand examples keep the run cheap in CI.
"""

import importlib.util
import re
import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("cas_pack_artifacts_fuzz", REPO / "scripts" / "cas-pack-artifacts.py")
pack = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = pack
_spec.loader.exec_module(pack)

FUZZ = settings(max_examples=2000, deadline=None, database=None)
HEX64 = re.compile(r"[0-9a-f]{64}")  # used with fullmatch: `$` accepts a trailing newline


def _varint(value):
    out = bytearray()
    while True:
        byte, value = value & 0x7F, value >> 7
        out.append(byte | (0x80 if value else 0))
        if not value:
            return bytes(out)


def _encode(number, wire, value):
    tag = _varint(number << 3 | wire)
    if wire == 0:
        return tag + _varint(value)
    if wire == 2:
        return tag + _varint(len(value)) + value
    return tag + value


# One encoded field: (number, wire type, value) with the value of that wire type.
FIELD = st.integers(min_value=1, max_value=2**29 - 1).flatmap(
    lambda number: st.one_of(
        st.tuples(st.just(number), st.just(0), st.integers(min_value=0, max_value=2**64 - 1)),
        st.tuples(st.just(number), st.just(1), st.binary(min_size=8, max_size=8)),
        st.tuples(st.just(number), st.just(2), st.binary(max_size=200)),
        st.tuples(st.just(number), st.just(5), st.binary(min_size=4, max_size=4)),
    )
)

# Hex digests, so that digest-bearing messages (field 1) and nesting are reached.
DIGEST = st.binary(min_size=32, max_size=32).map(lambda raw: raw.hex().encode())
# A digest followed by a stray byte (b"\n" above all) must not count as one.
NEAR_DIGEST = st.tuples(DIGEST, st.binary(min_size=1, max_size=3)).map(lambda parts: parts[0] + parts[1])
DIGEST_MESSAGE = st.one_of(DIGEST, NEAR_DIGEST).map(lambda digest: _encode(1, 2, digest))
NESTED = st.recursive(
    DIGEST_MESSAGE,
    lambda inner: st.lists(inner, min_size=1, max_size=3).map(
        lambda parts: b"".join(_encode(3, 2, part) for part in parts)
    ),
    max_leaves=8,
)


def _only_value_error(func, data):
    try:
        return func(data)
    except ValueError:
        return None


@FUZZ
@given(st.binary(max_size=512))
def test_fuzz_fields_and_digests_raise_only_value_error(data):
    _only_value_error(pack.fields, data)
    # digests() is a generator: ValueError has to be handled inside it.
    assert isinstance(list(pack.digests(data)), list)


@FUZZ
@given(st.one_of(st.binary(max_size=512), NESTED))
def test_fuzz_digests_are_deterministic_hex(data):
    first = list(pack.digests(data))
    assert first == list(pack.digests(data))
    assert all(HEX64.fullmatch(digest) for digest in first)


@FUZZ
@given(st.lists(FIELD, max_size=12))
def test_fuzz_encoded_fields_round_trip(parts):
    data = b"".join(_encode(*part) for part in parts)
    assert pack.fields(data) == parts


@FUZZ
@given(st.lists(FIELD, max_size=6), st.integers(min_value=1, max_value=20))
def test_fuzz_truncating_a_message_never_raises_other_errors(parts, cut):
    data = b"".join(_encode(*part) for part in parts)
    _only_value_error(pack.fields, data[:-cut] if cut < len(data) else b"")


@FUZZ
@given(st.lists(DIGEST, min_size=1, max_size=5))
def test_fuzz_digests_find_every_digest_of_a_message(found):
    data = b"".join(_encode(5, 2, _encode(1, 2, digest)) for digest in found)
    assert list(pack.digests(data)) == [digest.decode() for digest in found]
