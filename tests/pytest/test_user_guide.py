"""The user guidance for the first stable release exists (tuna-os/tromso#801).

Pure source inspection: stdlib only.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SECTIONS = ("Install", "Update", "Recovery", "Support status", "Known limitations")


def test_user_guide_is_linked_and_has_the_release_sections():
    guide = REPO / "docs" / "user-guide.md"
    assert guide.is_file(), "docs/user-guide.md is missing"
    headings = re.findall(r"^## (.+)$", guide.read_text(encoding="utf-8"), re.M)
    missing = [s for s in SECTIONS if s not in headings]
    assert not missing, f"docs/user-guide.md lacks sections: {missing}"
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "](docs/user-guide.md)" in readme
