# Roadmap

Status: nothing below is done yet. Phases are ordered by priority, not by date.

## P0: Infrastructure compatibility

Prove that the base works together: Vultr servers, KVM, Kata Containers, Kubernetes
and HAMi. This phase decides between K3s and the kubeadm fallback.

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
