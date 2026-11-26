# harness/deepseek

Configuration for [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness):
the model endpoint (Agentgateway), the MCP server for sandboxed execution
(OpenSandbox), the PowerContext plugin, and the demo task prompt.

Upstream has only pre-releases so far. `versions.yaml` pins `dsh-v0.2.2-rc.1`, which is not
the newest one: it is the release PowerContext v1.6.0 documents its plugin acceptance
against (see [`../../docs/compatibility.md`](../../docs/compatibility.md), row G8).

## Placement: superseded, decision open

The section below describes the earlier design, in which a person drove the harness from
a terminal on the MacBook. With the live photo-editing demo the entry point is a web
page, and the proposal is to run the harness in the cluster through its SDK
(`dsh --profile sdk`, or the `deepseek-harness-sdk` Python package). See
[`../../docs/demo.md`](../../docs/demo.md), section 2, for the options and what is
unknown about them (`compatibility.md`, L16 to L18).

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
