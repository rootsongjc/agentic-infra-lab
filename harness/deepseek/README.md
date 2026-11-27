# harness/deepseek

Configuration for [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness):
the model endpoint (Agentgateway), the MCP server for sandboxed execution
(OpenSandbox), the PowerContext plugin, and the demo task prompt.

Upstream has only pre-releases so far. `versions.yaml` pins `dsh-v0.2.2-rc.1`, which is not
the newest one: it is the release PowerContext v1.6.0 documents its plugin acceptance
against (see [`../../docs/compatibility.md`](../../docs/compatibility.md), row G8).

## Placement: in the cluster, through the SDK

Decided by the owner on 2026-11-27. The demo application imports the Python SDK
(`deepseek-harness-sdk==0.2.2rc2`), which starts the bundled `dsh` runtime as a child
process in the application's pod and drives it over stdio JSON-RPC. What will live in
this directory: the SDK profile patch (model endpoint at Agentgateway, the two MCP tools,
no shell or file tools, session-log upload off), the PowerContext plugin setup, and the
agent's system prompt.

Caveats recorded with the decision, to be checked on real hardware
([`../../docs/demo.md`](../../docs/demo.md), section 2;
[`../../docs/design.md`](../../docs/design.md), risks R18 to R21):

- The SDK's runtime is `0.2.2rc2`; the pin above is the CLI `0.2.2-rc.1`, and no SDK was
  published for that release (`compatibility.md`, L30).
- The PowerContext plugin was accepted against the CLI `0.2.2-rc.1` only (G8); nothing
  covers the SDK runtime (L17).
- Startup time and memory of the runtime are unknown (L32).
- The SDK's minimal profile includes a shell tool with full access; whether it can be
  removed is unknown (L33).

The section below describes the earlier design, in which a person drove the harness from
a terminal on the MacBook. It is kept as the record of that design.

## Reaching the cluster

The MacBook reaches the cluster with `kubectl`, using a kubeconfig fetched from the K3s
server. Management goes through the Kubernetes API, and the `minimal` profile has no
public LoadBalancer or ingress. Kubeconfig files are git-ignored and must never be
committed.

**Assumption, not a confirmed decision:** the harness reaches Agentgateway, PowerContext
and the OpenSandbox API through `kubectl port-forward`, so its endpoints are `localhost`
ports. This follows from "kubectl access" and has not been confirmed or tested. See
[`../../docs/architecture.md`](../../docs/architecture.md).

Status: planned. No configuration yet.
