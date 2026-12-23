kind: manual

# jxrlib itself comes from the official KDE BuildStream project (step 10 of
# tuna-os/tromso#521). It installs into /usr/lib/jxrlib, so this element puts
# the two commands on PATH. The shared libraries libjpegxr.so and libjxrglue.so
# that the old local recipe installed are no longer shipped, on purpose:
# nothing in this repository links to them.
build-depends:
- freedesktop-sdk.bst:public-stacks/runtime-gnu.bst

depends:
- kde-buildstream.bst:components/jxrlib.bst

variables:
  strip-binaries: ''

config:
  install-commands:
  - |
    install -d "%{install-root}%{bindir}"
    ln -s ../lib/jxrlib/bin/JxrEncApp "%{install-root}%{bindir}/JxrEncApp"
    ln -s ../lib/jxrlib/bin/JxrDecApp "%{install-root}%{bindir}/JxrDecApp"
