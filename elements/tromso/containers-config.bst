kind: script
description: Install the container policy, Tromso cosign key and registry
  configuration needed to verify Tromso image updates. This is the only element
  that owns the policy. The containers-common package installs its policy to
  the 'sysconf' split (%{sysconfdir}/**), which is excluded by the
  tromso-runtime compose (only 'runtime, bootc, ostree-boot' are included).
  Installing these files here ensures they land in the final OCI image.

build-depends:
- freedesktop-sdk.bst:public-stacks/runtime-gnu.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- tromso/containers-signing-key.bst

variables:
  strip-binaries: ''

config:
  commands:
  - |
    install -Dm644 /dev/stdin "%{install-root}/etc/containers/policy.json" <<'EOF'
    {
        "default": [
            {
                "type": "insecureAcceptAnything"
            }
        ],
        "transports": {
            "docker": {
                "ghcr.io/tuna-os/tromso": [
                    {
                        "type": "sigstoreSigned",
                        "keyPath": "/usr/lib/pki/containers/tromso.pub",
                        "signedIdentity": { "type": "matchRepository" }
                    }
                ],
                "ghcr.io/tuna-os/tromso-ogc": [
                    {
                        "type": "sigstoreSigned",
                        "keyPath": "/usr/lib/pki/containers/tromso.pub",
                        "signedIdentity": { "type": "matchRepository" }
                    }
                ]
            }
        }
    }
    EOF
  - |
    install -Dm644 \
      /usr/lib/pki/containers/cosign.pub \
      "%{install-root}/usr/lib/pki/containers/tromso.pub"
  - |
    install -Dm644 /dev/stdin "%{install-root}/etc/containers/registries.d/tuna-os-tromso.yaml" <<'EOF'
    docker:
      ghcr.io/tuna-os/tromso:
        use-sigstore-attachments: true
      ghcr.io/tuna-os/tromso-ogc:
        use-sigstore-attachments: true
    EOF

public:
  bst:
    split-rules:
      runtime:
        (>):
        - '%{sysconfdir}/containers/policy.json'
        - '%{sysconfdir}/containers/registries.d/tuna-os-tromso.yaml'
        - '%{prefix}/lib/pki/containers/tromso.pub'
