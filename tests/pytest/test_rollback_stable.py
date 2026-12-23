"""Rollback moves only signed digests, and a stuck promotion is visible (#286).

These tests run the production shell from the workflows with fake `sudo`,
`skopeo`, `cosign` and `gh` binaries.
"""

import json
import os
import re
import subprocess
from itertools import product
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github/workflows"
IMAGE = "ghcr.io/tuna-os/tromso"
SHA = "a" * 40
DIGEST = "sha256:" + "b" * 64
ARM_DIGEST = "sha256:" + "c" * 64
TITLE = "Stable promotion failed: Promote main to stable"


def workflow(name):
    return yaml.safe_load((WORKFLOWS / name).read_text())


def step(job, name):
    return next(s for s in job["steps"] if s.get("name") == name)


def run(tmp_path, script, fakes, **env):
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    for name, body in fakes.items():
        (bindir / name).write_text("#!/bin/bash\nset -eu\n" + body)
        (bindir / name).chmod(0o755)
    log = tmp_path / "calls"
    log.write_text("")
    output = tmp_path / "output"
    output.write_text("")
    result = subprocess.run(
        ["bash", "-e", "-c", script], cwd=tmp_path, capture_output=True, text=True,
        env={**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "CALLS": str(log),
             "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
             "GITHUB_REPOSITORY": "tuna-os/tromso", **env})
    return result, log.read_text().splitlines(), output.read_text()


# ── rollback ─────────────────────────────────────────────────────────────────

SUDO = 'exec "$@"\n'
SKOPEO = """
echo "skopeo $*" >> "$CALLS"
[ "$1" = inspect ] || exit 0
ref=$(grep -o 'docker://[^ ]*' <<< "$*")
jq -er --arg tag "${ref##*:}" '.[$tag]' <<< "$TAGS"
"""
COSIGN = """
echo "cosign $*" >> "$CALLS"
[[ " $SIGNED " == *" ${2##*@} "* ]]
"""


def rollback_job():
    return workflow("rollback-stable.yml")["jobs"]["rollback"]


def verify(tmp_path, tags, signed):
    return run(tmp_path, step(rollback_job(), "Verify target signatures")["run"],
               {"sudo": SUDO, "skopeo": SKOPEO, "cosign": COSIGN},
               TARGET_SHA=SHA, TAGS=json.dumps(tags), SIGNED=" ".join(signed))


ALL_TAGS = {SHA: DIGEST, f"{SHA}-aarch64": ARM_DIGEST, "stable-aarch64": "sha256:" + "d" * 64}


def test_signature_is_verified_before_any_tag_or_branch_moves():
    """The check also runs in a dry run, and nothing can skip it."""
    steps = rollback_job()["steps"]
    names = [s.get("name") for s in steps]
    check = names.index("Verify target signatures")
    assert names.index("Install cosign") < check
    assert check < names.index("Roll back image tags") < names.index("Move stable branch")
    for name in ("Install cosign", "Verify target signatures"):
        assert "if" not in step(rollback_job(), name)
        assert "continue-on-error" not in step(rollback_job(), name)
    for name in ("Roll back image tags", "Move stable branch"):
        assert step(rollback_job(), name)["if"] == "${{ !inputs.dry_run }}"
    header = (WORKFLOWS / "rollback-stable.yml").read_text().split("\non:")[0]
    assert "no cosign yet" not in header


def test_rollback_trusts_only_the_main_image_build(tmp_path):
    result, calls, output = verify(tmp_path, ALL_TAGS, [DIGEST, ARM_DIGEST])
    assert result.returncode == 0, result.stderr
    assert output == f"digest={DIGEST}\naarch64_digest={ARM_DIGEST}\n"
    checks = [c for c in calls if c.startswith("cosign ")]
    assert [c.split()[2] for c in checks] == [f"{IMAGE}@{DIGEST}", f"{IMAGE}@{ARM_DIGEST}"]
    signer = "https://github.com/tuna-os/tromso/.github/workflows/build-tromso-multirunner.yml@refs/heads/"
    for check in checks:
        assert "--certificate-oidc-issuer https://token.actions.githubusercontent.com" in check
        identity = re.search(r"--certificate-identity-regexp (\S+)", check).group(1)
        assert re.search(identity, signer + "main")
        assert not re.search(identity, signer + "main2")
        assert not re.search(identity, signer + "stable")


@pytest.mark.parametrize("tags,signed", [
    (ALL_TAGS, [ARM_DIGEST]),                     # x86_64 target is unsigned
    ({"stable-aarch64": ARM_DIGEST}, [DIGEST]),   # x86_64 target is missing
    ({SHA: "latest"}, ["latest"]),                # not a digest
])
def test_unverified_target_stops_the_rollback(tmp_path, tags, signed):
    result, _, output = verify(tmp_path, tags, signed)
    assert result.returncode != 0
    assert "digest=" not in output


@pytest.mark.parametrize("tags,signed,warns", [
    ({SHA: DIGEST}, [DIGEST], False),                                  # never published
    ({SHA: DIGEST, "stable-aarch64": ARM_DIGEST}, [DIGEST], True),     # no target build
    (ALL_TAGS, [DIGEST], True),                                        # unsigned target
])
def test_aarch64_gap_does_not_block_the_x86_64_rollback(tmp_path, tags, signed, warns):
    result, _, output = verify(tmp_path, tags, signed)
    assert result.returncode == 0, result.stderr
    assert output == f"digest={DIGEST}\n"
    assert ("::warning::" in result.stdout) == warns


@pytest.mark.parametrize("arm", [ARM_DIGEST, ""])
def test_rollback_copies_the_verified_digests(tmp_path, arm):
    roll = step(rollback_job(), "Roll back image tags")
    assert roll["env"] == {"DIGEST": "${{ steps.verify.outputs.digest }}",
                           "AARCH64_DIGEST": "${{ steps.verify.outputs.aarch64_digest }}"}
    assert step(rollback_job(), "Verify target signatures")["id"] == "verify"
    result, calls, _ = run(tmp_path, roll["run"],
                           {"sudo": SUDO, "skopeo": SKOPEO, "date": "echo 20260101-0000\n"},
                           DIGEST=DIGEST, AARCH64_DIGEST=arm)
    assert result.returncode == 0, result.stderr
    expected = [(DIGEST, "stable"), (DIGEST, "stable-rollback-20260101-0000")]
    if arm:
        expected += [(arm, "stable-aarch64"), (arm, "stable-rollback-20260101-0000-aarch64")]
    assert calls == [f"skopeo copy --preserve-digests docker://{IMAGE}@{digest} docker://{IMAGE}:{tag}"
                     for digest, tag in expected]


# ── promotion alert ──────────────────────────────────────────────────────────

def alert_job():
    return workflow("promote-stable.yml")["jobs"]["alert"]


def test_alert_covers_every_promotion_job():
    jobs = workflow("promote-stable.yml")["jobs"]
    assert sorted(alert_job()["needs"]) == sorted(set(jobs) - {"alert"})


def test_alert_runs_on_failure_or_timeout_only():
    """A job that times out is `cancelled`, but the run itself is not."""
    expression = alert_job()["if"].removeprefix("${{").removesuffix("}}")
    expression = (expression.replace("contains(needs.*.result, 'cancelled')", "timed_out")
                  .replace("!cancelled()", "not run_cancelled").replace("failure()", "failed")
                  .replace("&&", "and").replace("||", "or").strip())
    for failed, timed_out, run_cancelled in product((True, False), repeat=3):
        assert eval(expression, {"__builtins__": {}}, {
            "failed": failed, "timed_out": timed_out, "run_cancelled": run_cancelled,
        }) == (failed or (timed_out and not run_cancelled))


def test_alert_can_only_write_issues():
    job = alert_job()
    assert job["permissions"] == {"issues": "write"}
    assert not any("uses" in s for s in job["steps"])


@pytest.mark.parametrize("existing,action", [
    ([], "issue create"),
    ([{"number": 7, "title": f"Discuss: {TITLE}"}], "issue create"),  # search is fuzzy
    ([{"number": 7, "title": "other"}, {"number": 9, "title": TITLE}], "issue comment 9"),
])
def test_alert_opens_one_issue_then_updates_it(tmp_path, existing, action):
    report = step(alert_job(), "Open or update the promotion alert")
    assert report["env"]["NEEDS"] == "${{ toJSON(needs) }}"
    needs = {"candidate": {"result": "success"}, "luks": {"result": "failure"},
             "promote": {"result": "skipped"}}
    result, calls, _ = run(tmp_path, report["run"], {"gh": """
echo "gh $*" >> "$CALLS"
[ "$2" != list ] || echo "$EXISTING"
"""}, EXISTING=json.dumps(existing), NEEDS=json.dumps(needs), TITLE=report["env"]["TITLE"],
        GH_TOKEN="token", GITHUB_SERVER_URL="https://github.com", GITHUB_RUN_ID="42")
    assert result.returncode == 0, result.stderr
    writes = [c for c in calls if c.startswith(("gh issue create", "gh issue comment"))]
    assert len(writes) == 1
    assert writes[0].startswith(f"gh {action}")
    text = "\n".join(calls)
    assert "https://github.com/tuna-os/tromso/actions/runs/42" in text
    assert "- `luks`: failure" in text
    assert "`candidate`" not in text


def test_alert_fails_when_the_issue_lookup_fails(tmp_path):
    """A failed search must not open a duplicate issue."""
    report = step(alert_job(), "Open or update the promotion alert")
    result, calls, _ = run(tmp_path, report["run"], {"gh": """
echo "gh $*" >> "$CALLS"
exit 1
"""}, NEEDS="{}", TITLE=TITLE, GH_TOKEN="token", GITHUB_SERVER_URL="https://github.com",
        GITHUB_RUN_ID="42")
    assert result.returncode != 0
    assert len(calls) == 1
