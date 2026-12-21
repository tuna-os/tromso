"""Keep bst2 image references pinned to the reviewed container digest."""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
IMAGE = (
    "registry.gitlab.com/freedesktop-sdk/infrastructure/"
    "freedesktop-sdk-docker-images/bst2"
)
DIGEST = "sha256:2ca3b449b594e9284bd60f436a4efad1365116b7d3d7129fd08b7a4f459d3561"
TAG = "bst2:64eb0b4930d57a92710822898fb73af6cc1ae35d"


def test_all_bst2_references_use_the_reviewed_digest_and_tag_comment():
    files = [REPO / "Justfile", *(REPO / ".github" / "workflows").glob("*.yml")]
    references = [
        (path.relative_to(REPO), line.strip())
        for path in files
        for line in path.read_text().splitlines()
        if IMAGE in line
    ]

    assert references
    for path, line in references:
        assert re.search(
            rf"{re.escape(IMAGE)}@{re.escape(DIGEST)}(?:[\"')]\s*)*\s+# {re.escape(TAG)}$",
            line,
        ), (
            f"{path} has an unpinned or incorrectly annotated bst2 reference: {line}"
        )
