"""scripts/check-ogc-wireplumber-refs.py, with fixture text and no network."""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "check_ogc_wireplumber_refs", REPO / "scripts/check-ogc-wireplumber-refs.py"
)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

SHA = "1" * 40
WP = "0.5.18-0-g" + "a" * 40
TOML = "v0.1.1-0-g" + "b" * 40
JUNCTION = f"""kind: junction
sources:
- kind: git_repo
  url: gitlab:freedesktop-sdk/freedesktop-sdk.git
  ref: freedesktop-sdk-26.08.4-0-g{SHA}
- kind: patch_queue
  path: patches/base
(?):
- flavor == "ogc":
    sources:
      (>):
      - kind: patch_queue
        path: patches/ogc
"""


def element(wireplumber=WP, cpptoml=TOML):
    return f"""kind: meson
sources:
# A comment.
- kind: git_repo
  url: freedesktop:pipewire/wireplumber.git
  track: '*.*.*'
  ref: {wireplumber}
- kind: git_repo
  url: github:skystrife/cpptoml.git
  directory: subprojects/cpptoml
  ref: {cpptoml}
- kind: patch_queue
  path: patches/ogc-wireplumber
"""


def run(tmp_path, ours=None, upstream=None, patch=None, queue="base", fetch=None):
    for name, text in (
        ("elements/freedesktop-sdk.bst", JUNCTION),
        ("elements/ogc/wpctl.bst", ours or element()),
        ("patches/base/0001.patch", "--- a/elements/components/pipewire.bst\n"),
        ("patches/ogc/0001.patch", "--- a/elements/extensions/mesa.bst\n"),
    ):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    if patch:
        (tmp_path / "patches" / queue / "0002.patch").write_text(patch)

    def fake_fetch(sha):
        assert sha == SHA
        return upstream or element()

    check.check(tmp_path, fetch or fake_fetch)


def test_equal_refs_pass(tmp_path):
    run(tmp_path)


@pytest.mark.parametrize("name", ["wireplumber", "cpptoml"])
def test_differing_ref_fails_and_names_both_values(tmp_path, name):
    other = "v9-0-g" + "c" * 40
    with pytest.raises(check.CheckError) as error:
        run(tmp_path, upstream=element(**{name: other}))
    assert other in str(error.value)
    assert (WP if name == "wireplumber" else TOML) in str(error.value)


@pytest.mark.parametrize("side", ["ours", "upstream"])
@pytest.mark.parametrize("name", ["wireplumber.git", "cpptoml.git"])
def test_missing_source_fails(tmp_path, side, name):
    with pytest.raises(check.CheckError, match=name):
        run(tmp_path, **{side: element().replace(name, "other.git")})


@pytest.mark.parametrize("queue", ["base", "ogc"])
def test_junction_patch_of_wireplumber_fails(tmp_path, queue):
    patch = "diff --git a/elements/components/wireplumber.bst b/elements/components/wireplumber.bst\n"
    with pytest.raises(check.CheckError, match="0002.patch"):
        run(tmp_path, patch=patch, queue=queue)


def test_unparsable_junction_ref_fails():
    with pytest.raises(check.CheckError, match="ref"):
        check.junction_commit(JUNCTION.replace(SHA, "main"))


def test_failed_fetch_fails(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise OSError("no network")

    monkeypatch.setattr(check.urllib.request, "urlopen", refuse)
    monkeypatch.setattr(check.time, "sleep", lambda seconds: None)
    with pytest.raises(check.CheckError, match="no network"):
        run(tmp_path, fetch=check.fetch_element)


def test_workflow_checks_before_the_cleanup_and_the_build():
    workflow = (REPO / ".github/workflows/build-tromso-ogc.yml").read_text()
    job = workflow.split("\n  patched:\n", 1)[1].split("\n  iso:\n", 1)[0]
    step = job.index("python3 scripts/check-ogc-wireplumber-refs.py")
    assert job.index("actions/checkout@") < step < job.index("free-disk-space@")
    paths = workflow.split("    paths:\n", 1)[1].split("  workflow_dispatch:", 1)[0]
    junction = (REPO / "elements/freedesktop-sdk.bst").read_text()
    for queue in check.patch_queues(junction):
        assert f"      - {queue}/**\n" in paths
    assert "      - scripts/check-ogc-wireplumber-refs.py\n" in paths
