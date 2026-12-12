# The official KDE BuildStream project (invent.kde.org/packaging/kde-buildstream).
# KDE Linux builds its `testing-buildstream` edition from it.
#
# Step 11 of docs/UPSTREAM-ALIGNMENT.md (tuna-os/tromso#534) made it live:
# Qt comes from `kde-buildstream.bst:qt/`. Step 10 has not moved leaf
# components yet, so the junction still serves only `qt/`.
#
# The two plugin junctions are overridden with Tromso's own (below), so the
# graph resolves: `just bst show kde-buildstream.bst:qt/qtbase.bst`.
# Without the override BuildStream stops with "Project
# 'buildstream-plugins-community' was loaded in multiple contexts".
# buildstream-plugins-community 2.5.0 is the first release that has every
# source kind the upstream project.conf lists (anitya, cargo2, cpan,
# git_module, git_repo, go_mod_vendor, patch_queue, pypi, zip); 2.3.0 lacks
# anitya and go_mod_vendor.
#
# The nested freedesktop-sdk.bst junction is overridden with Tromso's own
# (freedesktop-sdk 26.08, step 4). That removes the upstream patch queue:
# upstream patches the kernel and systemd for KDE Linux, and Tromso boots
# through bootc and cannot use those patches.
#
# tests/pytest/test_kde_buildstream_junction.py keeps the use of this junction
# limited to the elements that a migration step has approved.
#
# The upstream has no tags, so the ref is a plain commit id. Update it by
# hand; .github/workflows/track-bst-sources.yml does not track this file.
kind: junction

sources:
- kind: git_repo
  url: kde:packaging/kde-buildstream.git
  track: master
  ref: ee0596eed22fe46a45c357ee976022c47088f9e2
# Tromso's Qt fixes, applied to the upstream qt/ elements. Each entry says
# when to remove it. There is no queue for the nested freedesktop-sdk: the
# override below replaces it.
- kind: patch_queue
  path: patches/kde-buildstream

config:
  options:
    arch: '%{arch}'

  overrides:
    plugins/buildstream-plugins.bst: plugins/buildstream-plugins.bst
    plugins/buildstream-plugins-community.bst: plugins/buildstream-plugins-community.bst

    # One base for the whole image (docs/UPSTREAM-ALIGNMENT.md section 4.2).
    # This also drops the upstream freedesktop-sdk patch queue, which changes
    # the kernel and systemd for KDE Linux's own boot chain.
    freedesktop-sdk.bst: freedesktop-sdk.bst
