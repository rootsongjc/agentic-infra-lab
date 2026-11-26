# Architecture

Status: planned design. Nothing described here is deployed yet.

## Topology

- **Developer MacBook**: runs the agent harness (DeepSeek Harness).
- **Two Vultr servers** forming one Kubernetes cluster, with one GPU (1x L40S 48 GB)
  between them. K3s with Traefik disabled is preferred; kubeadm is the fallback if
  Kata Containers or HAMi misbehave on K3s containerd. Vultr VKE is not used because
  it cannot take bare-metal workers.

The control plane is a single replica and there is no high availability. Server plans
and which workloads land on which server are not decided yet.

## Layers

| Layer | Project | Role in the lab |
| --- | --- | --- |
| Agent Harness | DeepSeek Harness | Drives the agent task from the MacBook |
| Agent Control Plane | kagent | Optional module (`full` profile); not on the harness's required path |
| AI & Agent Gateway | Agentgateway | Single entry point for model traffic; calls the llm-d EPP |
| Context Runtime | PowerContext | Memory and session context; the harness talks to it directly |
| Database | seekdb (embedded, preferred) or OceanBase | Storage behind PowerContext |
| Sandbox Management | OpenSandbox | Creates sandboxes on demand |
| Container Runtime | Kata Containers | Isolation for sandbox pods only |
| Inference Orchestration | llm-d | EPP and basic routing only |
| Inference Engine | vLLM | Two small replicas of one model |
| GPU Management | HAMi | Splits the single GPU between the vLLM replicas |
| Orchestration | Kubernetes (K3s) | Runs everything in the cluster |
| Metrics | Prometheus + Grafana | Short retention; preset dashboards |
| Cloud | Vultr | Servers |

## Request paths

### Inference

```text
Harness -> Agentgateway -> llm-d EPP -> vLLM replica -> GPU slice (HAMi)
```

The harness sends model requests to Agentgateway. Agentgateway asks the llm-d endpoint
picker (EPP) which vLLM replica should serve the request and forwards it there. Both
replicas share one physical GPU through HAMi quotas.

In the `external-api` profile there is no GPU, vLLM, llm-d or HAMi; the model is an
external API.

### Execution

```text
Harness -> MCP -> OpenSandbox -> sandbox pod (Kata Containers)
```

The harness runs code through MCP tools backed by OpenSandbox. OpenSandbox creates a
sandbox pod on demand, and the pod runs under the Kata Containers runtime. Other pods
use the default runtime.

### Context

```text
Harness -> PowerContext -> seekdb
```

The harness uses a PowerContext plugin to store and retrieve memory and session state.
This path does not go through the gateway.

### Observability

Prometheus scrapes the components with short retention; a single Grafana instance
shows preset dashboards from [`../dashboards/`](../dashboards/).

### Optional: kagent

kagent is deployed only in the `full` profile. It sits beside the paths above; the
harness does not depend on it.

## Out of scope for now

Istio, Redis, Kafka, a separate vector database, Argo CD, KEDA, distributed storage,
and a full logging platform.

## Open design questions

- Whether MCP traffic to OpenSandbox goes through Agentgateway or directly.
- How the MacBook reaches the cluster endpoints (public address, VPN or tunnel).
- Which server hosts the Kata sandbox pods (Kata needs KVM).
