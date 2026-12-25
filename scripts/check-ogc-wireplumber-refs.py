#!/usr/bin/env python3
"""Fail when elements/ogc/wpctl.bst and the junction's WirePlumber differ.

wpctl.bst installs its own wpctl over the one of
freedesktop-sdk.bst:components/wireplumber.bst, so both must build the same
sources. Reads that element at the commit that the junction pins.
"""

import re
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ELEMENT = "elements/components/wireplumber.bst"
URL = "https://gitlab.com/freedesktop-sdk/freedesktop-sdk/-/raw/{}/" + ELEMENT
SOURCES = ("wireplumber.git", "cpptoml.git")


class CheckError(Exception):
    pass


def junction_commit(junction):
    refs = re.findall(r"(?m)^\s*ref:\s*\S+-g([0-9a-f]{40})\s*$", junction)
    if len(refs) != 1:
        raise CheckError("elements/freedesktop-sdk.bst: cannot read the commit of its ref")
    return refs[0]


def patch_queues(junction):
    """All patch_queue paths, also those of an option such as flavor."""
    queues = re.findall(r"(?m)^\s*- kind: patch_queue\n\s*path:\s*(\S+)\s*$", junction)
    if len(queues) != len(re.findall(r"(?m)^\s*- kind: patch_queue\b", junction)):
        raise CheckError("elements/freedesktop-sdk.bst: cannot read a patch_queue path")
    return queues


def git_refs(text, file):
    """The ref of each of SOURCES, from the git_repo sources of an element."""
    found = {name: [] for name in SOURCES}
    for source in re.split(r"(?m)^\s*- (?=kind:)", text):
        url = re.search(r"(?m)^\s*url:\s*(\S+)\s*$", source)
        ref = re.search(r"(?m)^\s*ref:\s*(\S+)\s*$", source)
        if source.startswith("kind: git_repo") and url and ref:
            name = url.group(1).rsplit("/", 1)[-1]
            if name in found:
                found[name].append(ref.group(1))
    for name, refs in found.items():
        if len(refs) != 1:
            raise CheckError(f"{file}: expected one git_repo source with a ref for {name}, found {len(refs)}")
    return {name: refs[0] for name, refs in found.items()}


def fetch_element(commit, attempts=4):
    url = URL.format(commit)
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.read().decode()
        except OSError as error:
            if attempt == attempts:
                raise CheckError(f"cannot fetch {url}: {error}") from error
            time.sleep(5 * attempt)


def check(repo, fetch=fetch_element):
    junction = (repo / "elements/freedesktop-sdk.bst").read_text()
    commit = junction_commit(junction)
    # A patched element is not the one that we fetch.
    changes = re.compile(rf"(?m)^(diff --git|---|\+\+\+|rename (from|to)) .*{re.escape(ELEMENT)}")
    for queue in patch_queues(junction):
        if not (repo / queue).is_dir():
            raise CheckError(f"{queue}: the patch queue of the junction does not exist")
        for patch in sorted((repo / queue).iterdir()):
            if changes.search(patch.read_text(errors="replace")):
                raise CheckError(
                    f"{patch.relative_to(repo)} changes {ELEMENT}: this check cannot "
                    "compare the refs of a patched element"
                )
    ours = git_refs((repo / "elements/ogc/wpctl.bst").read_text(), "elements/ogc/wpctl.bst")
    theirs = git_refs(fetch(commit), f"{ELEMENT} of freedesktop-sdk {commit}")
    differences = [
        f"{name}: elements/ogc/wpctl.bst has {ours[name]}, the junction has {theirs[name]}"
        for name in SOURCES
        if ours[name] != theirs[name]
    ]
    if differences:
        raise CheckError("; ".join(differences))


def main():
    try:
        check(REPO)
    except (CheckError, OSError) as error:
        print(f"::error::{error}")
        return 1
    print("elements/ogc/wpctl.bst has the WirePlumber and cpptoml refs of the junction")
    return 0


if __name__ == "__main__":
    sys.exit(main())
