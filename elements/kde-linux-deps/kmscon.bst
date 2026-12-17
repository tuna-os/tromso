kind: import

# kmscon itself comes from the official KDE BuildStream project (step 10 of
# tuna-os/tromso#521). Only the preset that keeps its virtual terminals off
# the display stays Tromsø's: see tests/pytest/test_kmscon_leaves_the_display_to_sddm.py.
depends:
- kde-buildstream.bst:components/kmscon.bst

sources:
- kind: local
  path: files/kmscon/91-kmscon.preset

config:
  target: /usr/lib/systemd/system-preset
