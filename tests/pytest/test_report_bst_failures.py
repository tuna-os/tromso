"""A failed image build names the failing element in a public annotation.

The job log needs repository rights, so without the annotation a reader sees
only "Process completed with exit code 255" (tuna-os/tromso#534).
"""

import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts/report-bst-failures.py"
RULE = "=" * 70

# The layout is BuildStream's own (message-format of buildstream-ci.conf). The
# compiler error is from the plasma-workspace failure of run 50546685724.
FAILED = f"""\
[00:10:00][--:--:--][        ][    main:core activity                 ] START   Build
[00:10:01][--:--:--][1111aaaa][   build:kde/frameworks/kio.bst        ] START   tromso/kio/1111aaaa-build.log
[00:11:00][00:00:59][2222bbbb][   build:kde/plasma/plasma-workspace.bst] FAILURE Running commands

    cmake --build _builddir

[00:11:01][00:01:00][2222bbbb][   build:kde/plasma/plasma-workspace.bst] FAILURE Command failed

    Printing the last 80 lines from log file:
    /root/.cache/buildstream/logs/tromso/plasma-workspace/2222bbbb-build.log
    {RULE}
    appmenu/appmenu.cpp:273:73: error: cannot convert 'QWaylandWindow*' to 'QWaylandSurface*'
    {"x" * 6000}
    100% of the output is above
    ninja: build stopped: subcommand failed.
    {RULE}

[00:12:00][00:01:59][1111aaaa][   build:kde/frameworks/kio.bst        ] SUCCESS tromso/kio/1111aaaa-build.log
[00:12:00][00:02:00][        ][    main:core activity                 ] FAILURE Build
"""

# BuildStream repeats the failures, unindented, after the last message.
SUMMARY = """\
Failure Summary
  kde/plasma/plasma-workspace.bst: summary text
Pipeline Summary
  Build Queue: processed 1, skipped 0, failed 1
"""


def report(tmp_path, text):
    log = tmp_path / "console.log"
    log.write_text(text)
    result = subprocess.run([sys.executable, SCRIPT, log], check=False, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    return result.stdout.splitlines()


def test_names_the_element_and_its_error(tmp_path):
    lines = report(tmp_path, FAILED)
    assert len(lines) == 1, "one annotation for each failed element"
    assert lines[0].startswith("::error title=build kde/plasma/plasma-workspace.bst::Command failed%0A")
    assert "cannot convert 'QWaylandWindow*' to 'QWaylandSurface*'" in lines[0]
    assert "ninja: build stopped" in lines[0]
    assert "100%25 of the output" in lines[0]
    # The runner cuts a longer annotation.
    assert len(lines[0].partition("::Command")[2]) < 4096


def test_the_closing_summary_is_not_part_of_the_error(tmp_path):
    only_failure = FAILED.partition("[00:12:00]")[0]
    assert report(tmp_path, only_failure + SUMMARY) == report(tmp_path, FAILED)


def test_a_failure_that_a_retry_fixed_is_not_reported(tmp_path):
    fetch = "[00:10:0{}][00:00:01][3333cccc][   fetch:kde/apps/kate.bst] {} x\n"
    assert report(tmp_path, fetch.format(1, "FAILURE") + fetch.format(2, "SUCCESS")) == []


def test_an_error_before_any_element_is_reported(tmp_path):
    lines = report(tmp_path, "Error loading project: kde-buildstream.bst: git failed\n")
    assert lines == ["::error title=BuildStream::Error loading project: kde-buildstream.bst: git failed"]


def test_only_ten_annotations_because_github_drops_the_rest(tmp_path):
    line = "[00:10:00][00:00:01][3333cccc][   fetch:kde/apps/a{}.bst] FAILURE x\n"
    lines = report(tmp_path, "".join(line.format(i) for i in range(12)))
    assert len(lines) == 10
    assert "a11.bst" in lines[-1] and "a10.bst" in lines[-1]


def test_the_final_build_reports_its_failures():
    steps = yaml.safe_load((REPO / ".github/workflows/build-final.yml").read_text())["jobs"]["build"]["steps"]
    names = [step.get("name") for step in steps]
    build = steps[names.index("Build Final Target")]
    after = steps[names.index("Build Final Target") + 1]
    assert after["if"] == f"failure() && steps.{build['id']}.outcome == 'failure'"
    assert after["run"] == "python3 scripts/report-bst-failures.py /tmp/bst-console.log"
    assert "tee /tmp/bst-console.log" in build["run"]
