# K3s

The running Local node is configured by [node-setup.sh](../../hack/local/node-setup.sh) during `make bootstrap PROFILE=local`. It disables the bundled Traefik, ServiceLB and Gateway API CRDs. The Local profile installs the pinned Gateway API CRDs and Agentgateway. See [Local deployment](../../docs/local.md) for node checks and logs.
