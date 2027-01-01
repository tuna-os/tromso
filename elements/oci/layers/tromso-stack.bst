kind: stack
description: Tromso layer — KDE Linux base stack plus Tromso-specific additions

depends:
  # Full KDE Linux base — included here so build-oci does not generate
  # whiteout entries for any KDE Linux files missing from the Tromso layer
  - oci/kde-linux/stack.bst
  # Tromso additions and overrides (os-release last so it wins over KDE Linux)
  - tromso/deps.bst
  # Prints the verdict of .github/workflows/boot-gate.yml.
  - tromso/boot-contract.bst
  - oci/os-release.bst

public:
  bst:
    integration-commands:
      # The Aurora/Bluefin common layers alias fastfetch to ublue-fastfetch,
      # which forces Bluefin's config with --config and hides the user's own
      # ~/.config/fastfetch. Tromso ships the TunaOS layout instead
      # (tromso/branding.bst, from tunaos.toml): plain fastfetch reading
      # /etc/xdg/fastfetch/config.jsonc. Same removal tuna-os/tunaOS's
      # 90-image-info.sh performs on its bootc images.
      - rm -f /etc/profile.d/ublue-fastfetch.sh
      - rm -f /usr/share/fish/vendor_conf.d/ublue-fastfetch.fish
      - rm -f /usr/bin/ublue-fastfetch

(?):
- flavor == "ogc":
    depends:
      (>):
      - ogc/deps.bst
