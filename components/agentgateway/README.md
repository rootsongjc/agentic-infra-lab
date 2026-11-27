# components/agentgateway

[Agentgateway](https://github.com/agentgateway/agentgateway) is the AI & Agent Gateway:
a single gateway with a single replica. It receives model requests from the harness and
calls the llm-d EPP to choose a vLLM replica. Since the three-act demo it has two more
jobs:

- **MCP gateway.** Every tool call of the agent goes through it (owner decision,
  2026-11-27). [`manifests/mcp.yaml`](manifests/mcp.yaml) declares one MCP endpoint,
  `/mcp`, over three tool servers, with a static API key and a rule per tool; the local
  profile has its own variant, which differs in where the camera is.
- **Public entry of the demo.** [`manifests/gateway.yaml`](manifests/gateway.yaml) has a
  second listener, `public`, which admits routes of the `demo` namespace only; the routes
  and their rate limits are in [`../demo/`](../demo/).

It is not an egress gateway here: that role of Agentgateway belongs to agent-substrate,
which this stack does not have. Its tracing is switched on by a policy in
[`../jaeger/`](../jaeger/).

Status: configuration on paper. `values.yaml` (charts `agentgateway-crds` and `agentgateway` v1.7.0), `manifests/gateway.yaml` and `manifests/mcp.yaml`. The MCP endpoint and the two listeners were applied once in a throwaway local VM with stand-in tool servers (`docs/compatibility.md`, section N). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
