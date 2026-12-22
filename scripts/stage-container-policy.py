#!/usr/bin/env python3
"""Stage the container policy element of a checkout as an image build context.

Branch builds are not published, so test-signed-update.yml puts the policy
files of the branch under test on a published image. This script does not hold
a copy of the policy: it takes the commands of
elements/tromso/containers-config.bst, and the local files that the element
build-depends on, from the given checkout. The Containerfile then runs them as
BuildStream does, against an empty install root.

It does not cover the split rules and the compose. For those, run the workflow
on a published image with policy_from_ref off.

Usage: stage-container-policy.py <checkout> <new-context-directory>
"""

import re
import shutil
import sys
from pathlib import Path

import yaml

ELEMENT = "tromso/containers-config.bst"
INSTALL_ROOT = "/install-root"
CONTAINERFILE = f"""\
ARG BASE
FROM ${{BASE}} AS element
COPY sources/ /
COPY commands/ /policy-commands/
RUN mkdir {INSTALL_ROOT} && for c in /policy-commands/*.sh; do sh -e "$c" || exit 1; done

FROM ${{BASE}}
COPY --from=element {INSTALL_ROOT}/ /
"""


def inside(root: Path, relative: str) -> Path:
    path = (root / relative.lstrip("/")).resolve()
    if not path.is_relative_to(root.resolve()):
        raise SystemExit(f"ERROR: {relative} is outside {root}")
    return path


def load(checkout: Path, element: str) -> dict:
    return yaml.safe_load(inside(checkout / "elements", element).read_text(encoding="utf-8"))


def stage_import(checkout: Path, element: str, sources: Path) -> None:
    """Copy the local sources of a `kind: import` element to its target."""
    data = load(checkout, element)
    if data["kind"] != "import" or any(s["kind"] != "local" for s in data["sources"]):
        raise SystemExit(f"ERROR: cannot stage {element}: only imports of local files are supported")
    target = inside(sources, data.get("config", {}).get("target", "/"))
    target.mkdir(parents=True, exist_ok=True)
    for source in data["sources"]:
        path = inside(checkout, source["path"])
        if path.is_dir():
            shutil.copytree(path, target, dirs_exist_ok=True)
        else:
            shutil.copy(path, target)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: stage-container-policy.py CHECKOUT CONTEXT")
    checkout, context = map(Path, sys.argv[1:])
    sources, commands = context / "sources", context / "commands"
    sources.mkdir(parents=True)
    commands.mkdir()

    element = load(checkout, ELEMENT)
    for dependency in element["build-depends"]:
        # A junction element (`junction.bst:element.bst`) is the base system,
        # which the published image already has.
        if ":" not in dependency:
            stage_import(checkout, dependency, sources)
    for number, command in enumerate(element["config"]["commands"]):
        command = command.replace("%{install-root}", INSTALL_ROOT)
        if unknown := re.search(r"%\{[^}]*\}", command):
            raise SystemExit(f"ERROR: {ELEMENT} uses {unknown.group()}, which this script does not expand")
        (commands / f"{number:02}.sh").write_text(command, encoding="utf-8")
    (context / "Containerfile").write_text(CONTAINERFILE, encoding="utf-8")


if __name__ == "__main__":
    main()
