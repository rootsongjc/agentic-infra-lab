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

### Access from the MacBook

The MacBook reaches the cluster with `kubectl`. The kubeconfig is fetched from the K3s
server (K3s writes it to `/etc/rancher/k3s/k3s.yaml`) and pointed at the server's
address. All management goes through the Kubernetes API. The `minimal` profile has no
public LoadBalancer and no ingress.

> **Assumption, not a confirmed decision.** The harness has to reach three in-cluster
> services: Agentgateway, PowerContext and the OpenSandbox API. The owner has confirmed
> `kubectl` access only. From that we assume `kubectl port-forward` to each Service as
> the default path, so that the harness talks to `localhost` ports on the MacBook. This
> has not been confirmed or tested, including whether port-forward holds up for
> long-lived streaming responses and concurrent agents.

In the request paths below, every hop from the harness into the cluster goes through
such a port-forward under this assumption.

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

- Whether MCP traffic to OpenSandbox transits Agentgateway or goes directly.
- Server plans, and which node hosts the Kata sandbox pods (Kata needs KVM).
- Whether `kubectl port-forward` is the path from the harness to in-cluster services
  (assumed above, not confirmed), and how the Kubernetes API port is made reachable
  from the MacBook.
