# components/opensandbox

[OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) is the Sandbox
Management layer. It creates sandboxes on demand for code the agent runs through MCP.
The agent reaches its MCP server (`opensandbox-mcp` 1.2.1, Streamable HTTP) through
Agentgateway, which lets it call one of that server's 21 tools
([`../agentgateway/manifests/mcp.yaml`](../agentgateway/manifests/mcp.yaml)). Upstream
publishes no image for the MCP server, so it runs from the demo application's image, in
the `local` profile only so far ([`../demo/`](../demo/)).
Which container runtime sandbox pods get is selectable: gVisor (the default),
Kata Containers (opt-in) or runc. `values.yaml` is common to all three; exactly one of
`runtime-kata.yaml`, `runtime-gvisor.yaml` and `runtime-runc.yaml` is layered on top of
it and carries the server's config file. `manifests/sandbox-network-policy.yaml` closes
network egress for sandbox pods whatever the runtime, except to one port: the `egress`
listener of Agentgateway, the sandboxes' HTTP proxy, which refuses what is not allowed
([`../agentgateway/`](../agentgateway/)). See
[`../../docs/sandbox-options.md`](../../docs/sandbox-options.md).

Status: configuration on paper. `values.yaml` (in-repo chart `opensandbox` 1.2.1 at tag `release-1.2.1`). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
