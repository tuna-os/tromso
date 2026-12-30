"""Kernel command line parsing in the live generators.

kernel-cmdline.c is linked into gnomeos-generator and env-gnomeos-live. These
tests compile the real sources with the system C compiler, with the file
access redirected, and run them.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

LIVE = Path(__file__).resolve().parents[2] / "files" / "kde-linux-system" / "live"
CC = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")

pytestmark = pytest.mark.skipif(CC is None, reason="no C compiler")

# /proc/cmdline is replaced by the file named in argv[1].
PARSER_HARNESS = r"""
#include <fcntl.h>
#include <stdio.h>

static const char *cmdline_path;
static int fake_open(int flags) { return open(cmdline_path, flags); }
#define open(path, flags) fake_open(flags)

#include "kernel-cmdline.c"

void kmsg(int level, const char *format, ...) { (void) level; (void) format; }

int main(int argc, char *argv[]) {
        bool live = true, safe = true, nvidia = true;
        cmdline_path = argv[1];
        bool ok = parse_cmdline(&live, &safe, &nvidia);
        printf("ok=%d live=%d safe=%d nvidia=%d\n", ok, live, safe, nvidia);
        return argc == 2 ? 0 : 2;
}
"""

# A live boot in the initrd where the zram configuration cannot be opened.
GENERATOR_HARNESS = r"""
#include <stdio.h>
#include <sys/stat.h>

static FILE *fake_fopen(void) { return NULL; }
static int fake_mkdir(void) { return 0; }
#define fopen(path, mode) fake_fopen()
#define mkdir(path, mode) fake_mkdir()

#include "generator.c"

void kmsg(int level, const char *format, ...) { (void) level; (void) format; }

bool parse_cmdline(bool *is_live, bool *is_safe, bool *is_nvidia) {
        *is_live = true;
        *is_safe = *is_nvidia = false;
        return true;
}
"""


def build(directory, source):
    harness = directory / "harness.c"
    harness.write_text(source)
    binary = directory / "harness"
    subprocess.run(
        [CC, "-std=gnu17", "-I", str(LIVE), str(harness), "-o", str(binary)],
        check=True,
    )
    return binary


@pytest.fixture(scope="module")
def parser(tmp_path_factory):
    return build(tmp_path_factory.mktemp("parser"), PARSER_HARNESS)


@pytest.mark.parametrize(
    ("cmdline", "live", "safe", "nvidia"),
    [
        ("root quiet", 0, 0, 0),
        ("quiet gnomeos.safe-mode", 0, 0, 0),
        ("quiet gnomeos.nvidia-mode", 0, 0, 0),
        ("quiet root=live:gnomeos", 1, 0, 0),
        ("quiet gnomeos.safe-mode=1", 0, 1, 0),
        ("quiet gnomeos.nvidia-mode=1", 0, 0, 1),
    ],
)
def test_parse_cmdline(parser, tmp_path, cmdline, live, safe, nvidia):
    path = tmp_path / "cmdline"
    path.write_text(cmdline + "\n")
    result = subprocess.run([parser, path], capture_output=True, text=True)
    assert result.returncode == 0, result
    assert result.stdout == f"ok=1 live={live} safe={safe} nvidia={nvidia}\n"


def test_generator_fails_cleanly_when_zram_config_cannot_be_opened(tmp_path):
    binary = build(tmp_path, GENERATOR_HARNESS)
    result = subprocess.run(
        [binary, tmp_path, tmp_path, tmp_path],
        env={**os.environ, "SYSTEMD_IN_INITRD": "1"},
    )
    assert result.returncode == 1
