# Agentgateway

The [Local Gateway](../../profiles/local/manifests/gateway.yaml) provides the demo entry, the internal model and tool listener, and the sandbox egress listener. The model route points to the Mac's llama.cpp server.

The [photo MCP route](manifests/mcp.yaml) provides the sandbox and image tool targets. The [release install](../release-demo/manifests.yaml) adds a separate MCP route for its read-only tools. Photo and release browser requests share the [demo entry](../demo/manifests/demo-entry.yaml).

[Sandbox egress](manifests/sandbox-egress.yaml) defines the HTTP proxy's allowed check and deny routes. The [OpenSandbox NetworkPolicy](../opensandbox/manifests/sandbox-network-policy.yaml) restricts direct egress. See [Local architecture](../../docs/architecture.md) for the request paths.
