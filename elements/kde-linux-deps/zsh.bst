kind: stack

# zsh itself comes from the official KDE BuildStream project (step 10 of
# tuna-os/tromso#521). Upstream does not register it as a login shell, so this
# stack does.
depends:
- kde-buildstream.bst:components/zsh.bst

public:
  bst:
    integration-commands:
    - echo %{bindir}/zsh >> /etc/shells
