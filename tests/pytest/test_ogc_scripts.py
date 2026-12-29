"""Unit tests for scripts/check-ogc-image.py and scripts/cas-pack-artifacts.py.

The two scripts of the OGC workflow (docs/OGC.md). The tests make a small
module tree and a small BuildStream cache in a temporary directory. Needs the
zstd command, as the scripts do.
"""

import base64
import hashlib
import importlib.util
import io
import itertools
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
MANIFEST = json.loads((REPO / "files/ogc/manifest.json").read_text())


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


check = _load("check_ogc_image", "check-ogc-image.py")
pack = _load("cas_pack_artifacts", "cas-pack-artifacts.py")


# check-ogc-image.py

def _module(tree, rel, signed=True):
    path = tree / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    data = b"\x7fELF module" + (check.SIGNATURE if signed else b"")
    path.write_bytes(subprocess.run(["zstd", "-cq"], input=data, capture_output=True, check=True).stdout)
    return rel


def _image(root, unsigned=(), extra=(), skip_dep=(), vmlinuz=True):
    """A root with the kernel and the files of the manifest."""
    tree = root / "usr/lib/modules" / MANIFEST["kernel_release"]
    tree.mkdir(parents=True, exist_ok=True)
    if vmlinuz:
        (tree / "vmlinuz").write_bytes(b"kernel")
    rels = [_module(tree, f"extra/{m}.ko.zst", m not in unsigned) for m in MANIFEST["out_of_tree_modules"]]
    rels += [_module(tree, f"kernel/drivers/{m}.ko.zst", m not in unsigned) for m in MANIFEST["in_tree_modules"]]
    rels += [_module(tree, rel) for rel in extra]
    (tree / "modules.dep").write_text("".join(f"{r}:\n" for r in rels if r not in skip_dep))
    for rel in MANIFEST["files"]:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).touch()
    release = "".join(f'{k}="{v}"\n' for k, v in MANIFEST["os_release"].items())
    (root / "usr/lib/os-release").write_text(release)
    return tree


def _run(argv, capsys):
    with pytest.raises(SystemExit) as stop:
        check.main(argv)
    return stop.value.code, capsys.readouterr().err


def test_a_complete_image_passes(tmp_path, capsys):
    _image(tmp_path)
    check.main([str(tmp_path)])
    out = capsys.readouterr().out
    assert "check-ogc-image: pass" in out
    modules = len(MANIFEST["out_of_tree_modules"]) + len(MANIFEST["in_tree_modules"])
    assert f"{modules} modules" in out


def test_a_missing_vmlinuz_fails(tmp_path):
    _image(tmp_path, vmlinuz=False)
    bad = check.check_kernel(tmp_path, MANIFEST)
    assert f"vmlinuz is missing from usr/lib/modules/{MANIFEST['kernel_release']}" in bad


def test_kernel_only_does_not_need_the_files(tmp_path, capsys):
    _image(tmp_path)
    (tmp_path / "usr/lib/os-release").unlink()
    check.main(["--kernel-only", str(tmp_path)])
    assert "pass" in capsys.readouterr().out


def test_a_bad_kernel_tree_fails(tmp_path, capsys):
    first, second = MANIFEST["out_of_tree_modules"][:2]
    tree = _image(
        tmp_path,
        unsigned=[first],
        extra=[f"kernel/{MANIFEST['forbidden_modules'][0]}.ko.zst"],
        skip_dep=[f"extra/{first}.ko.zst"],
    )
    (tree / f"extra/{second}.ko.zst").rename(tree / f"kernel/{second}.ko.zst")
    (tree / f"kernel/drivers/{MANIFEST['in_tree_modules'][0]}.ko.zst").unlink()
    code, err = _run(["--kernel-only", str(tmp_path)], capsys)
    assert code == 1
    assert f"extra/{first}.ko.zst has no signature" in err
    assert f"extra/{first}.ko.zst is not in modules.dep" in err
    assert f"out-of-tree module {second} is not in extra/" in err
    assert f"in-tree module {MANIFEST['in_tree_modules'][0]} is missing" in err
    assert f"module {MANIFEST['forbidden_modules'][0]} must not be in the image" in err


def test_a_missing_module_and_a_second_kernel_fail(tmp_path, capsys):
    tree = _image(tmp_path)
    name = MANIFEST["out_of_tree_modules"][0]
    (tree / f"extra/{name}.ko.zst").unlink()
    code, err = _run(["--kernel-only", str(tmp_path)], capsys)
    assert code == 1 and f"out-of-tree module {name} is missing" in err
    (tmp_path / "usr/lib/modules/6.0.0").mkdir()
    code, err = _run(["--kernel-only", str(tmp_path)], capsys)
    assert code == 1 and "kernel releases are" in err


def test_files_and_os_release_are_checked_and_not_skips_one(tmp_path, capsys):
    _image(tmp_path)
    missing = MANIFEST["files"][0]
    (tmp_path / missing).unlink()
    (tmp_path / "usr/lib/os-release").write_text('IMAGE_NAME="tromso"\n')
    code, err = _run([str(tmp_path)], capsys)
    assert code == 1
    assert f"{missing} is missing" in err
    assert "os-release: IMAGE_NAME is not 'tromso-ogc'" in err
    code, err = _run(["--not", missing, str(tmp_path)], capsys)
    assert f"{missing} is missing" not in err


def test_one_root_only(capsys):
    with pytest.raises(SystemExit) as stop:
        check.main(["--kernel-only"])
    assert "Usage" in str(stop.value.code)


# cas-pack-artifacts.py

def _varint(value):
    out = bytearray()
    while True:
        byte, value = value & 0x7F, value >> 7
        out.append(byte | (0x80 if value else 0))
        if not value:
            return bytes(out)


def _field(number, value):
    if isinstance(value, int):
        return _varint(number << 3) + _varint(value)
    return _varint(number << 3 | 2) + _varint(len(value)) + value


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _digest_message(data):
    return _field(1, _digest(data).encode()) + _field(2, len(data))


def _store(cache, data):
    digest = _digest(data)
    path = cache / "cas/objects" / digest[:2] / digest[2:]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return f"cas/objects/{digest[:2]}/{digest[2:]}"


def test_pack_follows_the_new_artifacts_only(tmp_path, capsys):
    cache = tmp_path / "cache"
    stamp = tmp_path / "stamp"
    old_file = _store(cache, b"old file")
    old_ref = cache / "artifacts/refs/tromso/old/aaaa"
    old_ref.parent.mkdir(parents=True)
    old_ref.write_bytes(_field(5, _digest_message(b"old file")))
    os.utime(old_ref, (1, 1))
    stamp.touch()
    os.utime(stamp, (100, 100))

    blob = b"a file of the kernel"
    blob_rel = _store(cache, blob)
    directory = _field(3, _field(1, b"vmlinuz") + _field(2, _digest_message(blob)))
    dir_rel = _store(cache, directory)
    # A digest that is not in the cache costs nothing.
    ref = cache / "artifacts/refs/tromso/ogc-linux/bbbb"
    ref.parent.mkdir(parents=True)
    ref.write_bytes(_field(2, b"ogc/linux") + _field(5, _digest_message(directory))
                    + _field(6, _digest_message(b"not stored")) + _field(9, 7))

    pack.main(cache, stamp)
    captured = capsys.readouterr()
    listed = set(captured.out.split("\0")) - {""}
    assert listed == {"artifacts/refs/tromso/ogc-linux/bbbb", dir_rel, blob_rel}
    assert old_file not in listed
    assert "1 artifacts, 3 files" in captured.err


def test_pack_needs_a_new_artifact(tmp_path):
    (tmp_path / "artifacts/refs").mkdir(parents=True)
    stamp = tmp_path / "stamp"
    stamp.touch()
    with pytest.raises(SystemExit) as stop:
        pack.main(tmp_path, stamp)
    assert "no artifact is newer" in str(stop.value.code)


@pytest.mark.parametrize("data", [b"\x80", b"\x00\x01", b"\x0a\x05ab", b"\x0b"])
def test_bad_protos_have_no_digests(data):
    assert list(pack.digests(data)) == []


def test_fixed_width_fields_are_skipped():
    data = _field(1, b"x" * 64) + bytes([1 << 3 | 1]) + b"8bytes!!" + bytes([2 << 3 | 5]) + b"4byt"
    assert list(pack.digests(data)) == []


@pytest.mark.parametrize("data", [b"\x09\x01", b"\x0d\x01\x02", b"\x09" + b"1" * 7, b"\x0d" + b"1" * 3])
def test_truncated_fixed_width_fields_raise(data):
    with pytest.raises(ValueError):
        pack.fields(data)


@pytest.mark.parametrize("suffix", [b"\n", b"\r\n", b"\x00", b" ", b"a"])
def test_a_digest_is_exactly_64_hex_characters(suffix):
    """A digest with a trailing byte is no digest: `$` would let b"\n" through."""
    assert list(pack.digests(_field(1, b"a" * 64 + suffix))) == []
    assert list(pack.digests(_field(1, b"a" * 64))) == ["a" * 64]


def test_complete_fixed_width_fields_parse():
    data = b"\x09" + b"8bytes!!" + b"\x15" + b"4byt"
    assert pack.fields(data) == [(1, 1, b"8bytes!!"), (2, 5, b"4byt")]


# find-ogc-kernel-artifact.py

def _make_zip_bytes(filename, content):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(filename, content)
    return buf.getvalue()


def test_find_kernel_artifact_filters_forks_and_other_branches(tmp_path, monkeypatch):
    finder = _load("find_ogc_kernel_artifact", "find-ogc-kernel-artifact.py")
    output_file = tmp_path / "github_output"
    output_file.write_text("")
    monkeypatch.chdir(tmp_path)

    artifacts = [
        {"id": 1, "expired": True, "workflow_run": {"repository_id": 10, "head_repository_id": 10, "head_branch": "main"}},
        {"id": 2, "expired": False, "workflow_run": {"repository_id": 10, "head_repository_id": 99, "head_branch": "main"}},
        {"id": 3, "expired": False, "workflow_run": {"repository_id": 10, "head_repository_id": 10, "head_branch": "feat"}},
        {"id": 4, "expired": False, "workflow_run": {"repository_id": 10, "head_repository_id": 10, "head_branch": "main"}},
    ]
    downloaded = []

    def fake_gh(args):
        if args[0] == "api" and args[1].endswith("/zip"):
            downloaded.append(args[1])
            return _make_zip_bytes("ogc-kernel-cas.tar.zst", b"cas-data")
        return json.dumps({"artifacts": artifacts}).encode()

    # On main, only main-branch artifacts from this repo are accepted (id=4).
    monkeypatch.setenv("GITHUB_REPOSITORY", "tuna-os/tromso")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("INPUTS", "abc123")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output_file))
    finder.main(gh_api=fake_gh)

    assert downloaded == ["repos/tuna-os/tromso/actions/artifacts/4/zip"]
    assert (tmp_path / "ogc-kernel-cas.tar.zst").read_bytes() == b"cas-data"
    assert output_file.read_text() == "name=ogc-kernel-abc123\nfound=true\n"

    # On a PR branch, same-repo non-main artifacts are accepted (id=3), forks still rejected.
    downloaded.clear()
    (tmp_path / "ogc-kernel-cas.tar.zst").unlink()
    output_file.write_text("")
    artifacts.pop()  # remove id=4
    monkeypatch.setenv("GITHUB_REF", "refs/pull/719/merge")
    finder.main(gh_api=fake_gh)

    assert downloaded == ["repos/tuna-os/tromso/actions/artifacts/3/zip"]
    assert output_file.read_text() == "name=ogc-kernel-abc123\nfound=true\n"


def test_find_kernel_artifact_handles_no_match(tmp_path, monkeypatch):
    finder = _load("find_ogc_kernel_artifact", "find-ogc-kernel-artifact.py")
    output_file = tmp_path / "github_output"
    output_file.write_text("")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_REPOSITORY", "tuna-os/tromso")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("INPUTS", "abc123")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output_file))

    finder.main(gh_api=lambda _args: json.dumps({"artifacts": []}).encode())
    assert output_file.read_text() == "name=ogc-kernel-abc123\n"
    assert not (tmp_path / "ogc-kernel-cas.tar.zst").exists()


def _stub(directory, name, body):
    path = directory / name
    path.write_text(f"#!/bin/bash\n{body}")
    path.chmod(0o755)


def test_boot_test_gives_qemu_the_ssh_credentials(tmp_path):
    """An installed image ships sshd off: a key alone gives no SSH (#550).

    Run the script up to the first login, with stubs for the tools that need
    root, KVM or an image, and read the arguments that QEMU gets.
    """
    key = "ssh-ed25519 AAAAsample test"
    qemu_args = tmp_path / "qemu-args"
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    for tool in ("skopeo", "podman", "cp", "sleep"):
        _stub(stubs, tool, "exit 0\n")
    _stub(stubs, "ssh-keygen", f"echo '{key}' >\"${{*: -1}}.pub\"\n")
    _stub(stubs, "qemu-system-x86_64",
          f"printf '%s\\0' \"$@\" >'{qemu_args}.new'\nmv '{qemu_args}.new' '{qemu_args}'\n")
    # No login, but only after QEMU has its arguments: the script then stops.
    _stub(stubs, "ssh", f"for _ in {{1..200}}; do [ -e '{qemu_args}' ] && break; /bin/sleep 0.05; done\nexit 1\n")

    result = subprocess.run(
        ["bash", "scripts/ogc-boot-test.sh", "localhost/image", str(tmp_path / "out")],
        cwd=REPO, capture_output=True, text=True, check=False, timeout=60,
        env={**os.environ, "BOOT_TEST_DIR": str(tmp_path), "PATH": f"{stubs}:{os.environ['PATH']}"},
    )
    assert result.returncode != 0
    assert qemu_args.exists(), result.stderr

    args = qemu_args.read_text().split("\0")
    credentials = {}
    for option, value in itertools.pairwise(args):
        if option == "-smbios":
            prefix, credential = value.split(":", 1)
            assert prefix == "type=11,value=io.systemd.credential.binary"
            name, data = credential.split("=", 1)
            assert name not in credentials
            credentials[name] = base64.b64decode(data).decode()
    assert set(credentials) == {"tmpfiles.extra", "systemd.unit-dropin.multi-user.target"}
    assert key in credentials["tmpfiles.extra"]
    assert "Wants=sshd.service" in credentials["systemd.unit-dropin.multi-user.target"]


def test_boot_test_needs_no_procps_in_the_guest():
    text = (REPO / "scripts/ogc-boot-test.sh").read_text()
    code = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
    assert not [line for line in code if re.search(r"\b(pgrep|pkill|ps)\b", line)]


def test_session_evidence_lists_the_processes(tmp_path):
    """Run the guest command of the boot test: it must find a real process."""
    text = (REPO / "scripts/ogc-boot-test.sh").read_text()
    (command,) = re.findall(r"(?m)^guest '(loginctl [^']+)'", text)
    for tool in ("loginctl", "journalctl"):
        _stub(tmp_path, tool, f"echo from-{tool}\n")
    _stub(tmp_path, "ogc-evidence", "read -r\n")
    with subprocess.Popen([tmp_path / "ogc-evidence"], stdin=subprocess.PIPE) as process:
        try:
            out = subprocess.run(
                ["bash", "-c", command], capture_output=True, text=True, check=True,
                env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"},
            ).stdout
        finally:
            process.kill()
    assert out.startswith("from-loginctl\n") and out.endswith("from-journalctl\n")
    assert " ogc-evidence " in out


def test_plasma_check_finds_the_plasmashell_of_the_test_user_only(tmp_path):
    """Run the guest command of the boot test against a real process."""
    text = (REPO / "scripts/ogc-boot-test.sh").read_text()
    (command,) = re.findall(r"if guest '([^']+)' >/dev/null 2>&1; then plasma=yes", text)
    shell = tmp_path / "plasmashell"
    shell.write_text("#!/bin/bash\nread -r\n")
    shell.chmod(0o755)
    fake_id = tmp_path / "id"

    def check(uid):
        fake_id.write_text(f"#!/bin/sh\necho {uid}\n")
        fake_id.chmod(0o755)
        env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}
        return subprocess.run(["bash", "-c", command], env=env, check=False).returncode

    with subprocess.Popen([shell], stdin=subprocess.PIPE) as process:
        try:
            assert check(os.getuid()) == 0
            assert check(4294967294) == 1
        finally:
            process.kill()


@pytest.mark.parametrize(
    ("log", "steam", "code", "client"),
    [
        ("[Gamescope] gamescope version 3.17.0-ogc1\nerror: com.valvesoftware.Steam not installed\n", "no", 0, "yes"),
        ("[Gamescope] gamescope version 3.17.0-ogc1\nfailed to find physical device\n", "no", 0, "no"),
        # flatpak names the app only in its error, so with Steam installed a
        # log without the name says nothing about the client.
        ("[Gamescope] gamescope version 3.17.0-ogc1\n", "yes", 0, "unknown"),
        ("[Gamescope] gamescope version 3.17.0-ogc1\n", None, 0, "unknown"),
        ("gamescope: error while loading shared libraries\n", "no", 1, None),
        (None, "no", 1, None),
    ],
)
def test_handheld_session_check_reads_the_session_log(tmp_path, log, steam, code, client):
    """Run the host part of the check with a stub for the guest."""
    text = (REPO / "scripts/ogc-boot-test.sh").read_text()
    (check,) = re.findall(r"(?ms)^# begin handheld check\n(.*?)^# end handheld check$", text)
    if log is not None:
        (tmp_path / "log").write_text(log)
    query = f"echo {steam}" if steam else "return 255"
    script = (
        "set -euo pipefail\n"
        f"OUT={tmp_path}\n"
        "sleep() { :; }\nshot() { :; }\n"
        "guest() {\n"
        f"  case $1 in *flatpak/exports*) {query} ;; *) cat {tmp_path}/log ;; esac\n"
        "}\n" + check
    )
    result = subprocess.run(
        ["bash", "-c", script], capture_output=True, text=True, check=False, timeout=60
    )
    assert result.returncode == code, result.stdout + result.stderr
    if client:
        assert (
            f"handheld session: gamescope started, Steam installed: {steam or 'unknown'}, "
            f"client reached: {client}\n"
        ) in result.stdout


def test_handheld_session_runs_after_the_plasma_gate():
    text = (REPO / "scripts/ogc-boot-test.sh").read_text()
    assert text.index('[ "$plasma" = yes ]') < text.index("Session=steam-gamescope")
