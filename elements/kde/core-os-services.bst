kind: stack
description: Core OS services needed by KDE desktop

depends:
# Network management
- gnome-build-meta.bst:core-deps/NetworkManager.bst

# Power management
- gnome-build-meta.bst:core-deps/upower.bst

# User and session management
- gnome-build-meta.bst:freedesktop-sdk-extra.bst:components/accountsservice.bst
