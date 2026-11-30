# profiles/local

The **Local** deployment option: the stack on the owner's Mac Mini (Apple M4, 16 GB, no
NVIDIA GPU), as the low-cost entry. One K3s node in an OrbStack machine; sandbox pods run
under gVisor, the default sandbox runtime, which needs no nested virtualization. With the
opt-in `SANDBOX_RUNTIME=kata` sandbox pods are Kata VMs instead, and the node has to be a
Lima VM with nested virtualization
([`../../docs/sandbox-options.md`](../../docs/sandbox-options.md)).

What differs from `minimal`:

- **No HAMi, no vLLM.** There is no NVIDIA GPU, and nothing honest can stand in for one.
- **The small model runs outside the cluster**, as a native macOS process (llama.cpp on
  Metal), and **image editing is an external API**. Both are `AgentgatewayModel` backends
  of `inference-gateway` ([`manifests/gateway.yaml`](manifests/gateway.yaml)).
- **llm-d routes to simulators.** `sim-gateway` fronts an `InferencePool` of two
  `llm-d-inference-sim` pods ([`manifests/llm-d-sim.yaml`](manifests/llm-d-sim.yaml)).
  The EPP's decisions are real; the tokens and latencies are synthetic.
- **Kata, when selected, needs two overrides** under nested virtualization
  ([`kata-values.yaml`](kata-values.yaml)).
- **No stage camera.** The design had the camera tool as a native process on the Mac,
  reached by a local variant of the Gateway's tool endpoint (`manifests/mcp.yaml`). The
  tool was dropped on 2026-11-28 and that variant removed on 2026-11-30: the profile
  uses the shared
  [`mcp.yaml`](../../components/agentgateway/manifests/mcp.yaml), with two tool servers.
- **Tracing is off by default** (owner decision, 2026-11-27). `TRACING=on` installs
  Jaeger with a smaller store ([`jaeger-values.yaml`](jaeger-values.yaml)) and the
  gateway's tracing policy.
- **Trimmed monitoring and requests**, to fit a 7 GiB VM
  ([`monitoring-values.yaml`](monitoring-values.yaml), [`llm-d-values.yaml`](llm-d-values.yaml),
  [`opensandbox-values.yaml`](opensandbox-values.yaml)).
- The single node is labelled `agentic-infra-lab/gvisor=true` (`agentic-infra-lab/kata=true`
  for the Kata opt-in) and
  `agentic-infra-lab/node=cp-0`: it plays `cp-0`'s role.

Design, memory budget and the list of what Local can and cannot demonstrate:
[`../../docs/deployment-options.md`](../../docs/deployment-options.md).

Status: `make provision`, `bootstrap`, `deploy`, `verify` and `destroy` work with
`PROFILE=local` ([`../../hack/local/`](../../hack/local/)); how to run them and what was
observed is in [`../../docs/local.md`](../../docs/local.md). They were run on the Mac Mini
on 2026-11-28, the steps of [`profile.yaml`](profile.yaml) in one machine for the first
time, with gVisor and with tracing on. **PowerContext is not deployed**: it has no
published image and the build was not tried, so the step is skipped. The demo
application and the OpenSandbox MCP server are deployed from the image built from
[`../../apps/demo`](../../apps/demo/README.md); the camera tool was dropped and is not
written, and its configuration was removed on 2026-11-30. The image-editing step is an external provider when its credentials are set,
and a stub without them. The Kata opt-in is not automated.
Optional settings: [`env.example`](env.example).
