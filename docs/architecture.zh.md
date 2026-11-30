---
title: 架构
source_hash: 202b50096f4b3fd4
---

状态：计划中的设计。这里描述的内容都还没有部署。本页是概览；具体方案（哪台服务器跑什么、版本、端口、安装顺序）在[`design.md`](design.md)，已固定版本的依据在 [`compatibility.md`](compatibility.md)。

**负责人在 2026-11-27 的决定改变了几件事**。本概览保留早先的形态作为记录，并标出改动：

- 现在有**两种部署方案**：Cloud（本文描述的就是它）和 Local。Local 运行在负责人的 Mac Mini 上，没有 NVIDIA GPU。见 [`deployment-options.md`](deployment-options.md)。
- **演示是一个现场照片编辑 Web 应用**，不再是从终端驱动的编码 agent。请求从观众的手机发起，而不是从 MacBook。见 [`demo.md`](demo.md)。早先的演示是被取代，而不是被删除：下面的请求路径仍然描述了集群内部发生的事。
- **演示现在是一场三幕的演示**（合影、观众接管、护栏）。随之而来的变化有：**agent 的每一次工具调用都经过 Agentgateway**，本文末尾那个未决问题就此了结；舞台摄像头成为第三个工具；**分布式链路追踪（Jaeger）是一个新组件**，Local 方案可以把它关掉。见 [`demo.md`](demo.md) 和 [`design.md`](design.md) 第 10 节。

## 拓扑

- **开发者的 MacBook**：在早先的设计里运行 agent harness（DeepSeek Harness）。按负责人 2026-11-27 的决定，harness 运行在集群里，通过 SDK 嵌入演示应用（[`demo.md`](demo.md) 第 2 节）；MacBook 仍然是操作者的机器。
- **两台 Vultr 服务器**组成一个 Kubernetes 集群，两台之间共有一块 GPU（1x L40S 48 GB）。首选关闭 Traefik 的 K3s；如果 Kata Containers 或 HAMi 在 K3s 的 containerd 上有问题，退回 kubeadm。不用 Vultr VKE，因为它不能接入裸金属 worker。

控制面是单副本，不做高可用。建议的分工（一台裸金属服务器跑控制面和沙箱，一台 Cloud GPU 实例跑推理）在[`design.md`](design.md) 里；具体选哪个规格仍由负责人决定。默认的沙箱运行时 gVisor 不需要裸金属；但可选的 Kata 需要 KVM，所以负责人决定在实验 2 跑完之前 `cp-0` 仍用裸金属，之后再重新考虑。

## 各层

| 层 | 项目 | 在本实验环境中的角色 |
| --- | --- | --- |
| Agent Harness | DeepSeek Harness | agent 循环。通过 SDK 嵌入，作为演示应用 Pod 的一部分运行在集群里。此前是 MacBook 上的终端程序 |
| Agent 控制面 | kagent | 可选模块（`full` profile）；不在 harness 的必经路径上。它依赖 Agent Substrate，`full` 把后者作为依赖装上，除此之外没有别的东西用它 |
| AI 与 Agent 网关 | Agentgateway | 模型流量的唯一入口，调用 llm-d EPP；**也是 agent 工具调用（MCP）的唯一入口**，用一个静态密钥做认证，并逐个工具做授权；在它自己的一个监听器上对外发布演示应用，并对其限流 |
| 上下文运行时 | PowerContext | 记忆和会话上下文；harness 直接和它通信 |
| 数据库 | seekdb（嵌入式，首选）或 OceanBase | PowerContext 背后的存储 |
| 沙箱管理 | OpenSandbox | 按需创建沙箱 |
| 沙箱运行时（可选择） | gVisor（默认）、Kata Containers（可选）或 runc | 只为沙箱 Pod 提供隔离。2026-11-27 决定；见 [`sandbox-options.md`](sandbox-options.md) |
| 推理编排 | llm-d | 只用 EPP 和基本路由 |
| 推理引擎 | vLLM | 同一个模型的两个小副本。为了演示，还有 vLLM 上的 Whisper 和 vLLM-Omni 上的一个图像模型。Local 方案改用 Mac 上的 llama.cpp |
| GPU 管理 | HAMi | 切分唯一的一块 GPU：两个 vLLM 副本各 11 GiB，图像模型 18 GiB，语音 3 GiB（纸面预算）。仅 Cloud |
| 编排 | Kubernetes（K3s） | 运行集群里的一切 |
| 指标 | Prometheus + Grafana | 保留期短；预置仪表盘 |
| 链路追踪 | Jaeger | 随三幕演示新增。一个 Pod，trace 存在内存里；直接接收 OTLP，不用 collector。Local 方案默认关闭 |
| 云 | Vultr | 服务器。Local 方案：Mac Mini 上的一台 OrbStack 虚拟机（选用 Kata 时用 Lima 虚拟机） |

有两小块不是上游项目：很薄的演示应用（手机页面、大屏页面、队列），以及三幕演示带来的摄像头工具（一个 MCP 工具，取一帧画面）。设计里要写的新代码只有这两块。演示应用已有第一版（[`apps/demo`](../apps/demo/README.md)）；摄像头工具已在 2026-11-28 取消，没有写。见 [`demo.md`](demo.md) 第 6 节。加上 Jaeger，整套栈也比原来多了一个组件。

## 请求路径

![Cloud 设计的请求路径：手机、网关的三个监听器、演示应用与 harness、推理、执行、上下文，以及路径之外的组件](assets/diagrams/architecture-zh.svg)

*Cloud 方案设计中的请求路径；其中没有任何部分已经部署。agent 的每一次模型调用和工具调用都经过 Agentgateway；记忆不经过。*

### 演示的入口

观众的手机通过一个公开的 HTTPS 入口访问演示应用提供的网页，这个入口位于 Agentgateway 的公开监听器之前；模型流量和工具端点在另一个监听器上，不对外发布。从这里开始，应用驱动 agent 循环，agent 循环走下面的推理、执行和上下文三条路径。完整的时序和图见 [`demo.md`](demo.md) 第 3 节。

### 从 MacBook 访问

这现在是操作者的路径，也是早先那个演示的路径。

MacBook 用 `kubectl` 访问集群。kubeconfig 从 K3s server 取回（K3s 把它写在 `/etc/rancher/k3s/k3s.yaml`），并指向 server 的地址。所有管理操作都经过 Kubernetes API。`minimal` profile 没有公开的 LoadBalancer，也没有 ingress。

> **这是假设，不是已确认的决定**。harness 需要访问集群内的三个服务：Agentgateway、PowerContext 和 OpenSandbox API。负责人只确认了 `kubectl` 访问。据此我们假设默认路径是对每个 Service 做 `kubectl port-forward`，让 harness 访问 MacBook 上的 `localhost` 端口。这一点既没有确认，也没有测试过，包括 port-forward 能否撑住长时间的流式响应和并发的 agent。

在下面的请求路径里，按这个假设，从 harness 进入集群的每一跳都经过这样的 port-forward。

### 推理

```text
Harness -> Agentgateway -> llm-d EPP -> vLLM replica -> GPU slice (HAMi)
```

harness 把模型请求发给 Agentgateway。Agentgateway 询问 llm-d 的端点选择器（EPP）应该由哪个 vLLM 副本处理，然后把请求转发过去。两个副本通过 HAMi 配额共享一块物理 GPU，同在这块 GPU 上的还有图像编辑模型和语音转文字。

`external-api` profile 里没有 GPU、vLLM、llm-d 和 HAMi；模型是外部 API。`local` profile 里，模型是 Mac 上的一个原生进程，位于 Agentgateway 之后；llm-d EPP 则单独对接模拟器来演练。

演示多了两种模型调用，走的是同一个网关：语音转文字，以及图像编辑（`/v1/images/edits`）。

### 执行

```text
Harness -> Agentgateway (MCP) -> OpenSandbox MCP server -> OpenSandbox -> sandbox pod (selected sandbox runtime)
```

harness 通过一个由 OpenSandbox 支撑的 MCP 工具运行代码。按负责人 2026-11-27 的决定，它访问这个工具和图像编辑工具（以及设计里的舞台摄像头，已在 2026-11-28 取消，并在 2026-11-30 从网关的配置里删除）都经过 Agentgateway：一个端点，一个静态密钥，每个工具一条规则。此前是直连：`Harness -> MCP -> OpenSandbox`。OpenSandbox 按需创建沙箱 Pod，Pod 运行在所选的沙箱运行时上：默认 gVisor，可选 Kata Containers。沙箱 Pod 只有一条出路：Agentgateway 的 `egress` 监听器。沙箱把它当作 HTTP 代理，凡是没有路由放行的目的地，它一律拒绝（演示里一个都不放行）。这次拒绝是网关做出的决定，有状态码、计数器、日志行和 span。Kubernetes 的 `NetworkPolicy` 封住其余所有出口，并防止绕过代理（负责人 2026-11-27 的决定；此前只有 `NetworkPolicy`）。其他 Pod 使用默认运行时。

### 上下文

```text
Harness -> PowerContext -> seekdb
```

harness 用 PowerContext 插件存取记忆和会话状态。这条路径不经过网关。

### 可观测性

Prometheus 抓取各组件的指标，保留期短；单个 Grafana 实例展示 [`../dashboards/`](../dashboards/) 里的预置仪表盘。

Jaeger 接收来自 Agentgateway、llm-d EPP、vLLM 和 PowerContext 的 span。图像模型、OpenSandbox 和 harness 不产生 span。不过 harness 会原样发送交给它的静态请求头，所以演示应用为每个任务启动一个 harness 运行时，并带上该任务的 trace 上下文，网关就把这个任务的模型调用和工具调用放进同一条 trace（负责人 2026-11-27 的决定；已在本地验证；[`demo.md`](demo.md) 第 10 节）。在此之前，一个请求是按时间排在一起的好几条 trace。

### 可选：kagent

kagent 只在 `full` profile 里部署。它位于上述路径旁边；harness 不依赖它。kagent 1.0.1 在 Agent Substrate 上运行它的 agent，并且必须有它，所以 `full` profile 也会安装 Substrate，两者共用一个 PostgreSQL（[`design.md`](design.md) 第 3.10a 节）。Substrate 不在演示路径上：在每个 profile 里，演示的沙箱都由 OpenSandbox 管理。

## 目前不在范围内

Istio、Redis、Kafka、独立的向量数据库、Argo CD、KEDA、分布式存储，以及完整的日志平台。

## 未决的设计问题

完整的待定事项列表在 [`design.md`](design.md) 第 9 节。源自本文的有这些：

- 观众的手机如何访问演示（[`demo.md`](demo.md) 第 4 节）。
- 还有一项是测量，不是决定：固定版本的 harness SDK 能否和 PowerContext 插件一起工作；这个插件当初是针对另一个版本验收的（[`demo.md`](demo.md) 第 2 节）。agent 循环在哪里运行、固定哪个版本，已在 2026-11-27 决定。
- 不是决定，而是一项要尽早做的测量：11 GiB 的切片够不够一个带 8192 token 上下文的 LLM 副本使用。切分方式和保留 8192 已在 2026-11-27 决定（[`design.md`](design.md) 第 6 节和第 10 节）。
- 已在 2026-11-27 决定，不再是未决问题：MCP 流量经过 Agentgateway。
- 已在 2026-11-27 决定，不再是未决问题：链路追踪的后端是 Jaeger，Local 方案里默认关闭。
- 为了端到端的链路追踪，其他层是否要换项目（[`observability-options.md`](observability-options.md)）。
- 舞台摄像头如何连到 Cloud 集群（[`demo.md`](demo.md) 第 11 节）。
- 服务器规格。[`design.md`](design.md) 建议由裸金属节点承载 Kata 沙箱 Pod（为可选的 Kata 保留裸金属，实验 2 之后再重新考虑）；GPU 规格和区域未定，因为查询时 L40S 规格没有列为可用。
- `kubectl port-forward` 是否就是 harness 访问集群内服务的路径（上文是假设，未确认），以及如何让 MacBook 能访问到 Kubernetes API 端口。
