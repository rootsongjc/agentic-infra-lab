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
- **The stage camera is on the Mac.** The local variant of the Gateway's tool endpoint
  ([`manifests/mcp.yaml`](manifests/mcp.yaml)) reaches the camera tool as a native
  process on the Mac, the way it reaches the model server.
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

Status: defined in [`profile.yaml`](profile.yaml), the ordered list of install steps that
`make virtual-test` checks, including that every image exists for `linux/arm64`. Most
steps were run once in throwaway VMs on the Mac Mini (2026-11-27), not all in the same
one: the full set under Lima with Kata, the sandbox path under OrbStack with gVisor, the
tool endpoint, public routes, rate limit and tracing under OrbStack with stand-ins for
the unwritten code. PowerContext was not run.
**Not validated as a whole**; `make deploy` does not exist yet.
