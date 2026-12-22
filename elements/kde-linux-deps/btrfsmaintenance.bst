kind: import

# btrfsmaintenance itself comes from the official KDE BuildStream project
# (step 10 of tuna-os/tromso#521). It installs its units where systemd finds
# them; the former local recipe did not. This preset keeps the timers opt-in.
depends:
- kde-buildstream.bst:components/btrfsmaintenance.bst

sources:
- kind: local
  path: files/btrfsmaintenance/91-btrfsmaintenance.preset

config:
  target: /usr/lib/systemd/system-preset
