#!/usr/bin/env python3
"""Find and download an earlier OGC kernel CAS artifact from this repository.

Reads GITHUB_REPOSITORY, GITHUB_REF, INPUTS and GITHUB_OUTPUT from the
environment. A run on main accepts artifacts from main only; a pull request
accepts artifacts from this repository and never from a fork. Stdlib only.
"""

import io
import json
import os
import subprocess
import zipfile
from pathlib import Path


def _gh_api(args):
    return subprocess.run(["gh", *args], check=True, capture_output=True).stdout


def _matching_artifact(artifacts, ref):
    for artifact in artifacts:
        if artifact.get("expired"):
            continue
        run = artifact.get("workflow_run") or {}
        repo_id = run.get("repository_id")
        if repo_id is None or run.get("head_repository_id") != repo_id:
            continue
        if ref == "refs/heads/main" and run.get("head_branch") != "main":
            continue
        return artifact
    return None


def main(gh_api=None):
    """Look up, download and unpack the matching ogc-kernel CAS artifact."""
    if gh_api is None:
        gh_api = _gh_api

    repo = os.environ["GITHUB_REPOSITORY"]
    ref = os.environ["GITHUB_REF"]
    inputs = os.environ["INPUTS"]
    output_path = Path(os.environ["GITHUB_OUTPUT"])

    name = f"ogc-kernel-{inputs}"
    outputs = [f"name={name}\n"]

    payload = json.loads(gh_api(["api", f"repos/{repo}/actions/artifacts?name={name}"]))
    artifact = _matching_artifact(payload.get("artifacts", []), ref)
    if artifact is not None:
        zip_bytes = gh_api(["api", f"repos/{repo}/actions/artifacts/{artifact['id']}/zip"])
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            for member in zf.namelist():
                parts = Path(member).parts
                if Path(member).is_absolute() or ".." in parts:
                    raise ValueError(f"unsafe archive entry: {member}")
            zf.extractall(Path.cwd())
        cas = Path("ogc-kernel-cas.tar.zst")
        if cas.exists():
            print(f"{cas}: {cas.stat().st_size} bytes")
        outputs.append("found=true\n")

    with output_path.open("a", encoding="utf-8") as fh:
        fh.writelines(outputs)


if __name__ == "__main__":
    main()
