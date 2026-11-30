# Logos and trademarks

The diagrams of this documentation show the logos of the open-source projects the lab
composes, so that a reader recognises them. This page records where each file in this
directory came from and under which terms it is used. **The logos are trademarks of
their owners. They are used only to refer to the projects; this lab is not affiliated
with, sponsored by or endorsed by any of them.** The Apache-2.0 licence of this
repository does not cover them.

Every file was downloaded on 2026-11-30 from the project's own source and is used
unchanged: not redrawn, not recoloured, scaled only in proportion, with clear space
around it. Two were reduced in size, which the table says. The diagrams embed copies of
these files; the diagrams' sources are in [`../diagrams/`](../diagrams/) and how they
are exported is in [`website/README.md`](../../../website/README.md), "Diagrams".

## Logos in use

| File | Project | Source | Terms |
| --- | --- | --- | --- |
| `kubernetes.svg` | Kubernetes | [cncf/artwork](https://github.com/cncf/artwork) at `9f45c29`, `projects/kubernetes/icon/color/` | Linux Foundation [trademark usage](https://www.linuxfoundation.org/trademark-usage) guidelines, as the artwork repository's `LICENSE.md` states for all of it |
| `k3s.svg` | K3s | cncf/artwork at `9f45c29`, `projects/k3s/icon/color/` | The same |
| `hami.svg` | HAMi | cncf/artwork at `9f45c29`, `projects/hami/icon/color/` | The same |
| `kagent.svg` | kagent | cncf/artwork at `9f45c29`, `projects/kagent/icon/color/` | The same |
| `jaeger.svg` | Jaeger | cncf/artwork at `9f45c29`, `projects/jaeger/icon/color/` | The same |
| `prometheus.svg` | Prometheus | cncf/artwork at `9f45c29`, `projects/prometheus/icon/color/` | The same |
| `llm-d.svg` | llm-d | cncf/artwork at `9f45c29`, `projects/llm-d/icon/color/` | The same |
| `agentgateway.svg` | Agentgateway | [agentgateway/agentgateway](https://github.com/agentgateway/agentgateway) at `134cbf0`, `ui/public/agw-mark-color.svg` | A Linux Foundation project (its README): the Linux Foundation trademark usage guidelines. The repository is Apache-2.0 |
| `opensandbox.svg` | OpenSandbox | [opensandbox-group/OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) at `243d054`, `docs/public/images/logo.svg` | The repository is Apache-2.0 and names no terms for the logo; its README calls it a project of the Agentic AI Foundation. Used to refer to the project |
| `gvisor.svg` | gVisor | [gvisor/gvisor](https://github.com/gvisor/gvisor) at `8b03a99`, `website/assets/logos/logo_solo_on_white.svg` | The repository is Apache-2.0 and names no terms for the logo. Used to refer to the project |
| `kata-containers.svg` | Kata Containers | The logo the project's own README shows (`kata-1.svg`, served from the OpenInfra Foundation's image store; [kata-containers/kata-containers](https://github.com/kata-containers/kata-containers) at `712ea6f`) | OpenInfra Foundation [trademark policy](https://openinfra.org/legal/trademark-policy): use that only refers to the project, is not prominent and suggests no endorsement ("nominative fair use") needs no licence. The horizontal logo is the only form without the mascot; no icon-only form is published |
| `vllm.svg` | vLLM | [vllm-project/media-kit](https://github.com/vllm-project/media-kit) at `79b2ea5`, `vLLM-Logo.svg`, the kit the project's README points to | The kit's usage guidelines: keep clear space, do not modify or distort |
| `powercontext.png` | PowerContext | [oceanbase/powercontext](https://github.com/oceanbase/powercontext) at `a9ac8d0`, `desktop/src-tauri/icons/brand.png` | The repository is Apache-2.0 and names no terms for the logo. Used to refer to the project |
| `deepseek-harness.svg` | DeepSeek Harness | [deepseek-ai/deepseek-harness](https://github.com/deepseek-ai/deepseek-harness) at `841f76d`, `apps/web/public/favicon.svg` | The repository is MIT and names no terms for the logo. Used to refer to the project |
| `agent-substrate.png` | Agent Substrate | [agent-substrate/substrate](https://github.com/agent-substrate/substrate) at `081ef6d`, `logo/ate-logo.png`, reduced from 2508 to 160 pixels | "Licensed under a choice of either Apache-2.0 or CC-BY-4.0" (`logo/LICENSE`). Designed and donated to the project by Nan Hockin |
| `azure.svg` | Microsoft Azure | Microsoft's [Azure architecture icons](https://learn.microsoft.com/en-us/azure/architecture/icons/), set V25, `Icons/other/10018-icon-service-Azure-A.svg` | The icon terms on that page: "Microsoft permits the use of these icons in architectural diagrams, training materials, or documentation." Not cropped, flipped, rotated or distorted |

**Four of these logos have owners who publish no terms for them: gVisor, OpenSandbox,
PowerContext and DeepSeek Harness.** Decided by the owner on 2026-11-30: they stay, used
as the others are, only to refer to the projects. Each will be replaced by a plain
labelled box on request of the mark's owner.

## Drawn as a plain labelled box instead

| Project or vendor | Why |
| --- | --- |
| Grafana | Grafana Labs' [trademark policy](https://grafana.com/trademark-policy/) forbids its marks "in or on any website" without written permission |
| llama.cpp | Its repository holds no project logo |
| OrbStack | Its terms reserve all rights in its trademarks and grant no use of the logo |
| Vultr | Its brand-assets page could not be read (it answered 403), so its terms are not known |
| Alibaba Cloud (Model Studio) | No terms permitting this use were found |
| vLLM-Omni, seekdb, runc, Whisper, Qwen, FLUX.2 | No logo of their own was needed: they appear as text next to the project that carries them |

OceanBase's wordmark (the only logo in the seekdb repository) was looked at and not
used: PowerContext's own mark stands for that layer.

## To add or replace a logo

Take it from the project's own repository, the CNCF artwork repository or its brand
page, never from a search result or an icon collection; read the terms; add a row
above; keep the file small (SVG where offered). Where there is no usable official logo,
or the terms do not allow this use, draw a labelled box and add a row to the second
table.
