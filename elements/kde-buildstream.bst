# The official KDE BuildStream project (invent.kde.org/packaging/kde-buildstream).
# KDE Linux builds its `testing-buildstream` edition from it.
#
# Only the leaf components listed in ALLOWED_USERS' elements (step 10 group 1,
# tuna-os/tromso#533) are used from it. It pins the
# upstream state that docs/UPSTREAM-ALIGNMENT.md compares against, and it is
# the "parallel junction" for trial builds that ADR 0003 asks for.
#
# The two plugin junctions are overridden with Tromsø's own (below), so a
# trial target resolves: `just bst show kde-buildstream.bst:qt/qtbase.bst`.
# Without the override BuildStream stops with "Project
# 'buildstream-plugins-community' was loaded in multiple contexts".
# buildstream-plugins-community 2.5.0 is the first release that has every
# source kind the upstream project.conf lists (anitya, cargo2, cpan,
# git_module, git_repo, go_mod_vendor, patch_queue, pypi, zip); 2.3.0 lacks
# anitya and go_mod_vendor.
#
# tests/pytest/test_kde_buildstream_junction.py keeps it inert. The first
# element that uses it must change that test in the same pull request
# (tuna-os/tromso#521, steps 10 to 12).
#
# The nested freedesktop-sdk.bst junction is overridden with Tromsø's own
# (below), so the image has one base. Elements from components/ are built
# against Tromsø's freedesktop-sdk, not the 26.08 one upstream pins.
#
# The upstream has no tags, so the ref is a plain commit id. Update it by
# hand; .github/workflows/track-bst-sources.yml does not track this file.
kind: junction

sources:
- kind: git_repo
  url: kde:packaging/kde-buildstream.git
  track: master
  ref: ee0596eed22fe46a45c357ee976022c47088f9e2

config:
  options:
    arch: '%{arch}'

  overrides:
    plugins/buildstream-plugins.bst: plugins/buildstream-plugins.bst
    plugins/buildstream-plugins-community.bst: plugins/buildstream-plugins-community.bst
    freedesktop-sdk.bst: freedesktop-sdk.bst
