"""Unit tests for scripts/check-layer-tar-eof.py (tuna-os/tromso#600).

BuildStream's oci-builder wrote layers with no tar end-of-archive marker,
and bootc's composefs importer stops on them ("Unexpected EOF in
splitstream"). build-final.yml streams `podman save` of the exported image
through the script before the push. These tests build docker-archive-like
streams in memory: one with a complete layer, one with a truncated layer.
"""

import importlib.util
import io
import tarfile
import types
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "check_layer_tar_eof", REPO / "scripts/check-layer-tar-eof.py")
check_layer_tar_eof = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_layer_tar_eof)

BUILD_FINAL = (REPO / ".github/workflows/build-final.yml").read_text()


def _layer(files, end_marker=True):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    data = buf.getvalue().rstrip(b"\0")
    # Pad the last member to a whole block, as oci-builder does.
    data += bytes(-len(data) % 512)
    if end_marker:
        data += bytes(1024)
    return data


def _archive(members):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    buf.seek(0)
    return buf


def test_layer_helper_matches_oci_builder_shape():
    # Guard the fixture: without the marker the layer really ends in data.
    assert _layer({"usr/a": b"x" * 600}, end_marker=False)[-1024:] != bytes(1024)
    assert _layer({"usr/a": b"x" * 600})[-1024:] == bytes(1024)


def test_complete_layers_pass():
    stream = _archive({
        "manifest.json": b'[{"Layers": ["a.tar", "b.tar"]}]',
        "config.json": b"{}",
        "a.tar": _layer({"usr/a": b"x" * 600}),
        "b.tar": _layer({"etc/b": b"y"}),
    })
    checked, bad = check_layer_tar_eof.check(stream)
    assert checked == ["a.tar", "b.tar"]
    assert bad == []


def test_layer_without_end_marker_fails():
    stream = _archive({
        "manifest.json": b"[]",
        "good.tar": _layer({"usr/a": b"x"}),
        "oci-builder.tar": _layer({"usr/b": b"y" * 700}, end_marker=False),
    })
    checked, bad = check_layer_tar_eof.check(stream)
    assert checked == ["good.tar", "oci-builder.tar"]
    assert bad == ["oci-builder.tar"]


def test_json_members_are_not_layers():
    checked, bad = check_layer_tar_eof.check(_archive({"manifest.json": b"[]"}))
    assert (checked, bad) == ([], [])


def test_build_final_checks_layers_before_the_push():
    step = BUILD_FINAL.index("scripts/check-layer-tar-eof.py")
    assert BUILD_FINAL.index("just export") < step
    # After the Secure Boot layer, so the check sees the layers that ship.
    assert BUILD_FINAL.index("name: Add the Secure Boot layer") < step
    assert step < BUILD_FINAL.index("name: Push to GHCR")


def _run_main(monkeypatch, data):
    monkeypatch.setattr(
        "sys.stdin", types.SimpleNamespace(buffer=io.BytesIO(data)))
    return check_layer_tar_eof.main()


def test_main_exits_zero_when_every_layer_has_the_marker(monkeypatch, capsys):
    stream = _archive({"a/layer.tar": _layer({"f": b"x"})})
    assert _run_main(monkeypatch, stream.getvalue()) == 0
    assert "ok: a/layer.tar" in capsys.readouterr().out


def test_main_exits_one_and_names_the_layer_missing_the_marker(
        monkeypatch, capsys):
    stream = _archive({"a/layer.tar": _layer({"f": b"x"}, end_marker=False)})
    assert _run_main(monkeypatch, stream.getvalue()) == 1
    captured = capsys.readouterr()
    assert "MISSING END MARKER: a/layer.tar" in captured.out
    assert "1 of 1 layers" in captured.err


def test_main_exits_one_when_the_input_has_no_layer(monkeypatch, capsys):
    stream = _archive({"manifest.json": b"[]"})
    assert _run_main(monkeypatch, stream.getvalue()) == 1
    assert "no tar layer in the input" in capsys.readouterr().err
