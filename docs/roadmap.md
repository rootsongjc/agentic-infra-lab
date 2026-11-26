# Roadmap

Status: no phase below has started on real infrastructure. What exists is the design
and a paper check of the pinned versions (next section). Phases are ordered by priority,
not by date.

## Done: design and paper compatibility check

- A concrete plan: [`design.md`](design.md).
- A compatibility matrix for the pinned versions, every claim with its evidence and a
  status: [`compatibility.md`](compatibility.md).
- Values files, manifests and per-profile install steps for every component.
- `make virtual-test`: fetches the pinned charts, renders them, validates them against
  Kubernetes and CRD schemas and checks image tags, without a cluster. It runs on pull
  requests.

This is not validation. It shows that the pinned artifacts exist, render, are
schema-valid and agree on API versions. It shows nothing about the GPU, the driver, KVM,
Kata, scheduling, runtime behaviour or performance; the unknowns listed in
`compatibility.md` are settled only by the P0 phases below.

## P0: Infrastructure compatibility

Prove that the base works together: Vultr servers, KVM, Kata Containers, Kubernetes
and HAMi. This phase decides between K3s and the kubeadm fallback (triggers: R1 in
`design.md`). It needs the owner's decisions on the GPU plan and region first.

**Early check: OpenSandbox on Kubernetes 1.37 (gap G1).** OpenSandbox 1.2.1 declares
Kubernetes v1.34 as its maximum; the owner decided on 2026-11-27 to stay on 1.37 and
test it for real. Run this as soon as K3s is up on the bare-metal server; it needs no
GPU, so it does not wait for the GPU plan decision:

1. Install OpenSandbox with the default runtime (no Kata), then create a sandbox, run a
   command in it, delete it, and confirm the pod is gone. This isolates the Kubernetes
   version question from Kata.
2. Repeat with the Kata RuntimeClass once Kata is installed.

Until step 1 has passed, OpenSandbox on 1.37 stays Unknown (`compatibility.md`, A11).
If it fails with errors that point at the Kubernetes API, the options are, in order:

- a newer OpenSandbox release that raises its declared maximum, if one exists by then;
- report the failure upstream and wait for, or carry, a fix;
- lower Kubernetes to 1.34, which leaves llm-d's documented range (1.35 to 1.37) and
  therefore needs a new owner decision.

## P0: Inference path

HAMi + vLLM + llm-d + Agentgateway: two vLLM replicas on one split GPU, routed by the
llm-d EPP behind Agentgateway.

## P0: Agent execution path

Harness + MCP + OpenSandbox + Kata Containers: the harness executes code in an
on-demand sandbox pod.

## P0: Context runtime

PowerContext + seekdb + the harness plugin: memory and session handoff.

## P1: Observability and experiments

Prometheus, Grafana dashboards and the three experiments in
[`../experiments/`](../experiments/).

## P1: Automation and reproducibility

Implement the `make` targets end to end (`provision` to `destroy`) for each profile,
with every version taken from `versions.yaml`.

## P2: kagent / platform

Add kagent as the optional agent control plane (`full` profile).
