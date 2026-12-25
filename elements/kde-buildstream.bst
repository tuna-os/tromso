# The official KDE BuildStream project (invent.kde.org/packaging/kde-buildstream).
# KDE Linux builds its `testing-buildstream` edition from it.
#
# Two groups of elements are used from it:
# - Qt-free leaf components, `components/` (step 10 groups 1 to 3,
#   tuna-os/tromso#533): from kde/deps.bst, from the small elements in
#   kde-linux-deps/ that add Tromsø's own files, links or integration commands
#   to an upstream component, and from the local elements that need one
#   (NetworkManager-openvpn, openrazer-daemon, tromso/hardware-enablement).
#   nfs-utils, noto-fonts and udev-hid-bpf stay local on purpose; see "Status
#   of step 10" in docs/UPSTREAM-ALIGNMENT.md.
# - Qt, `qt/` (step 11, tuna-os/tromso#534).
# ALLOWED_USERS in tests/pytest/test_kde_buildstream_junction.py lists all
# users; an element that is not listed must be added there in the same pull
# request (tuna-os/tromso#521, steps 10 to 12).
#
# The pin is also the upstream state that docs/UPSTREAM-ALIGNMENT.md compares
# against, and the "parallel junction" for trial builds that ADR 0003 asks for.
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
# The nested freedesktop-sdk.bst junction is overridden with Tromsø's own
# (below), so the image has one base. Elements from `components/` and `qt/` are
# built against Tromsø's freedesktop-sdk, not the one upstream pins. That also
# removes the upstream patch queue: upstream patches the kernel and systemd for
# KDE Linux, and Tromsø boots through bootc and cannot use those patches.
#
# The upstream has no tags, so the ref is a plain commit id. Update it by
# hand or with a manual run of .github/workflows/track-junctions.yml. Each new
# ref needs a full image build and a boot proof (docs/MAINTAINING.md).
# track-bst-sources.yml does not track this file.
kind: junction

sources:
- kind: git_repo
  url: kde_packaging:kde-buildstream.git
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
