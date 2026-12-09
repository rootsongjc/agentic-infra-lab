# Components

[The Local profile](../profiles/local/profile.yaml) applies the shared namespace and gateway objects, Agentgateway, monitoring, OpenSandbox and the photo app. It selects gVisor by default and adds Jaeger when tracing is enabled. The separate [release manifest](release-demo/manifests.yaml) declares the Kubernetes rollout demo.

- [Gateway and MCP routes](agentgateway/README.md)
- [OpenSandbox](opensandbox/README.md) and [gVisor](gvisor/README.md)
- [Metrics](monitoring/README.md) and [tracing](jaeger/README.md)
- [Demo deployment](demo/README.md)

Configuration kept for experiments and later deployments is described in [Future plans](../docs/roadmap.md).
