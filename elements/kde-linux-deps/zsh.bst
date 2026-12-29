kind: stack

# zsh itself comes from the official KDE BuildStream project (step 10 of
# tuna-os/tromso#521). Upstream does not register it as a login shell, so this
# stack does.
#
# Upstream zsh reads its global files from /etc/zsh, not /etc, and installs an
# /etc/zsh/zprofile that sources /etc/profile. No other element may install
# files there (tests/pytest/test_kde_buildstream_runtime_deps.py).
depends:
- kde-buildstream.bst:components/zsh.bst

public:
  bst:
    integration-commands:
    - echo %{bindir}/zsh >> /etc/shells
