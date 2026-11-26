# Agentic Infra Lab

A minimal, reproducible, modular reference implementation of Agentic AI infrastructure,
in the spirit of "Kubernetes The Hard Way", but for agentic infra.

> **Status: early scaffold. Nothing is deployable yet.**
> This repository currently contains the directory layout, the planned command
> interface and documentation. There are no manifests, Helm values or Terraform
> code, and every `make` target except `help` fails with "not implemented yet".

## Positioning

Agentic Infra Lab shows how the layers of an agentic AI stack fit together by composing
existing open-source projects on a deliberately small footprint:
**two cloud servers, one GPU, one Kubernetes cluster, one open model.**

It is **not** an enterprise agent platform, and it does not build a new infrastructure
product. It is a lab: small enough to read end to end, and meant to be created and
destroyed repeatedly.

## Design principles

- **One Layer, One Project**: each layer of the stack is filled by exactly one project.
- **Minimal Integration**: official integrations, standard protocols and Helm charts; no custom adapters.
- **Small Footprint**: one GPU, a single-replica control plane, no high availability.
- **Reproducibility First**: pinned versions, automated deploy and destroy.
- **Representative Workload**: one real agent task validates the whole stack.

## Stack

| Layer | Project | Notes |
| --- | --- | --- |
| Agent Harness | [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) | Runs on the developer's MacBook |
| Agent Control Plane | [kagent](https://github.com/kagent-dev/kagent) | Optional module, not on the harness's required path |
| AI & Agent Gateway | [Agentgateway](https://github.com/agentgateway/agentgateway) | Single gateway, single replica; calls the llm-d EPP |
| Context Runtime | [PowerContext](https://github.com/oceanbase/powercontext) | Single instance, accessed directly by the harness |
| Database | [seekdb](https://github.com/oceanbase/seekdb) / [OceanBase](https://github.com/oceanbase/oceanbase) | Embedded seekdb preferred |
| Sandbox Management | [OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) | Sandboxes created on demand |
| Container Runtime | [Kata Containers](https://github.com/kata-containers/kata-containers) | Only for sandbox pods |
| Inference Orchestration | [llm-d](https://github.com/llm-d/llm-d) | EPP and basic routing only |
| Inference Engine | [vLLM](https://github.com/vllm-project/vllm) | Two small replicas |
| GPU Management | [HAMi](https://github.com/Project-HAMi/HAMi) | One GPU, split between the replicas |
| Orchestration | [K3s](https://github.com/k3s-io/k3s) | Traefik disabled; kubeadm is the fallback if Kata or HAMi misbehave on K3s containerd |
| Metrics | [Prometheus](https://github.com/prometheus/prometheus) + [Grafana](https://github.com/grafana/grafana) | Short retention; single Grafana instance with preset dashboards |
| Cloud | [Vultr](https://www.vultr.com/) | Vultr VKE is not used because it cannot take bare-metal workers |

Pinned versions live in [`versions.yaml`](versions.yaml).

**Out of scope for now:** Istio, Redis, Kafka, a separate vector database, Argo CD, KEDA,
distributed storage, and a full logging platform.

### Maturity caveat

The layers are not equally mature. The lower layers (Kubernetes, Kata Containers, vLLM)
are mature. The upper layers (DeepSeek Harness, PowerContext) are evolving fast; they
were picked for ecosystem representativeness and integration convenience, not because
they are settled. Expect the upper layers to change more often than the lower ones.

## Architecture summary

The harness runs on the developer's MacBook. The MacBook reaches the cluster with
`kubectl`, using a kubeconfig fetched from the K3s server; the `minimal` profile has no
public LoadBalancer or ingress. The harness uses three paths:

- **Inference**: Harness → Agentgateway → llm-d EPP → vLLM replica → GPU slice (HAMi).
- **Execution**: Harness → MCP → OpenSandbox → sandbox pod on Kata Containers.
- **Context**: Harness → PowerContext → seekdb.

Prometheus scrapes the components and Grafana displays them. kagent is optional and
sits beside these paths, not on them. See [`docs/architecture.md`](docs/architecture.md).

### Model plan (planned, not measured)

| Item | Plan |
| --- | --- |
| Model | Qwen3-4B, BF16 |
| Replicas | 2 |
| GPU | 1x L40S 48 GB |
| HAMi quota | 20 GiB per replica |
| Context length | 8192 |
| Concurrent agents | 2-4 |
| Tensor parallelism | 1 |
| Tool-call parser | Hermes |

These are design targets. None of them has been measured.

## Profiles

| Profile | Hardware | Contents |
| --- | --- | --- |
| `external-api` | CPU only, no GPU | The stack without local inference; the model is an external API |
| `minimal` (default) | CPU + 1 GPU | The default meetup demo |
| `full` | CPU + 1 GPU | `minimal` plus kagent and all experiments |

See [`profiles/`](profiles/).

## Planned command interface

```sh
make help                      # list targets (default)
make provision PROFILE=minimal # create the Vultr servers
make bootstrap                 # install Kubernetes, Kata Containers and HAMi
make deploy                    # deploy the components of the profile
make verify                    # check that every layer is healthy
make demo                      # run the representative agent task
make benchmark                 # run the experiments and collect metrics
make destroy                   # tear everything down
```

`PROFILE` defaults to `minimal`. Today only `make help` works; every other target
prints that it is not implemented yet and exits non-zero.

## Demo task and experiments

The representative workload is an agent that builds a Kubernetes GPU workload config
checker in five steps: inference, execution in a sandbox via MCP, memory, session
handoff, and concurrency.

Three experiments are planned (see [`experiments/`](experiments/)):

1. GPU Sharing & Inference Routing
2. Secure Agent Execution
3. Context Continuity

## Repository layout

```text
LICENSE           Apache License 2.0
Makefile          Command interface (stubs)
versions.yaml     Pinned upstream versions
infra/            Terraform for Vultr, Kubernetes bootstrap
components/       One directory per in-cluster component
harness/          Agent harness configuration (runs on the MacBook)
profiles/         external-api, minimal, full
experiments/      The three experiments
dashboards/       Grafana dashboards
docs/             Architecture and roadmap
```

## Status

| Area | Status |
| --- | --- |
| Repository layout, docs, command interface | Scaffolded |
| Version pins | Latest upstream release tags recorded (DeepSeek Harness is a pre-release); compatibility untested |
| Infrastructure, components, harness, profiles | Planned |
| Demo, experiments, dashboards | Planned |

The phases are described in [`docs/roadmap.md`](docs/roadmap.md).

## License

Licensed under the [Apache License, Version 2.0](LICENSE).

The upstream projects this lab composes are distributed under their own licenses.
