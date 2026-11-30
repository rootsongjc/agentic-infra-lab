---
title: Logo 与商标
source_hash: 7369d02a13b141ce
---

本文档的图里使用了实验环境所组合的各开源项目的 logo，方便读者一眼认出它们。本页记录这个目录里每个文件的来源，以及使用它所依据的条款。**这些 logo 是各自所有者的商标，在这里只用来指代相应的项目；本实验环境与它们没有隶属关系，也没有得到它们的赞助或认可。** 本仓库的 Apache-2.0 许可证不涵盖这些 logo。

每个文件都是 2026-11-30 从项目自己的来源下载的，原样使用：没有重画，没有改色，只做等比例缩放，周围留有空白。其中两个缩小了尺寸，表里有说明。图里嵌入的是这些文件的副本；图的源文件在 [`../diagrams/`](../diagrams/)，导出方式见 [`website/README.md`](../../../website/README.md) 的“Diagrams”一节。

## 使用中的 logo

| 文件 | 项目 | 来源 | 条款 |
| --- | --- | --- | --- |
| `kubernetes.svg` | Kubernetes | [cncf/artwork](https://github.com/cncf/artwork)，提交 `9f45c29`，`projects/kubernetes/icon/color/` | Linux Foundation 的[商标使用](https://www.linuxfoundation.org/trademark-usage)准则；artwork 仓库的 `LICENSE.md` 对其中全部内容都这样规定 |
| `k3s.svg` | K3s | cncf/artwork，提交 `9f45c29`，`projects/k3s/icon/color/` | 同上 |
| `hami.svg` | HAMi | cncf/artwork，提交 `9f45c29`，`projects/hami/icon/color/` | 同上 |
| `kagent.svg` | kagent | cncf/artwork，提交 `9f45c29`，`projects/kagent/icon/color/` | 同上 |
| `jaeger.svg` | Jaeger | cncf/artwork，提交 `9f45c29`，`projects/jaeger/icon/color/` | 同上 |
| `prometheus.svg` | Prometheus | cncf/artwork，提交 `9f45c29`，`projects/prometheus/icon/color/` | 同上 |
| `llm-d.svg` | llm-d | cncf/artwork，提交 `9f45c29`，`projects/llm-d/icon/color/` | 同上 |
| `agentgateway.svg` | Agentgateway | [agentgateway/agentgateway](https://github.com/agentgateway/agentgateway)，提交 `134cbf0`，`ui/public/agw-mark-color.svg` | Linux Foundation 的项目（见其 README）：适用 Linux Foundation 的商标使用准则。仓库为 Apache-2.0 |
| `opensandbox.svg` | OpenSandbox | [opensandbox-group/OpenSandbox](https://github.com/opensandbox-group/OpenSandbox)，提交 `243d054`，`docs/public/images/logo.svg` | 仓库为 Apache-2.0，没有为 logo 另列条款；README 称它是 Agentic AI Foundation 的项目。仅用于指代该项目 |
| `gvisor.svg` | gVisor | [gvisor/gvisor](https://github.com/gvisor/gvisor)，提交 `8b03a99`，`website/assets/logos/logo_solo_on_white.svg` | 仓库为 Apache-2.0，没有为 logo 另列条款。仅用于指代该项目 |
| `kata-containers.svg` | Kata Containers | 项目自己的 README 展示的 logo（`kata-1.svg`，由 OpenInfra Foundation 的图片存储提供；[kata-containers/kata-containers](https://github.com/kata-containers/kata-containers)，提交 `712ea6f`） | OpenInfra Foundation 的[商标政策](https://openinfra.org/legal/trademark-policy)：只用来指代项目、不突出显示、不暗示认可的使用（“nominative fair use”）不需要许可。横版 logo 是唯一不带吉祥物的形式；官方没有发布只有图标的形式 |
| `vllm.svg` | vLLM | [vllm-project/media-kit](https://github.com/vllm-project/media-kit)，提交 `79b2ea5`，`vLLM-Logo.svg`，即项目 README 指向的素材包 | 素材包的使用准则：留出空白，不修改、不变形 |
| `powercontext.png` | PowerContext | [oceanbase/powercontext](https://github.com/oceanbase/powercontext)，提交 `a9ac8d0`，`desktop/src-tauri/icons/brand.png` | 仓库为 Apache-2.0，没有为 logo 另列条款。仅用于指代该项目 |
| `deepseek-harness.svg` | DeepSeek Harness | [deepseek-ai/deepseek-harness](https://github.com/deepseek-ai/deepseek-harness)，提交 `841f76d`，`apps/web/public/favicon.svg` | 仓库为 MIT，没有为 logo 另列条款。仅用于指代该项目 |
| `agent-substrate.png` | Agent Substrate | [agent-substrate/substrate](https://github.com/agent-substrate/substrate)，提交 `081ef6d`，`logo/ate-logo.png`，从 2508 像素缩小到 160 像素 | “Licensed under a choice of either Apache-2.0 or CC-BY-4.0”（`logo/LICENSE`）。由 Nan Hockin 设计并捐赠给该项目 |
| `azure.svg` | Microsoft Azure | Microsoft 的 [Azure architecture icons](https://learn.microsoft.com/en-us/azure/architecture/icons/)，V25 版，`Icons/other/10018-icon-service-Azure-A.svg` | 该页面上的图标条款：“Microsoft permits the use of these icons in architectural diagrams, training materials, or documentation.” 没有裁剪、翻转、旋转或变形 |

**其中四个 logo 的所有者没有为它们发布任何条款：gVisor、OpenSandbox、PowerContext 和 DeepSeek Harness。** 负责人在 2026-11-30 决定：保留它们，和其他 logo 一样只用来指代相应的项目。只要商标所有者提出要求，就把相应的 logo 换成带文字的普通方框。

## 改用带文字的普通方框

| 项目或厂商 | 原因 |
| --- | --- |
| Grafana | Grafana Labs 的[商标政策](https://grafana.com/trademark-policy/)规定，未经书面许可不得把它的标识用在任何网站上 |
| llama.cpp | 它的仓库里没有项目 logo |
| OrbStack | 它的条款保留商标的全部权利，没有授予 logo 的使用权 |
| Vultr | 它的品牌素材页面无法读取（返回 403），因此不清楚其条款 |
| 阿里云（百炼） | 没有找到允许这种用法的条款 |
| vLLM-Omni、seekdb、runc、Whisper、Qwen、FLUX.2 | 不需要它们自己的 logo：它们以文字形式出现在承载它们的项目旁边 |

OceanBase 的字标（seekdb 仓库里唯一的 logo）看过但没有使用：这一层用 PowerContext 自己的标识代表。

## 新增或替换 logo

从项目自己的仓库、CNCF artwork 仓库或它的品牌页面获取，不要用搜索结果或图标合集里的；阅读条款；在上面的表里加一行；文件保持小巧（有 SVG 就用 SVG）。没有可用的官方 logo，或者条款不允许这种用法时，画一个带文字的方框，并在第二张表里加一行。
