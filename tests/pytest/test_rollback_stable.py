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
        ["bash", "-e", "-c", script], cwd=tmp_path, capture_output=True, text=True, check=False,
        env={**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "CALLS": str(log),
             "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
             "GITHUB_REPOSITORY": "tuna-os/tromso", **env})
    return result, log.read_text().splitlines(), output.read_text()


# ── rollback ─────────────────────────────────────────────────────────────────

SUDO = 'exec "$@"\n'
SKOPEO = """
echo "skopeo $*" >> "$CALLS"
if [ "$1" = list-tags ]; then
  [ -z "${LIST_FAILS:-}" ] || { echo "$LIST_FAILS"; exit "$LIST_STATUS"; }
  jq '{Repository: "fake", Tags: keys}' <<< "$FAKE_TAGS"
  exit
fi
[ "$1" = inspect ] || exit 0
ref=$(grep -o 'docker://[^ ]*' <<< "$*")
[ "${ref##*:}" != "${UNREADABLE:-}" ] || { echo "503 Service Unavailable" >&2; exit 1; }
jq -er --arg tag "${ref##*:}" '.[$tag]' <<< "$FAKE_TAGS"
"""
COSIGN = """
echo "cosign $*" >> "$CALLS"
case " $* " in
  *" --key "*) signed=$KEY_SIGNED ;;
  *) signed=$SIGNED ;;
esac
[[ " $signed " == *" ${2##*@} "* ]]
"""


def rollback_job():
    return workflow("rollback-stable.yml")["jobs"]["rollback"]


def verify(tmp_path, tags, signed, key_signed=None, **env):
    """`signed` have the keyless signature; `key_signed` defaults to the same."""
    key_signed = signed if key_signed is None else key_signed
    return run(tmp_path, step(rollback_job(), "Verify target signatures")["run"],
               {"sudo": SUDO, "skopeo": SKOPEO, "cosign": COSIGN},
               TARGET_SHA=SHA, FAKE_TAGS=json.dumps(tags), SIGNED=" ".join(signed),
               KEY_SIGNED=" ".join(key_signed), **env)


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


def test_actions_with_write_access_are_pinned_to_the_locked_commit():
    """The rollback job can push `stable` and move GHCR tags, so a moved action
    tag must not reach it. actions.lock alone does not make `uses:` immutable."""
    lock = yaml.safe_load((WORKFLOWS / "actions.lock").read_text())
    refs = [s["uses"] for s in rollback_job()["steps"] if "uses" in s]
    assert {ref.split("@")[0] for ref in refs} == {"actions/checkout", "sigstore/cosign-installer"}
    assert sorted(lock["workflows"][".github/workflows/rollback-stable.yml"]) == sorted(refs)
    for ref in refs:
        commit = ref.split("@")[1]
        assert re.fullmatch("[0-9a-f]{40}", commit), ref
        assert lock["dependencies"][ref]["commit"] == f"sha1-{commit}"


def test_rollback_trusts_only_the_main_image_build(tmp_path):
    result, calls, output = verify(tmp_path, ALL_TAGS, [DIGEST, ARM_DIGEST])
    assert result.returncode == 0, result.stderr
    assert output == f"digest={DIGEST}\naarch64_digest={ARM_DIGEST}\n"
    cosign = [c for c in calls if c.startswith("cosign ")]
    assert [c for c in cosign if "--key" in c] == [
        f"cosign verify {IMAGE}@{digest} --key cosign.pub --new-bundle-format=false"
        for digest in (DIGEST, ARM_DIGEST)
    ]
    checks = [c for c in cosign if "--key" not in c]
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


def test_target_without_a_key_signature_stops_the_rollback(tmp_path):
    """Installed machines refuse it, so :stable must not move to it (#659)."""
    result, _, output = verify(tmp_path, ALL_TAGS, [DIGEST, ARM_DIGEST], key_signed=[ARM_DIGEST])
    assert result.returncode != 0
    assert "digest=" not in output
    assert "key signature" in result.stdout


def test_aarch64_without_a_key_signature_is_not_moved(tmp_path):
    result, _, output = verify(tmp_path, ALL_TAGS, [DIGEST, ARM_DIGEST], key_signed=[DIGEST])
    assert result.returncode == 0, result.stderr
    assert "aarch64_digest=" not in output
    assert "aarch64_incomplete=" in output


def test_runbook_manual_restore_checks_the_key_signature():
    runbook = (REPO / "runbooks/rollback-a-bad-stable-release.md").read_text()
    restore = runbook.split("To restore the tag manually", 1)[1].split("## 5.", 1)[0]
    command = restore.replace("\\\n", " ")
    check = 'cosign verify "${IMAGE}@${DIGEST}" --key cosign.pub --new-bundle-format=false'
    assert check in " ".join(command.split())
    assert command.index("--key cosign.pub") < command.index("skopeo copy")


@pytest.mark.parametrize("tags,signed,warns", [
    ({SHA: DIGEST}, [DIGEST], False),                                  # never published
    ({SHA: DIGEST, "stable-aarch64": ARM_DIGEST}, [DIGEST], True),     # no target build
])
def test_aarch64_gap_does_not_block_the_x86_64_rollback(tmp_path, tags, signed, warns):
    result, _, output = verify(tmp_path, tags, signed)
    assert result.returncode == 0, result.stderr
    assert output == f"digest={DIGEST}\n"
    assert ("::warning::" in result.stdout) == warns


@pytest.mark.parametrize("tags,signed,env", [
    (ALL_TAGS, [DIGEST, ARM_DIGEST], {"UNREADABLE": f"{SHA}-aarch64"}),
    (ALL_TAGS, [DIGEST, ARM_DIGEST], {"LIST_FAILS": "503", "LIST_STATUS": "1"}),
    (ALL_TAGS, [DIGEST, ARM_DIGEST], {"LIST_FAILS": "{}", "LIST_STATUS": "0"}),  # malformed list
    ({**ALL_TAGS, f"{SHA}-aarch64": "latest"}, [DIGEST, "latest"], {}),          # not a digest
    (ALL_TAGS, [DIGEST], {}),  # unsigned, or cosign could not read the signature
])
def test_unresolved_aarch64_marks_the_rollback_incomplete(tmp_path, tags, signed, env):
    """A read error is not proof that a tag is absent. The x86_64 half still
    moves, but the run must not end green."""
    result, _, output = verify(tmp_path, tags, signed, **env)
    assert result.returncode == 0, result.stderr
    lines = output.splitlines()
    assert lines[0] == f"digest={DIGEST}"
    assert len(lines) == 2 and re.match("aarch64_incomplete=.+", lines[1])
    assert "::error::" in result.stdout


def test_incomplete_rollback_fails_the_run_after_the_x86_64_half(tmp_path):
    steps = rollback_job()["steps"]
    last = steps[-1]
    assert last["name"] == "Fail an incomplete rollback"
    assert last["if"] == "${{ steps.verify.outputs.aarch64_incomplete != '' }}"
    assert "continue-on-error" not in last
    result, _, _ = run(tmp_path, last["run"], {}, REASON="cannot read x")
    assert result.returncode != 0
    assert "::error::" in result.stdout and "cannot read x" in result.stdout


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


# ── promotion ────────────────────────────────────────────────────────────────

KEY_CHECK = "Verify the candidate key signature"


def promote_job():
    return workflow("promote-stable.yml")["jobs"]["promote"]


def test_key_signature_is_verified_before_promotion():
    steps = promote_job()["steps"]
    names = [s.get("name") for s in steps]
    check = names.index(KEY_CHECK)
    assert names.index("Install cosign") < check
    assert check < names.index("Publish verified digest and fast-forward stable")
    for item in steps:
        assert "if" not in item and "continue-on-error" not in item
    installer = step(promote_job(), "Install cosign")["uses"]
    assert re.fullmatch(r"sigstore/cosign-installer@[0-9a-f]{40}", installer)
    lock = yaml.safe_load((WORKFLOWS / "actions.lock").read_text())
    assert lock["workflows"][".github/workflows/promote-stable.yml"] == [installer]


@pytest.mark.parametrize("key_signed", [[DIGEST], []])
def test_promotion_requires_the_key_signature(tmp_path, key_signed):
    """Installed machines refuse a digest without it (#659)."""
    check = step(promote_job(), KEY_CHECK)
    assert check["env"]["DIGEST"] == "${{ needs.candidate.outputs.digest }}"
    result, calls, _ = run(tmp_path, check["run"], {"cosign": COSIGN, "gh": """
echo "gh $*" >> "$CALLS"
echo "public key"
"""}, DIGEST=DIGEST, SIGNED="", KEY_SIGNED=" ".join(key_signed),
        GH_TOKEN="token", RUNNER_TEMP=str(tmp_path))
    assert (result.returncode == 0) == bool(key_signed), result.stderr
    assert calls == [
        "gh api repos/tuna-os/tromso/contents/cosign.pub?ref=main -H Accept: application/vnd.github.raw+json",
        f"cosign verify {IMAGE}@{DIGEST} --key {tmp_path}/cosign.pub --new-bundle-format=false",
    ]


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
