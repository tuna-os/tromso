"""The image's mandatory access control is documented (tuna-os/tromso#790).

The installed system reports SELinux Disabled. docs/ARCHITECTURE.md records
that state and its cause; it must change when the image starts to ship a
policy.

Pure source inspection: stdlib only.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ARCHITECTURE = REPO / "docs" / "ARCHITECTURE.md"
HEADING = "Mandatory Access Control"
NO_POLICY = "The image ships no SELinux policy and no enforcing MAC."
# An SELinux policy element or package, or anything written under /etc/selinux.
POLICY = re.compile(r"(etc|%\{sysconfdir\})/selinux\b|selinux-policy|refpolicy")


def _section():
    parts = re.split(r"^## ", ARCHITECTURE.read_text(encoding="utf-8"), flags=re.M)
    found = [p for p in parts if HEADING in p.splitlines()[0]] if parts else []
    assert len(found) == 1, f"docs/ARCHITECTURE.md needs one '{HEADING}' section"
    return found[0]


def test_architecture_documents_mandatory_access_control():
    section = _section()
    for needed in ("Disabled", "-Dselinux=disabled", "52193493155"):
        assert needed in section, f"the {HEADING} section does not give {needed}"


def test_no_selinux_policy_while_documented_as_absent():
    if NO_POLICY not in _section():
        return
    added = [
        path.relative_to(REPO).as_posix()
        for root in ("elements", "files", "include")
        for path in sorted((REPO / root).rglob("*"))
        if path.is_file()
        and (
            POLICY.search(path.relative_to(REPO).as_posix())
            or POLICY.search(path.read_text(encoding="utf-8", errors="ignore"))
        )
    ]
    assert not added, f"update the {HEADING} section, SELinux policy added by: {added}"
