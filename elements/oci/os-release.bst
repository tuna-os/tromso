# Tromso's os-release, last in oci/layers/tromso-stack.bst so it wins over
# KDE Linux's. Branding keys from tunaos.toml (include/branding-os-release.yml).
kind: manual

(@):
- include/branding-os-release.yml

(?):
- flavor == "ogc":
    variables:
      image-suffix: "-ogc"
      image-flavor: "ogc"
