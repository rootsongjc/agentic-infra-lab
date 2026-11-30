# components/agentgateway

[Agentgateway](https://github.com/agentgateway/agentgateway) is the AI & Agent Gateway:
a single gateway with a single replica. It receives model requests from the harness and
calls the llm-d EPP to choose a vLLM replica. Since the three-act demo it has two more
jobs:

- **MCP gateway.** Every tool call of the agent goes through it (owner decision,
  2026-11-27). [`manifests/mcp.yaml`](manifests/mcp.yaml) declares one MCP endpoint,
  `/mcp`, over two tool servers (the sandbox and image editing), with a static API key
  and a rule per tool. Every profile uses it. Until 2026-11-30 it declared a third
  server, the stage camera, which was dropped on 2026-11-28 and never written, and the
  local profile had its own variant for it; both were removed.
- **Public entry of the demo.** [`manifests/gateway.yaml`](manifests/gateway.yaml) has a
  second listener, `public`, which admits routes of the `demo` namespace only; the routes
  and their rate limits are in [`../demo/`](../demo/).

- **Egress proxy of the sandboxes** (owner decision, 2026-11-27). A third listener,
  `egress` on port 3128, which sandbox pods use as their HTTP proxy.
  [`manifests/sandbox-egress.yaml`](manifests/sandbox-egress.yaml) gives it a catch-all
  route that the gateway answers with `403`, and a check route; nothing is forwarded.
  The sandbox `NetworkPolicy` in [`../opensandbox/`](../opensandbox/) admits sandboxes to
  that port only. This is not the egress-gateway role of the reference keynote, which
  belongs to agent-substrate and knows sandboxes by identity; here the gateway sees an
  address.

Its tracing is switched on by a policy in [`../jaeger/`](../jaeger/).

Status: configuration on paper. `values.yaml` (charts `agentgateway-crds` and `agentgateway` v1.7.0), `manifests/gateway.yaml`, `manifests/mcp.yaml` and `manifests/sandbox-egress.yaml`. The MCP endpoint and the listeners were applied in throwaway local VMs with stand-in tool servers, the egress listener with a real gVisor sandbox (`docs/compatibility.md`, sections N and P). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
