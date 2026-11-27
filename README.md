# Agentic Infra Lab

A minimal, reproducible, modular reference implementation of Agentic AI infrastructure,
in the spirit of "Kubernetes The Hard Way", but for agentic infra.

> **Status: designed and checked on paper. Nothing is deployable yet, and real validation has not started.**
> This repository contains a concrete design ([`docs/design.md`](docs/design.md)), a
> compatibility matrix for the pinned versions ([`docs/compatibility.md`](docs/compatibility.md)),
> Helm values and manifests for every component, and `make virtual-test`, which renders and
> schema-checks them without a cluster. None of it has run on a GPU or on the cloud target.
> The only executed checks are a one-off feasibility probe of the Local option on a Mac
> Mini, in a throwaway VM ([`docs/deployment-options.md`](docs/deployment-options.md),
> section 9). There is no Terraform code, no install automation and no demo application;
> every other `make` target fails with "not implemented yet".

## Positioning

Agentic Infra Lab shows how the layers of an agentic AI stack fit together by composing
existing open-source projects on a deliberately small footprint:
**two cloud servers, one GPU, one Kubernetes cluster, one open model.**

It is **not** an enterprise agent platform, and it does not build a new infrastructure
product. It is a lab: small enough to read end to end, and meant to be created and
destroyed repeatedly.

### Two ways to run it

| | **Local** | **Cloud** |
| --- | --- | --- |
| For | Trying the stack without cloud spend | The reference deployment and the stage demo |
| Hardware | A Mac Mini (Apple M4, 16 GB), no NVIDIA GPU | Two Vultr servers, one L40S 48 GB |
| Small model | Runs natively on macOS | Two vLLM replicas sharing the GPU through HAMi |
| Image editing | An external API | A self-hosted open-weight model on the same GPU |
| Not available | HAMi and GPU sharing; inference routing runs against simulators | - |
| Sandbox runtime | gVisor, in OrbStack (default). Opt-in: Kata, which needs a Lima VM | gVisor (default). Opt-in: Kata on the bare-metal node |
| Profile | `local` | `minimal`, `full` |

What is real, simulated, substituted or absent in each, layer by layer, is in
[`docs/deployment-options.md`](docs/deployment-options.md).

## Design principles

- **One Layer, One Project**: each layer of the stack is filled by exactly one project.
  One exception, by the owner's decision: the runtime under the sandbox is selectable,
  with gVisor as the default and Kata as an opt-in.
- **Minimal Integration**: official integrations, standard protocols and Helm charts; no custom adapters.
- **Small Footprint**: one GPU, a single-replica control plane, no high availability.
- **Reproducibility First**: pinned versions, automated deploy and destroy.
- **Representative Workload**: one real agent task validates the whole stack. The task is
  the live photo-editing demo; its thin web application is the only code this lab writes.

## Stack

| Layer | Project | Notes |
| --- | --- | --- |
| Agent Harness | [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) | The agent loop, embedded through its SDK and running in the cluster with the demo application. Was planned as a terminal program on the developer's MacBook |
| Agent Control Plane | [kagent](https://github.com/kagent-dev/kagent) | Optional module, not on the harness's required path |
| AI & Agent Gateway | [Agentgateway](https://github.com/agentgateway/agentgateway) | Single gateway, single replica; calls the llm-d EPP |
| Context Runtime | [PowerContext](https://github.com/oceanbase/powercontext) | Single instance, accessed directly by the harness |
| Database | [seekdb](https://github.com/oceanbase/seekdb) / [OceanBase](https://github.com/oceanbase/oceanbase) | Embedded seekdb preferred |
| Sandbox Management | [OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) | Sandboxes created on demand |
| Sandbox runtime (selectable) | [gVisor](https://github.com/google/gvisor) (default), [Kata Containers](https://github.com/kata-containers/kata-containers) (opt-in), or runc | Only for sandbox pods. `SANDBOX_RUNTIME=gvisor\|kata\|runc`; decided by the owner on 2026-11-27 ([`docs/sandbox-options.md`](docs/sandbox-options.md)) |
| Inference Orchestration | [llm-d](https://github.com/llm-d/llm-d) | EPP and basic routing only |
| Inference Engine | [vLLM](https://github.com/vllm-project/vllm) | Two small replicas. Local: [llama.cpp](https://github.com/ggml-org/llama.cpp) on the Mac instead |
| GPU Management | [HAMi](https://github.com/Project-HAMi/HAMi) | One GPU, split between the two replicas, the image model and speech. Cloud only |
| Orchestration | [K3s](https://github.com/k3s-io/k3s) | Traefik disabled; kubeadm is the fallback if Kata or HAMi misbehave on K3s containerd |
| Metrics | [Prometheus](https://github.com/prometheus/prometheus) + [Grafana](https://github.com/grafana/grafana) | Short retention; single Grafana instance with preset dashboards |
| Cloud | [Vultr](https://www.vultr.com/) | Vultr VKE is not used because it cannot take bare-metal workers. Local: an [OrbStack](https://orbstack.dev) machine, or a [Lima](https://github.com/lima-vm/lima) VM for the Kata opt-in |

The demo adds an image-editing model and speech to text. In Cloud they are further
workloads of the Inference Engine layer (FLUX.2 [klein] 4B on vLLM-Omni, Whisper on vLLM)
with their own slices of the GPU; in Local they are an external API and the phone's own
dictation. See [`docs/demo.md`](docs/demo.md).

Pinned versions, with chart versions and image tags, live in [`versions.yaml`](versions.yaml).
The evidence that they fit together, and the list of what is still unknown, is in
[`docs/compatibility.md`](docs/compatibility.md).

**Out of scope for now:** Istio, Redis, Kafka, a separate vector database, Argo CD, KEDA,
distributed storage, and a full logging platform.

### Maturity caveat

The layers are not equally mature. The lower layers (Kubernetes, gVisor, Kata Containers, vLLM)
are mature. The upper layers (DeepSeek Harness, PowerContext) are evolving fast; they
were picked for ecosystem representativeness and integration convenience, not because
they are settled. Expect the upper layers to change more often than the lower ones.

## Architecture summary

An audience phone opens a web page served by a thin demo application in the cluster. The
application hands each request to the agent loop, which uses three paths:

- **Inference**: Harness → Agentgateway → llm-d EPP → vLLM replica → GPU slice (HAMi).
  Image editing and speech to text go through the same gateway.
- **Execution**: Harness → MCP → OpenSandbox → sandbox pod on the selected sandbox
  runtime (gVisor by default; Kata Containers as an opt-in).
- **Context**: Harness → PowerContext → seekdb.

This replaces the earlier arrangement, in which a person drove the harness from a
terminal on the developer's MacBook; the three paths inside the cluster are the same.
The agent loop is the DeepSeek Harness, run in the cluster through its SDK. How phones
reach the page is an open decision ([`docs/demo.md`](docs/demo.md)). The operator still reaches the cluster with `kubectl`,
using a kubeconfig fetched from the K3s server.

Prometheus scrapes the components and Grafana displays them. kagent is optional and
sits beside these paths, not on them. See [`docs/architecture.md`](docs/architecture.md)
for the overview and [`docs/design.md`](docs/design.md) for the concrete plan: which
server runs what, ports and protocols, install order, and the GPU memory budget.

### Model plan (planned, not measured)

| Item | Plan |
| --- | --- |
| Model | Qwen3-4B, BF16 |
| Replicas | 2 |
| GPU | 1x L40S 48 GB |
| HAMi quota | 11 GiB per replica |
| Also on the GPU | Image editing (FLUX.2 [klein] 4B) 18 GiB, speech (Whisper) 3 GiB; 43 GiB in total |
| Context length | 8192 |
| Concurrent agents | 2-4 |
| Tensor parallelism | 1 |
| Tool-call parser | Hermes |

These are design targets. None of them has been measured. The GPU split is the owner's
decision of 2026-11-27 and a paper budget: on paper an 11 GiB replica has little room for
an 8192-token context. The owner decided to keep 8192 and test it on real hardware; it
is lowered only if a replica fails to start
([`docs/design.md`](docs/design.md), section 6 and risk R14).

## Profiles

| Profile | Option | Hardware | Contents |
| --- | --- | --- | --- |
| `local` | Local | Mac Mini, no NVIDIA GPU | One K3s node in a VM; native small model and external image API behind Agentgateway; llm-d against simulators; no HAMi |
| `minimal` (default) | Cloud | CPU + 1 GPU | The default |
| `full` | Cloud | CPU + 1 GPU | `minimal` plus kagent and all experiments |
| `external-api` | - | CPU only, no GPU | The stack without local inference; the model is an external API |

See [`profiles/`](profiles/).

## Planned command interface

```sh
make help                      # list targets (default)
make virtual-test              # offline compatibility check; works today
make provision PROFILE=minimal # create the Vultr servers (PROFILE=local: the VM on the Mac)
make bootstrap                 # install Kubernetes, the sandbox runtime and HAMi
make deploy                    # deploy the components of the profile
make verify                    # check that every layer is healthy
make demo                      # run the live photo-editing demo
make benchmark                 # run the experiments and collect metrics
make destroy                   # tear everything down
```

`PROFILE` defaults to `minimal`. `SANDBOX_RUNTIME=kata|gvisor|runc` selects the runtime
of sandbox pods; the default is `gvisor`, and `kata` is an opt-in that needs KVM on the node. Today `make help` and `make virtual-test` work; every
other target prints that it is not implemented yet and exits non-zero.

### The virtual test

`make virtual-test` needs `helm`, `python3` with PyYAML and network access, but no
cluster and no credentials. For each profile it fetches every pinned chart, checks its
`kubeVersion` constraint against the pinned Kubernetes version, renders it with the
values files in this repository, validates the result against Kubernetes and CRD
schemas, checks that custom resources match the CRD versions installed before them, and
checks that the referenced image tags exist. It prints a pass/fail/skip table and exits
non-zero on any failure. It runs on every pull request. Every profile is checked
once per sandbox runtime. For the `local` profile it also checks that every image exists
for `linux/arm64`.

It is a paper check. It cannot show that the GPU, the NVIDIA driver, gVisor, KVM or Kata work,
that anything schedules or routes at runtime, or how anything performs. It also sees
nothing that runs outside the cluster, such as the Local option's native model server or
an external API.

## Demo task and experiments

The representative workload is a live, interactive demo: an audience member scans a QR
code, photographs the venue on their phone, says or types an instruction ("make everyone
fly"), and the edited image appears on a big screen beside a live view of the
infrastructure. An agent plans the edit with the small model, runs image-processing code
in a sandbox, calls the image model, and remembers the session so that "more dramatic"
continues from the last image. Design: [`docs/demo.md`](docs/demo.md).

It replaces the earlier workload, an agent that built a Kubernetes GPU workload config
checker from a terminal in five steps (inference, execution in a sandbox via MCP, memory,
session handoff, concurrency). The same five capabilities are exercised by the new one.

Three experiments are planned (see [`experiments/`](experiments/)):

1. GPU Sharing & Inference Routing
2. Secure Agent Execution
3. Context Continuity

## Repository layout

```text
LICENSE           Apache License 2.0
Makefile          Command interface (virtual-test works; the rest are stubs)
versions.yaml     Pinned upstream versions, chart versions and image tags
hack/             The virtual test
infra/            Terraform for Vultr, Kubernetes bootstrap
components/       One directory per in-cluster component: values files and manifests
harness/          Agent harness configuration (runs in the cluster through its SDK, see docs/demo.md)
profiles/         local, minimal, full, external-api: ordered install steps per profile
experiments/      The three experiments
dashboards/       Grafana dashboards
docs/             Architecture, design, deployment options, sandbox options, demo, compatibility
                  matrix, roadmap
```

## Status

| Area | Status |
| --- | --- |
| Repository layout, docs, command interface | Scaffolded |
| Design | Written: [`docs/design.md`](docs/design.md) (Cloud), [`docs/deployment-options.md`](docs/deployment-options.md) (Local and Cloud side by side), [`docs/demo.md`](docs/demo.md) (the demo). Plans, with open decisions for the owner |
| Version pins | Resolved to chart versions and image tags. Compatibility checked on paper: [`docs/compatibility.md`](docs/compatibility.md) (182 claims: 80 verified by source, 20 by dry-run, 26 by a one-off local probe, 29 inferred, 27 unknown) |
| Component values, manifests, profile definitions | Written; rendered and schema-checked by `make virtual-test`; unvalidated on the cloud target |
| Local option | Feasibility probed on a Mac Mini in throwaway VMs: the whole stack once under Lima with Kata, the sandbox path once under OrbStack with gVisor (now the default). PowerContext not tried; not validated as a whole |
| Real validation (servers, GPU, a running cloud cluster) | Not started |
| Infrastructure automation (`provision` to `destroy`), harness configuration | Planned |
| Demo application, experiments, dashboards | Planned |

The phases are described in [`docs/roadmap.md`](docs/roadmap.md).

## License

Licensed under the [Apache License, Version 2.0](LICENSE).

The upstream projects this lab composes are distributed under their own licenses.
