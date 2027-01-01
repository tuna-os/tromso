kind: import

sources:
- kind: local
  path: files/nm-connectivity-config

config:
  target: "%{indep-libdir}/NetworkManager/conf.d"
