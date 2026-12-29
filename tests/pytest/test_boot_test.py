"""boot_test proves an image that is not published: it boots and installs it."""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github/workflows"
FINAL = yaml.safe_load((WORKFLOWS / "build-final.yml").read_text())
CALLER = yaml.safe_load((WORKFLOWS / "build-tromso-multirunner.yml").read_text())

FAKE_SSHPASS = """#!/usr/bin/bash
n=$(cat "$COUNT" 2>/dev/null || echo 0); echo $((n + 1)) > "$COUNT"
case "$SESSION" in
    up) printf 'kwin_wayland=10\\nplasmashell=20\\n' ;;
    crash-loop) printf 'kwin_wayland=%s\\nplasmashell=20\\n' "$n" ;;
    no-shell) echo "kwin_wayland=10"; exit 1 ;;
    none) exit 1 ;;
esac
"""


@pytest.mark.parametrize("session, ok", [("up", True), ("crash-loop", False), ("no-shell", False), ("none", False)])
def test_the_live_session_must_stay_up(tmp_path, session, ok):
    fake = tmp_path / "sshpass"
    fake.write_text(FAKE_SSHPASS)
    fake.chmod(0o755)
    env = os.environ | {
        "PATH": f"{tmp_path}:{os.environ['PATH']}", "SESSION": session,
        "COUNT": str(tmp_path / "count"), "SESSION_ATTEMPTS": "4", "SESSION_DELAY": "0",
    }
    result = subprocess.run([REPO / "scripts/live-session-check.sh", "2222"],
                            env=env, text=True, capture_output=True)
    assert (result.returncode == 0) is ok, result.stderr
    assert ("LIVE_SESSION_OK" in result.stdout) is ok


def test_the_plain_test_checks_the_live_session_before_it_installs():
    text = (REPO / "iso.justfile").read_text()
    body = text[text.index("\nplain-test-qemu"):text.index("\nplain-install-qemu")]
    assert body.index("luks-boot-qemu-live") < body.index("live-session-check.sh") < body.index("plain-install-qemu")


def test_boot_test_is_opt_in_and_reaches_the_final_build():
    inputs = CALLER[True]["workflow_dispatch"]["inputs"]
    assert inputs["boot_test"]["default"] is False
    assert CALLER["jobs"]["build_final"]["with"]["boot_test"] == "${{ inputs.boot_test == true }}"
    assert FINAL[True]["workflow_call"]["inputs"]["boot_test"]["default"] is False


def test_boot_test_boots_and_installs_the_built_image_and_publishes_nothing():
    steps = {s["name"]: s for s in FINAL["jobs"]["build"]["steps"] if "name" in s}
    for name in ("Build the live ISO of the exported image", "Upload the live ISO for boot_test"):
        assert steps[name]["if"] == "inputs.boot_test"
    build = steps["Build the live ISO of the exported image"]["run"]
    assert "localhost/${IMAGE_REF}" in build and "tromso/payload_ref" in build
    job = FINAL["jobs"]["boot_test"]
    assert job["if"] == "inputs.boot_test" and job["needs"] == "build"
    assert job["permissions"] == {"contents": "read"}
    # The AWS machine of the build has no /dev/kvm.
    assert job["runs-on"] == "ubuntu-24.04"
    text = "\n".join(s.get("run", "") for s in job["steps"])
    assert "plain-test-qemu tromso" in text and "luks-test-qemu tromso" in text
    assert "push" not in text and "secrets." not in str(job)
    assert not any("continue-on-error" in s for s in job["steps"])


STOP_STEP = "Stop the plain install VM"

FAKE_JUST = """#!/usr/bin/bash
echo "just $*" >> "$CALLS"
[ "$PORT" != stuck ]
"""

# Every command that the stop step runs with sudo. Nothing real is stopped or deleted.
FAKE_SUDO = """#!/usr/bin/bash
echo "$*" >> "$CALLS"
case "$1" in
    ss)
        [ "$PORT" = broken ] && exit 1
        n=$(cat "$COUNT" 2>/dev/null || echo 0); echo $((n + 1)) > "$COUNT"
        if [ "$PORT" = held ] || [ "$n" -lt 2 ]; then echo "LISTEN 0 1 0.0.0.0:2222"; fi ;;
esac
"""


def test_boot_test_stops_the_plain_vm_before_the_luks_test():
    steps = FINAL["jobs"]["boot_test"]["steps"]
    names = [s.get("name") for s in steps]
    plain = names.index("Boot the live session, install and boot the disk")
    luks = names.index("Install with LUKS and unlock the disk")
    assert STOP_STEP in names, "the plain test's VM holds the SSH port of the LUKS test"
    assert plain < names.index(STOP_STEP) < luks
    run = steps[names.index(STOP_STEP)]["run"]

    recipes = (REPO / "iso.justfile").read_text()
    stop = recipes[recipes.index("\nplain-stop-qemu:"):].split("\n\n", 1)[0]
    port = re.search(r'^luks-qemu-ssh-port := "(.+)"$', recipes, re.MULTILINE).group(1)
    assert port == "2222"
    assert "just plain-stop-qemu" in run and f"sport = :{port}" in run
    assert 'MONITOR="{{plain-qemu-monitor-installed}}"' in stop
    assert stop.index("system_powerdown") < stop.index('"quit"')


@pytest.mark.parametrize("port, ok", [("released", True), ("held", False), ("broken", False), ("stuck", False)])
def test_the_stop_step_waits_until_the_port_is_free(tmp_path, port, ok):
    run = next(s["run"] for s in FINAL["jobs"]["boot_test"]["steps"] if s.get("name") == STOP_STEP)
    for name, text in (("just", FAKE_JUST), ("sudo", FAKE_SUDO), ("sleep", "#!/usr/bin/bash\n")):
        (tmp_path / name).write_text(text)
        (tmp_path / name).chmod(0o755)
    calls = tmp_path / "calls"
    env = os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}", "PORT": port,
                        "CALLS": str(calls), "COUNT": str(tmp_path / "count")}
    # GitHub runs a step without `shell:` with `bash -e`.
    result = subprocess.run(["bash", "-e", "-c", run], check=False, env=env,
                            text=True, capture_output=True, timeout=60)
    log = calls.read_text()
    assert (result.returncode == 0) is ok, result.stdout + result.stderr
    assert log.startswith("just plain-stop-qemu\n")
    assert ("ss -Hltn" in log) is (port != "stuck")
    assert ("rm -f /var/tmp/tromso-plain-scratch-tromso-stable.img" in log) is ok
    # The Secure Boot test boots the installed disk, so it must survive this step.
    assert "qcow2" not in log
    if port == "held":
        assert "::error::" in result.stdout and "0.0.0.0:2222" in result.stdout


def test_the_plain_vm_is_stopped_before_the_luks_test():
    """Both tests forward host port 2222, so the plain VM must be gone first."""
    runs = [s.get("run", "") for s in FINAL["jobs"]["boot_test"]["steps"]]

    def step(recipe):
        return next((i for i, run in enumerate(runs) if recipe in run), -1)

    assert -1 < step("plain-test-qemu") < step("plain-stop-qemu") < step("luks-test-qemu")
    # test-signed-update.yml uses the running VM after plain-test-qemu.
    text = (REPO / "iso.justfile").read_text()
    assert "\nplain-stop-qemu:" in text
    body = text[text.index("\nplain-test-qemu"):text.index("\nplain-install-qemu")]
    assert "plain-stop-qemu" not in body


SB_STEP = "Boot the installed disk with Secure Boot on"
SB_SCRIPT = REPO / "scripts/secure-boot-test.sh"
PLAIN_DISK = "/var/tmp/tromso-plain-install-tromso-stable.qcow2"


def test_boot_test_boots_the_plain_disk_with_secure_boot_before_it_removes_it():
    steps = FINAL["jobs"]["boot_test"]["steps"]
    names = [s.get("name") for s in steps]
    assert names.index(STOP_STEP) < names.index(SB_STEP) < names.index("Install with LUKS and unlock the disk")
    step = steps[names.index(SB_STEP)]
    assert "if" not in step
    run = step["run"]
    assert f"disk={PLAIN_DISK}\n" in run
    assert run.index('sudo bash scripts/secure-boot-test.sh "$disk"') < run.index('sudo rm -f "$disk"')
    deps = next(s["run"] for s in steps if s.get("name") == "Install dependencies")
    for package in ("ovmf", "qemu-utils", "sbsigntool", "openssl", "python3-virt-firmware"):
        assert package in deps.split()


def test_the_secure_boot_test_enforces_secure_boot_with_a_throwaway_key():
    text = SB_SCRIPT.read_text()
    for part in (
        "openssl req -new -x509", "--set-pk", "--add-kek", "--add-db", "--secure-boot",
        "OVMF_CODE_4M.secboot.fd", "OVMF_VARS_4M.fd", "q35,smm=on,accel=kvm",
        "driver=cfi.pflash01,property=secure,value=on", "signed-update-ssh-credentials.sh",
        "/tmp/tromso-qemu-secureboot-serial.log", "/tmp/tromso-qemu-secureboot-guest.log",
        "SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c", "/sys/module/module/parameters/sig_enforce",
        "lsmod", "modprobe", "dmesg", "insmod",
    ):
        assert part in text, part
    assert "TUNAOS" not in text


def pe(path, extra=b"", at=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = bytearray(1024)
    data[:2] = b"MZ"
    data[at:at + len(extra)] = extra
    path.write_bytes(data)


LOADER_MARK = b"#### LoaderInfo: systemd-boot 259 ####"


@pytest.mark.parametrize("present, ok", [
    (("loader", "kernel"), True), (("loader",), False), (("kernel",), False), ((), False),
])
def test_every_pe_binary_is_signed_and_a_loader_and_a_kernel_must_be_among_them(tmp_path, present, ok):
    esp = tmp_path / "esp"
    esp.mkdir()
    (esp / "entry.conf").write_text("linux /x\n")
    signed = {"other.efi"}
    pe(esp / "other.efi")
    if "loader" in present:
        for name in ("EFI/BOOT/BOOTX64.EFI", "EFI/systemd/systemd-bootx64.efi"):
            pe(esp / name, LOADER_MARK, 600)
            signed.add(name)
    if "kernel" in present:
        pe(esp / "EFI/Linux/some dir/vmlinuz", b"HdrS", 0x202)
        signed.add("EFI/Linux/some dir/vmlinuz")
    fake = tmp_path / "sbsign"
    # sbsign --key K --cert C --output OUT IN
    fake.write_text('#!/usr/bin/bash\n{ cat "$7"; echo SIGNED; } > "$6"\n')
    fake.chmod(0o755)
    result = subprocess.run(
        ["bash", "-c", 'source "$1"; sign_tree "$2" key cert; check_signed', "-", SB_SCRIPT, esp],
        env=os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}"}, text=True, capture_output=True,
    )
    assert (result.returncode == 0) is ok, result.stderr
    assert {str(p.relative_to(esp)) for p in esp.rglob("*")
            if p.is_file() and p.read_bytes().endswith(b"SIGNED\n")} == signed


def test_the_unsigned_module_copy_loses_its_whole_signature(tmp_path):
    body, signature = b"\x7fELF module body", b"s" * 300
    info = b"\0\0\x02\0\0\0\0\0" + len(signature).to_bytes(4, "big")
    module = tmp_path / "m.ko"
    module.write_bytes(body + signature + info + b"~Module signature appended~\n")
    out = tmp_path / "unsigned.ko"
    command = ["bash", "-c", 'source "$1"; strip_signature "$2" "$3"', "-", SB_SCRIPT, module, out]
    subprocess.run(command, check=True)
    assert out.read_bytes() == body
    module.write_bytes(body)
    assert subprocess.run(command).returncode != 0


def test_a_uki_counts_as_a_kernel_by_its_linux_section(tmp_path):
    """A UKI is a PE file of the systemd stub, with no HdrS at 0x202."""
    esp = tmp_path / "esp"
    pe(esp / "EFI/systemd/systemd-bootx64.efi", LOADER_MARK, 600)
    uki = bytearray(1024)
    uki[:2] = b"MZ"
    uki[60:64] = (128).to_bytes(4, "little")        # offset of the PE header
    uki[128:132] = b"PE\0\0"
    uki[134:136] = (2).to_bytes(2, "little")        # number of sections
    uki[148:150] = (16).to_bytes(2, "little")       # size of the optional header
    uki[168:176], uki[208:216] = b".text\0\0\0", b".linux\0\0"
    (esp / "EFI/Linux").mkdir(parents=True)
    (esp / "EFI/Linux/tromso.efi").write_bytes(uki)
    fake = tmp_path / "sbsign"
    fake.write_text('#!/usr/bin/bash\ncat "$7" > "$6"\n')
    fake.chmod(0o755)
    result = subprocess.run(
        ["bash", "-c", 'set -euo pipefail; source "$1"; sign_tree "$2" key cert; check_signed',
         "-", SB_SCRIPT, esp],
        env=os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}"}, text=True, capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    # The log names every file, so that a failed run shows the layout.
    assert "file: EFI/Linux/tromso.efi (1024 bytes)" in result.stdout


# The first call fails, as it does before the NBD device is ready.
FAKE_SFDISK = """#!/usr/bin/bash
if [ "$1" = -l ]; then echo "TABLE of $2"; exit 0; fi
[ -f "$STATE" ] || { touch "$STATE"; exit 1; }
cat "$TABLE"
"""

ESP = "C12A7328-F81F-11D2-BA4B-00A0C93EC93B"
XBOOTLDR = "bc13c2ff-59e6-4262-a352-b275fd6f7172"
ROOT = "4F68BCE3-E8CD-4DB1-96E7-FBCAF984B709"


@pytest.mark.parametrize("types, selected", [
    ((ESP, XBOOTLDR, ROOT), (1, 2)), ((ROOT, ESP), (2,)), ((ROOT,), ()),
])
def test_the_boot_partitions_come_from_the_partition_table(tmp_path, types, selected):
    for name, text in (("sfdisk", FAKE_SFDISK), ("sleep", "#!/usr/bin/bash\n")):
        (tmp_path / name).write_text(text)
        (tmp_path / name).chmod(0o755)
    table = tmp_path / "table.json"
    table.write_text(json.dumps({"partitiontable": {"partitions": [
        {"node": f"/dev/nbd0p{n}", "type": kind} for n, kind in enumerate(types, 1)
    ]}}))
    result = subprocess.run(
        ["bash", "-c", 'set -euo pipefail; source "$1"; boot_partitions /dev/nbd0', "-", SB_SCRIPT],
        env=os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}",
                          "TABLE": str(table), "STATE": str(tmp_path / "state")},
        text=True, capture_output=True, timeout=60,
    )
    assert (result.returncode == 0) is bool(selected), result.stderr
    assert [line.split()[0] for line in result.stdout.splitlines()] == [f"/dev/nbd0p{n}" for n in selected]
    assert "TABLE of /dev/nbd0" in result.stderr
    if not selected:
        assert "no EFI system partition or XBOOTLDR partition" in result.stderr
