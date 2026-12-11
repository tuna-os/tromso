# Bind /var/home onto /home (mirrors dakota:elements/bluefin/bindmounts.bst).
# The image's /home is a plain directory on the read-only composefs root: the
# tromso layer's /home directory hides the base stack's /home -> /var/home
# link. The installer wrote /home/tester to /etc/passwd, so the account had
# no home ("systemd-tmpfiles: Failed to copy files to /home/tester:
# Read-only file system") and the screen stayed blank after the login
# (tunaOS image-installer run 48740689074). Dakota binds /var/home onto its
# /home directory the same way.
# runtime-gnu gives the sandbox the sh the install commands run in;
# runtime-minimal alone stopped the build with "Staged artifacts do not
# provide command 'sh'" (tromso build 48815260490), as kexec-disable did
# before #660.
kind: manual

build-depends:
- freedesktop-sdk.bst:public-stacks/runtime-gnu.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ''

sources:
- kind: local
  path: files/bindmounts/home.mount

config:
  install-commands:
  - |
    install -Dm644 -t '%{install-root}%{indep-libdir}/systemd/system' home.mount
  - |
    install -Dm755 -d '%{install-root}%{indep-libdir}/systemd/system/local-fs.target.wants'
  - |
    ln -s ../home.mount '%{install-root}%{indep-libdir}/systemd/system/local-fs.target.wants/'
