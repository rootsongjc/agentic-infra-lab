# Demo deployment

- [demo-entry.yaml](manifests/demo-entry.yaml) routes the catalog, demo pages, photo API and WebSocket through the gateway entry. It configures photo rate limits and restricts app ingress.
- [demo-app.yaml](manifests/demo-app.yaml) deploys the photo app and OpenSandbox MCP server. The [Local limits](../../profiles/local/manifests/demo-limits.yaml) allow one photo job to run at a time.
- [Release manifests](../release-demo/manifests.yaml) are installed separately with `hack/local/release-demo.sh deploy`. They declare the console, reader, writer, checkout fixture, MCP route, policies and Grafana dashboard.

[Deployment guide](../../docs/local.md) · [Application sources](../../apps/demo/README.md)
