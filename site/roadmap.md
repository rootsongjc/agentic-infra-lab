# Roadmap

The phases are ordered by priority, not by date. No date is promised for any of them.

![The roadmap in three columns: what runs today in the Local option, what comes next, and what comes later](../docs/assets/diagrams/roadmap-public.svg)

*The roadmap at a glance. Solid: runs today. Dashed: not started.*

## Where it stands

| Area | Status |
| --- | --- |
| Design of the stack, of the two options and of the demo | Written |
| Pinned versions | Checked offline by `make virtual-test`: every chart and manifest renders and validates. That is a check on paper. It says nothing about a GPU, KVM or behaviour at run time |
| Local option | Runs on one Mac, from `make provision` to `make verify`, without PowerContext |
| Demo application | Act 1 and Act 3 run in Local. Act 2 and memory are not built |
| Cloud option | Not started. No server, no GPU, no running cloud cluster |
| Experiments, Grafana dashboards | Planned |

## What comes next

First, the things everything else waits for:

- **Local, complete.** Build PowerContext for arm64, which has not been tried, so that
  the agent has memory and the demo can end as designed.
- **The demo.** Act 2, in which the audience uploads its own photos.
- **Cloud, from the bottom up.** The two servers, K3s, gVisor and HAMi. Then the
  inference path: vLLM replicas on GPU slices, llm-d choosing between them, the image
  model on the same GPU. Then the execution and context paths on that cluster.
- **Early checks on real hardware.** One of them: whether a model replica starts in an
  11 GiB slice of the GPU with an 8192-token context. On paper it is tight.

Then:

- **Observability and experiments.** Dashboards, and three experiments: GPU sharing and
  inference routing, secure agent execution (runc, gVisor and Kata compared), and
  context continuity.
- **Automation for Cloud.** `provision` to `destroy` for every profile, as Local has
  today.

Last:

- **kagent**, the optional agent control plane, with Agent Substrate.

## What will not change

One layer, one project. Official charts and standard protocols, no adapters. One GPU and
no high availability. Pinned versions, and a stack that can be created and destroyed
with a command.

Next: [short answers to common questions](faq.md).
