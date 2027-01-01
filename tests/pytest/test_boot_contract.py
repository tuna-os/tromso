"""The boot gate: its verdict must follow the state of the booted system."""

import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github/workflows"
FILES = ROOT / "files/boot-contract"
CONTRACT = FILES / "tromso-boot-contract"
UNIT = "tromso-boot-contract.service"
SERIAL = "console=ttyS0,115200n8 console=tty0 tunaos.e2e"


def _script(path, text):
    path.write_text("#!/usr/bin/env bash\n" + text)
    path.chmod(0o755)


@pytest.fixture
def run(tmp_path):
    def _run(
        *, dm="sddm.service", greeter=True, restarts=(0, 0), session=True, active="active",
        during="", cmdline=SERIAL, branding="", prompt="",
    ):
        """Run the contract. `during` is a command that runs while it watches the greeter."""
        root = tmp_path / "root"
        (root / "proc/42").mkdir(parents=True)
        (root / "proc/42/exe").symlink_to("/usr/bin/sddm-greeter-qt6" if greeter else "/usr/bin/bash")
        (root / "proc/cmdline").write_text(cmdline + "\n")
        (root / "dev").mkdir()
        serial = root / "dev/ttyS0"
        serial.write_text(prompt)
        if session:
            entry = root / "usr/share/wayland-sessions/plasma.desktop"
            entry.parent.mkdir(parents=True)
            entry.write_text("[Desktop Entry]\n")
        commands = tmp_path / "bin"
        commands.mkdir()
        count = tmp_path / "count"
        count.write_text("".join(f"{n}\n" for n in restarts))
        _script(
            commands / "systemctl",
            f"""case "$*" in
"show -P Id display-manager.service") echo {dm} ;;
"show -P NRestarts sddm.service") head -n1 {count}; sed -i 1d {count} ;;
"is-active sddm.service") echo {active} ;;
esac
""",
        )
        _script(commands / "sleep", f"cd {root}/proc && {during or ':'}\n")
        log = tmp_path / "branding.log"
        log.write_text(branding)
        _script(
            commands / "journalctl",
            f"""case "$*" in
*"-u tunaos-sibling-branding.service"*) cat {log} ;;
*) echo "display manager journal" ;;
esac
""",
        )
        env = dict(
            os.environ,
            PATH=f"{commands}:{os.environ['PATH']}",
            TROMSO_CONTRACT_ROOT=str(root),
            TROMSO_CONTRACT_WAIT="0",
        )
        result = subprocess.run(["bash", str(CONTRACT)], env=env, capture_output=True, text=True)
        result.verdict = result.stdout.splitlines()[-1]
        result.serial = serial.read_text()
        return result

    return _run


def test_a_running_greeter_passes(run):
    result = run()
    assert result.returncode == 0, result.stdout
    assert result.verdict.startswith("TUNAOS_DESKTOP_CONTRACT_OK ")


@pytest.mark.parametrize(
    ("reason", "state"),
    [
        ("display-manager", {"dm": "gdm.service"}),
        ("session", {"session": False}),
        ("greeter", {"greeter": False}),
        ("restarts", {"restarts": (0, 3)}),
        ("inactive", {"active": "failed"}),
        ("greeter", {"during": "rm -f 42/exe"}),
        # A crash and a fresh process must not pass either.
        ("greeter", {"during": "mv 42 43"}),
    ],
)
def test_each_broken_state_fails(run, reason, state):
    result = run(**state)
    assert result.returncode == 1
    assert result.verdict == f"TUNAOS_DESKTOP_CONTRACT_FAIL desktop=kde failed={reason}"


@pytest.mark.parametrize("greeter", [True, False])
def test_the_verdicts_reach_the_serial_console_on_their_own_line(run, greeter):
    """The gate matches at the start of a line; a getty can leave a prompt there."""
    result = run(greeter=greeter, prompt="localhost login: ", branding="TUNAOS_BRANDING_OK variant=tromso\n")
    lines = result.serial.splitlines()
    assert "TUNAOS_BRANDING_OK variant=tromso" in lines
    assert lines[-1] == result.verdict


def test_only_serial_consoles_of_the_command_line_are_written(run):
    assert run(cmdline="console=tty0 tunaos.e2e").serial == ""


def test_the_installer_enables_the_unit_only_for_the_gate(tmp_path):
    """The image and the pull request check use the same installer."""
    subprocess.run(["bash", str(FILES / "install.sh"), str(tmp_path)], check=True)
    systemd = tmp_path / "usr/lib/systemd"
    unit = (systemd / "system" / UNIT).read_text()
    assert re.search(r"(?m)^ConditionKernelCommandLine=tunaos\.e2e$", unit)
    program = re.search(r"(?m)^ExecStart=/(\S+)$", unit).group(1)
    assert os.access(tmp_path / program, os.X_OK)
    assert (systemd / "system/graphical.target.wants" / UNIT).resolve() == (systemd / "system" / UNIT).resolve()
    (preset,) = (systemd / "system-preset").iterdir()
    assert f"enable {UNIT}" in preset.read_text()


def test_publish_waits_for_the_signed_image_to_boot():
    jobs = yaml.safe_load((WORKFLOWS / "build-final.yml").read_text())["jobs"]
    gate = jobs["boot_gate"]
    assert gate["uses"] == "$/.github/workflows/boot-gate.yml"
    assert gate["with"]["digest"] == "${{ needs.secure_boot_sign.outputs.digest }}"
    assert "continue-on-error" not in gate
    assert "boot_gate" in jobs["publish"]["needs"]


@pytest.mark.parametrize(
    ("image", "signed", "gate", "published"),
    [
        ("tromso", "success", "success", True),
        ("tromso", "success", "failure", False),
        ("tromso", "success", "cancelled", False),
        # A signed image of the default edition must not publish untested.
        ("tromso", "success", "skipped", False),
        # tromso-ogc and the unsigned builds have no gate here.
        ("tromso-ogc", "success", "skipped", True),
        ("tromso", "skipped", "skipped", True),
        ("tromso", "skipped", "failure", False),
    ],
)
def test_only_a_passed_gate_or_an_ungated_build_publishes(image, signed, gate, published):
    """Evaluate the gate clause of `publish.if` for each result."""
    condition = yaml.safe_load((WORKFLOWS / "build-final.yml").read_text())["jobs"]["publish"]["if"]
    flat = " ".join(condition.split())
    start = flat.index("(needs.boot_gate.result")
    depth = 0
    for end in range(start, len(flat)):
        depth += {"(": 1, ")": -1}.get(flat[end], 0)
        if depth == 0:
            break
    clause = flat[start : end + 1]
    for name, value in {
        "needs.boot_gate.result": gate,
        "needs.secure_boot_sign.result": signed,
        "inputs.image_name": image,
    }.items():
        clause = clause.replace(name, repr(value))
    assert eval(clause.replace("&&", "and").replace("||", "or")) is published  # noqa: S307
