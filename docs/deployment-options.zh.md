---
title: 部署方案：Local 与 Cloud
source_hash: ae74fe0baa333f5d
---

状态：**设计，外加对 Local 方案的一次性可行性验证**。这里的内容都没有部署。Cloud 方案仍然是纸面上的计划（[`design.md`](design.md)）。对 Local 方案，大部分集群内的步骤和原生模型服务在负责人的 Mac Mini 上、在一台事后已删除的一次性虚拟机里跑过一次（第 9 节）。在一台机器上跑一次不算验证，其中的数字也都不是基准测试结果。从 2026-11-28 起，Local 方案由 `make provision` 到 `make verify` 拉起（[`local.md`](local.md)），演示应用的第一版在其中运行第一幕和第三幕（[`apps/demo`](../apps/demo/README.md)）；舞台摄像头工具已取消，会场照片从手机上传。下面的预算和估计值写于此前，没有按之后的情况更新。

方括号里的 ID，如 [K8] 或 [L6]，指向 [`compatibility.md`](compatibility.md) 里的行。下面每一条关于可行性的论断都有这样一行，附有依据和五种状态之一：Verified by source、Verified by dry-run、Verified by local probe、Inferred、Unknown。

本文讲的是这套栈运行在哪里。运行在它上面的，是 [`demo.md`](demo.md) 里的现场照片编辑演示，自 2026-11-27 起是一场三幕的演示。第二版演示给本文带来的变化：一个 Local 可以关闭的链路追踪组件（第 2、3、8 节），台上的摄像头（第 2 节），哪几幕在 Mac Mini 上跑、怎么跑（第 2 节），内存预算（第 3 节），以及第三次本地验证（第 9 节）。

## 1. 两种方案

![各部分运行在哪里：Local 是一台 Mac Mini，上面有 llama.cpp 和 OrbStack 虚拟机里的一个 K3s 节点；Cloud 是同一 VPC 中的两台 Vultr 服务器 cp-0 和 gpu-0](assets/diagrams/topology-zh.svg)

*Local 与 Cloud 并排对比。Local 是今天 `make provision` 到 `make deploy` 拉起来的样子；Cloud 是设计，尚未部署。*

已记录的负责人决定（2026-11-27，[`design.md`](design.md) 第 10 节）：

| | **Local** | **Cloud** |
| --- | --- | --- |
| 目的 | 低成本入门：不花云上费用就能试这套栈 | 参考部署，以及现场演示 |
| 硬件 | 负责人的 Mac Mini：Apple M4，10 核，16 GB 内存，macOS 27.2。没有 NVIDIA GPU | Vultr：一台裸金属服务器和一台 Cloud GPU 实例（1x L40S 48 GB），同 `design.md` |
| Kubernetes | 1.37，Linux 虚拟机（OrbStack）里的单节点 K3s | 1.37，两个 K3s 节点 |
| 小模型 | 在 macOS 上原生运行（Metal），在集群之外 | GPU 上的两个 vLLM 副本 |
| 图像编辑 | 外部 API | 同一块 GPU 上自托管的开放权重模型（占 18 GiB） |
| Profile | `local`（新增） | `minimal`、`full`（已有） |

已有的 `external-api` profile（云上，只有 CPU）没有变。它不属于这两种方案；见第 8 节。

## 2. 逐层对比

- **真实**：和 Cloud 相同的项目和版本，做它本来的工作。
- **替换**：工作是真做的，但由别的东西来做。
- **模拟**：组件由合成的输入驱动，或者产生合成的输出。
- **没有**：不存在，也不展示。

| 层 | Cloud | Local | Local 一句话 |
| --- | --- | --- | --- |
| 硬件与 hypervisor | Vultr 裸金属 + GPU 虚拟机 | Mac Mini；一台 OrbStack 虚拟机（选用 Kata 时用带嵌套 KVM 的 Lima 虚拟机） | **替换** |
| 编排 | K3s v1.37.2+k3s1，两个节点 | 同一个 K3s 版本，一个 arm64 节点 [K5] | **真实** |
| 沙箱运行时（默认 gVisor；可选 Kata；第 4 节） | `cp-0` 上的 gVisor `release-20261123.1`：对 x86_64 是推断，没有跑过 [M11] | 同一个 gVisor 版本，在 OrbStack 里 [M3]。可选 Kata：和 Cloud 相同的 Kata 版本，在 Lima 下，带两处配置覆盖 [K7, K8] | **真实**，两种方案用同一个运行时 |
| 沙箱管理 | OpenSandbox 1.2.1 | 相同 [K10] | **真实** |
| AI 与 agent 网关 | Agentgateway v1.7.0 | 相同；它的模型后端在集群之外 [K12] | **真实** |
| 推理编排 | llm-d v1.0.0 EPP，在两个 vLLM 副本之间选择 | 同一个 EPP，在两个模拟器之间选择 [K13] | **路由真实，后端模拟** |
| 推理引擎 | GPU 上的 vLLM v0.31.0 | 基于 Metal 的 llama.cpp，一个 macOS 原生进程 [K16]；另有 `llm-d-inference-sim` Pod 用于路由路径 | **替换**（token 是真的，引擎不同，权重是量化的）和**模拟**（路由路径） |
| GPU 管理 | HAMi 2.11.0，把一块 L40S 切成四份（2 x 11、18、3 GiB） | 没有 [K23] | **没有** |
| 图像编辑模型 | vLLM-Omni 上的 FLUX.2 [klein] 4B，在 18 GiB 的切片里（第 7 节） | Agentgateway 之后的外部 API | **替换** |
| 语音转文字 | vLLM 上的 Whisper，在 3 GiB 的切片里 | 默认是输入或听写的文字；可选原生或外部的 STT（第 6 节） | **替换** |
| 上下文运行时与数据库 | PowerContext 1.6.0 + 嵌入式 seekdb | 同一份清单；arm64 镜像的构建没有试过 [K20] | **真实，未验证** |
| 指标 | kube-prometheus-stack 93.11.1 | 同一个 chart，裁剪过（第 3 节） | **真实，裁剪过** |
| 链路追踪（新增） | Jaeger v2.23.0，始终开启；span 来自 Agentgateway、llm-d EPP、vLLM 和 PowerContext | 同一个 Jaeger，存储更小 [N27]；span 只来自 Agentgateway 和 PowerContext。**默认关闭**；`TRACING=on` 加上它 | **真实，可选，默认关闭** |
| 工具调用（MCP） | 经 Agentgateway：密钥、逐工具规则、三个工具 | 相同 [N6, N8, N9] | **真实** |
| 舞台摄像头（新增） | 摄像头工具在台上的一台机器上，经一条向外的隧道访问；未试过 [N11] | 摄像头工具作为原生进程运行在 Mac Mini 上，Mac Mini 就在台上；用替身验证过 [N9] | **真实**，两种方案走的路径不同 |
| Agent harness | DeepSeek Harness，通过 SDK，在演示应用的 Pod 里 | 相同；SDK 打包了 arm64 Linux 运行时 [L30] | **真实**（两者都未试过；见 `demo.md` 第 2 节） |
| Agent 控制面 | kagent（仅 `full`） | 不部署 | **没有** |
| 云资源创建 | Vultr 上的 Terraform | Mac 上的一台 OrbStack 虚拟机 | **替换** |

### 每种方案能演示和不能演示什么

| | Cloud | Local |
| --- | --- | --- |
| 端到端的现场演示 | 能，全部自托管 | 能，小模型在 Mac 上，图像编辑由外部服务商完成 |
| 沙箱与节点内核隔离 | 能：每个沙箱一个用户态内核（gVisor）。选用 Kata 时每个沙箱一台虚拟机 | 能，相同 [M3]。在 Lima 下选用 Kata 时每个沙箱一台虚拟机 [K8] |
| 把虚拟机隔离作为安全边界 | 只在选用 Kata 时，在裸金属上 | 只在选用 Kata 时；可以展示，但不作此声明：这是桌面操作系统上的嵌套虚拟化（第 4 节） |
| EPP 在副本之间路由 | 能，有真实负载 | 能，但对接的是模拟器：决策是真的，时延是配置出来的数字 [K13, K15] |
| 按配额共享一块 GPU（HAMi） | 能 | **不能** |
| 大屏上的 GPU 显存划分 | 能 | **不能**。Local 的屏幕把这个面板显示为 "not available in Local" |
| 模型和图像的质量、时延 | 可以测量 | 不可比：Metal 上的量化模型，第三方的图像模型 |
| 实验 1（GPU 共享与路由） | 全部，按已决定的配额 | 只有路由机制，并标注为模拟。Local 的任何结果都不算推理测量 |
| 实验 2（安全执行） | 能：runc、gVisor 和 Kata | OrbStack 里的 runc 和 gVisor；Kata 只能在 Lima 下，其耗时只适用于嵌套虚拟化 [K9] |
| 实验 3（上下文连续性） | 能 | 能，前提是 PowerContext 能在 arm64 上运行 [K20] |
| 成本 | Vultr 的小时价（`design.md`） | 没有云上花费；图像 API 按量付费（第 6 节） |

### 三幕在每种方案里的情况

演示本身见 [`demo.md`](demo.md) 第 1 节和第 9 节。

| | Cloud | Local，`TRACING=on` | Local，默认（追踪关闭） |
| --- | --- | --- | --- |
| 第一幕，合影 | 能。经隧道的摄像头路径是试得最少的一跳 [N11] | 能。摄像头在 Mac 上；编辑由外部服务商完成 | 相同 |
| 第二幕，观众接管 | 能，同时 4 个任务 | **一次 1 个任务**（负责人 2026-11-28 的决定）：是排队，不是并发；这一幕预计 5 到 10 张图（估计）。并发任务、并排的沙箱和负载下的路由只在 Cloud 里有（[`demo.md`](demo.md) 第 4 节） | 相同 |
| 第二幕，基础设施面板 | 副本选择、GPU 划分、沙箱 | 沙箱；模拟池的副本选择，带标注；**没有 GPU 面板** | 相同 |
| 第三幕 (a)，限流 | 能 | 能；网关和它的限额是一样的 [N18, N19] | 相同：计数器来自 Prometheus，不来自 trace |
| 第三幕 (b)，被拦截的出站 | 能 | 能；网关监听器、策略、运行时和工具路径都一样，而且它们就是在这里验证的 [P10 到 P16] | 相同，只是没有 span |
| 第三幕 (c)，trace | 每个任务一条 trace：网关、EPP、vLLM、PowerContext；图像模型和沙箱内部没有任何信息 | 每个任务一条 trace：网关的 span，以及 PowerContext 的 span（如果它开启追踪）：每一跳都有一根条，但都看不到内部。模型只是一根条 [N46] | **没有 trace**。视图显示演示应用自己的各阶段耗时，并如实标注 |
| 收尾，记忆 | 能 | 能，前提是 PowerContext 能在 arm64 上运行 [K20] | 相同 |

## 3. Local：Mac 上的 Kubernetes

### 用哪种虚拟机

macOS 上的容器运行在 Linux 虚拟机里。默认的沙箱运行时 gVisor 在哪种虚拟机里都能跑；只有可选的 Kata 取决于路线，因为它需要客户机里有 KVM。

| 路线 | 客户机里的 KVM | 依据 | 结论 |
| --- | --- | --- | --- |
| OrbStack 2.2.5（已安装） | **没有**。没有 `/dev/kvm`；客户机内核日志里有 `kvm [1]: HYP mode not available`；也没有相关设置 | [K3] | **默认路线**。能运行 K3s 和 gVisor 沙箱 [M3, M5]；Pod 可以通过 `host.orb.internal` 访问 Mac 上的进程 [M22]。不能运行 Kata |
| Lima v2.3.0，`vmType: vz`，`nestedVirtualization: true` | **有**。存在 `/dev/kvm`；`kvm [1]: Hyp nVHE mode initialized successfully` | [K2, K4] | **只在选用 Kata 时需要**。第一次验证用的就是这条路线 |
| Colima、k3d、kind | 没有验证。Colima 是 Lima 的封装；k3d 和 kind 把节点作为容器运行在提供 Docker 的那台虚拟机里，所以结论随那台虚拟机而定 | [K26] | 不需要 |

宿主机本身报告支持嵌套虚拟化（在这台装着 macOS 27.2 的 M4 上，`VZGenericPlatformConfiguration.isNestedVirtualizationSupported` 为 `true` [K2]）。虚拟机是否把它暴露出来，由虚拟机工具决定。

**默认：OrbStack，在一台 OrbStack 虚拟机里跑单节点 K3s `v1.37.2+k3s1`**（负责人 2026-11-27 的决定，以 gVisor 为默认沙箱运行时）。K3s 版本和安装路径（`get.k3s.io` 加固定版本）都与 Cloud 相同，所以从 namespaces 步骤往后的一切都是共用的。在第二次验证里，一台 OrbStack 虚拟机运行了 K3s、gVisor 和 OpenSandbox [M3, M5]。

Mac 上需要安装的东西：**只有 llama.cpp**（发布的 tarball，或 `brew install llama.cpp`）和模型文件（2.33 GiB）。OrbStack、`kubectl` 和 `helm` 已经有了。虚拟机里面：K3s 和 gVisor 的二进制（[`components/gvisor/`](../components/gvisor/)）。

这条路线比在 Lima 下验证过的内容弱在哪里，直说如下：

- **整套**栈（监控、两个网关、EPP 和模拟器、OpenSandbox）一起运行，只在 Lima 虚拟机里做过。在 OrbStack 里只跑过 K3s、gVisor、OpenSandbox 和 agent-sandbox。Agentgateway 到 Mac 上模型的这条路径是在 Lima 下展示的 [K12]；在 OrbStack 下只展示了 Pod 能访问到 Mac [M22]，所以这条路径在那里是推断 [M23]。
- OrbStack 的内存设置是它所有虚拟机和容器的上限（目前配置为 10 GiB），不是预留。应该把它调低到下面的预算（`orbctl config set memory_mib`）；OrbStack 在这个上限下表现如何，没有试过 [M23]。

**选用 Kata 时：Lima** v2.3.0，使用 `vz` 驱动和嵌套虚拟化（`brew install lima`，或把发布的 tarball 解压到用户目录），运行 Ubuntu 和同一个 K3s。这时模型后端是 `host.lima.internal`，而不是 `host.orb.internal`（[`profiles/local/manifests/gateway.yaml`](../profiles/local/manifests/gateway.yaml)）。两次验证都没有往系统里安装任何东西。

验证中发现的一个设置细节：Mac 的代理设置被虚拟机继承了（`HTTPS_PROXY`，Lima 虚拟机和 OrbStack 虚拟机都是如此），带着它，API server 访问不到 kubelet（`kubectl logs` 和 `exec` 返回 EOF）。虚拟机的 `NO_PROXY` 必须覆盖节点地址和集群的各个 CIDR [K24]。

### 16 GB 上的内存预算

按默认路线，即 OrbStack 加 gVisor，重新计算。**下面大多数观察值来自 Lima 加 Kata 的那次验证** [K17, K21]，搬到 OrbStack 上属于推断；每一行都写明了它的依据。gVisor 的数字来自 OrbStack 的验证 [M4]。

| 占用方 | 预算 | 依据 |
| --- | --- | --- |
| macOS 及其自身的服务 | 5.5 GiB | **假设**。需要一台演示期间不做别的事的 Mac（见下面的警告） |
| OrbStack 虚拟机（K3s 节点） | 6.5 GiB | 下面的 request 合计 5.0 GiB。设为 OrbStack 的内存上限；**推断**，没有试过 [M23] |
| 带 Qwen3-4B Q4_K_M 的 llama-server | 3.5 GiB | **由本地验证确认**：两个 slot、8192 token 上下文时常驻 3.42 GiB [K17] |
| 原生语音转文字 | 0 | 默认不运行（第 6 节）。whisper.cpp 加量化的 turbo 模型大约会多用 1 GiB（估计） |
| 摄像头工具（三幕演示） | 0.1 GiB，从 macOS 的份额里出 | **估计**。一个带采集库的原生 Python 进程；已在 2026-11-28 取消，没有写 |
| **合计，默认（追踪关闭）** | **16 GiB 里用 15.5 GiB** | 0.5 GiB 未分配 |
| **合计，`TRACING=on`** | **16 GiB 里用 15.75 GiB** | 虚拟机的上限提高到 6.75 GiB（见下文）；0.25 GiB 未分配。负责人正是因此决定这里默认关闭追踪 |

虚拟机内部，按 Kubernetes 的内存 request：

| 工作负载 | Request | 观察值 | 观察值的状态 |
| --- | --- | --- | --- |
| K3s server、containerd（没有 request） | - | 栈部署好之后，在 Lima 下 `k3s-server` 为 1.2 GiB，containerd 为 0.2 GiB [K21]。OrbStack 里只有 K3s 时：用了 0.95 GiB [M22] | 由本地验证确认，各在各的虚拟机里 |
| CoreDNS、metrics-server、裁剪过的监控、Agentgateway 控制器和两个代理、EPP、两个模拟器、OpenSandbox server 和 controller | 1756 Mi | 加上 kata-monitor 时（request 合计 2056 Mi）：空闲时用了 2.9 GiB，含 K3s，在 Lima 下 [K21] | request：来自渲染出的清单。OrbStack 下的用量：由 Lima 的验证推断 |
| 其中 Prometheus | 400 Mi | 446 Mi | Lima 验证 |
| 其中 Grafana | 128 Mi | 474 Mi | Lima 验证。这是 Pod 三个容器的合计；高于为 Grafana 容器设置的 request |
| 其中 EPP | 256 Mi | 56 Mi | Lima 验证 |
| 其中 OpenSandbox server | 256 Mi | 187 Mi | Lima 验证 |
| PowerContext + 嵌入式 seekdb | 2048 Mi | **没有运行** | 未知 [K20] |
| 演示应用（之后已有第一版；本行是此前定下的预算），带**一个** harness 运行时 | 768 Mi | - | 给应用加一个运行时的占位值，运行时约 0.55 GiB，用替身模型测过一次 [P5]。此前是 256 Mi，当时运行时的内存未知 |
| 同一时刻**一个** gVisor 沙箱 | 512 Mi | 在工作负载之外，每个沙箱约 60 MiB 的 gVisor 进程 | 512 Mi 的 limit；gVisor 的 `RuntimeClass` 不声明 overhead。由本地验证确认，三个空闲 Pod [M4]。此前是两个沙箱，1024 Mi |
| **request 合计，演示第一版** | **5084 Mi** | | 虚拟机里留给 K3s 的、request 之外的部分约 1.5 GiB |
| OpenSandbox MCP server（三幕演示） | 128 Mi | 66 Mi | 占位的 request；观察值来自第三次验证，几次调用之后空闲时 [N52] |
| **request 合计，默认（追踪关闭）** | **5212 Mi** | | 6.5 GiB 的虚拟机在 request 之外还剩 1.4 GiB |
| Jaeger（只在 `TRACING=on` 时） | 128 Mi | 30 到 48 Mi | request 来自 `profiles/local/jaeger-values.yaml`；观察值来自第三次验证，存储为空和存满时各一次 [N27] |
| **request 合计，`TRACING=on`** | **5340 Mi** | | 6.5 GiB 的虚拟机还剩 1.3 GiB，6.75 GiB 的还剩 1.5 GiB |

**每个任务一条 trace 对预算的影响（负责人 2026-11-28 的决定：Local 一次只跑一个任务）**。每个进行中的任务都需要自己的 harness 运行时，验证里约 0.55 GiB [P5]，而预算原先给整个应用只留了 256 Mi。两个任务同时跑大约需要 1 GiB，这台 Mac 没有这么多。一次一个任务，只需要一个运行时和一个沙箱，而不是两个沙箱，这就把 512 Mi 从沙箱挪给了应用，下面的各项合计都不变 [P32]。代价是 Local 的第二幕展示的是排队，不是并发；并发在 Cloud 里演示。这个数字设在 local profile 的 `demo-limits` ConfigMap 里，并由虚拟测试守住 [Q9]。它只是用替身模型测得的一次结果。

**三幕演示和链路追踪对预算的影响**。新增两个 Pod：OpenSandbox MCP server，演示无论如何都需要它；以及 Jaeger，只有追踪需要它。两者合计 request 256 Mi；验证里它们用了约 100 Mi [N27, N52]。K3s 自身的进程在 Lima 下占 1.4 GiB [K21]，而 6.5 GiB 的虚拟机在两者都加进来之后，request 之外剩下的也就是这么多。所以，按纸面计算：

- **追踪关闭，即默认**：原先的预算成立，余量少 0.1 GiB。
- **`TRACING=on`**：把虚拟机的上限提高到 6.75 GiB，从未分配的半个 GiB 里出。Mac 上的余量降到 0.25 GiB。

**负责人 2026-11-27 的决定：Local 里链路追踪默认关闭**，需要时再打开，因为 0.25 GiB 的余量太薄，不适合作为默认（[`design.md`](design.md) 第 10 节）。对其中大多数 Pod 来说，request 是用量的上限估计；对 PowerContext 来说则是未知数。所以 `TRACING=on` 是否真的放得下，要等整个 `local` profile 第一次完整运行才有答案。验证里，打开追踪后网关代理的内存没有明显变化（25 到 35 Mi），这只是一次观察。

更换运行时对预算的影响：kata-monitor 的 300 Mi request，以及两个沙箱共 640 Mi 的 Kata RuntimeClass overhead，都没有了（此前 6024 Mi，现在 5084 Mi），这 0.9 GiB 分给了更小的虚拟机上限和 macOS。**选用 Kata 时**沿用原先的预算：7 GiB 的 Lima 虚拟机，6024 Mi 的 request，两个沙箱 1664 Mi（每个 QEMU 进程常驻 0.36 GiB [K21]），macOS 5.0 GiB。

**完整的 Local 栈放得下吗？放得下，但只是纸面上，并且必须做这些裁剪。余量比用 Kata 时略宽，但仍然很薄**。与 Cloud 相比，Local 去掉或裁剪了这些：

- **去掉的**：HAMi、vLLM、自托管的图像模型、集群内的语音转文字、kagent。
- **裁剪过的监控**：同一个 `kube-prometheus-stack` chart，不带默认规则，保留 6 小时，抓取间隔 30 s，request 更小（[`profiles/local/monitoring-values.yaml`](../profiles/local/monitoring-values.yaml)）。更轻的方案（纯 Prometheus，不用 operator）被否决了：Agentgateway 和 llm-d 的 chart 会创建 `ServiceMonitor` 和 `PodMonitor` 对象，所以 operator 的 CRD 无论如何都需要，而再引入一个监控项目会破坏 "一层一个项目"。
- **裁剪过的 request**：EPP 和 OpenSandbox server。
- **默认不带链路追踪**。既不安装 Jaeger，也不安装网关的追踪策略，也不让任何组件做追踪；`make <target> PROFILE=local TRACING=on` 会把它们加上。模拟网关的 llm-d EPP 在 Local 里从不做追踪。虚拟测试两种情况都会渲染这个 profile [N47]。
- **一次一个任务**（2026-11-28 决定），所以是一个 harness 运行时和一个沙箱。由演示的队列来保证。此前是两个并发沙箱。gVisor 沙箱足够小，只要工作负载自身的内存允许，可以放下更多；选用 Kata 时，两个是上限。

> **警告：这份预算假定机器是专用的**。验证期间，这台 Mac Mini 在做无关的工作，已经有 23.7 GB 的 swap 在用。在这种状态下验证跑通了，但虚拟机和模型都在被换出。做 Local 演示之前，要把其他东西都关掉，或者接受不带 PowerContext 的后备方案（可以腾出 2 GiB 的 request）。

试过之前仍然未知的：PowerContext 的真实内存用量，以及它的镜像能否在 arm64 上构建。`pylibseekdb` 1.4.1.post2 发布了 `manylinux_2_28_aarch64` 的 wheel，这是必要条件，但不充分 [K20]。

## 4. Local：Apple Silicon 上的沙箱运行时

沙箱之下的运行时可以选择。两种方案里**默认都是 gVisor**（负责人 2026-11-27 的决定）；Kata Containers 是可选项；runc 是基线。对比见 [`sandbox-options.md`](sandbox-options.md)。

### gVisor（默认）

gVisor 不需要 KVM，所以不用嵌套虚拟化就能在 OrbStack 里运行。在一次验证里，在一台一次性的 OrbStack 虚拟机里实际执行过 [M3 到 M8]：

1. K3s `v1.37.2+k3s1` 上的 gVisor `release-20261123.1`：节点上的三个文件或目录，一份 containerd 的 drop-in 配置，一个 `RuntimeClass`。Pod 报告的内核是 `4.19.0-gvisor`；节点的内核是 OrbStack 的 [M3]。
2. 从创建 Pod 到 Ready 约 1 s，和那里的 runc 一样 [M4]；相比之下，Lima 下的 Kata 约 20 s [K9]。
3. OpenSandbox 1.2.1 配上 `type = "gvisor"`，创建了一个沙箱，在里面运行了一条命令，然后删除；创建调用用了约 2 s [M5]。
4. OpenSandbox 的 egress sidecar 在 gVisor 下不能用 [M6]；改由 Kubernetes 的 `NetworkPolicy` 封闭出口，并用对照确认过 [M7]。

文档里对它的称呼：**"由用户态内核（gVisor）隔离的沙箱"**。它不是虚拟机，也不能说成虚拟机。

这个默认选择带来的未决点，每一条都是 `design.md` 里的一项风险：

- 演示的图像处理代码能否在 gVisor 下运行，是**未知**的：只运行过 `uname` 和 `curl` [M12, R22]。这一点最先可以在 Local 里解决。
- 沙箱刚报告为运行中时立刻发出的命令可能失败；演示应用会重试 [M8, R23]。
- 沙箱出口依靠的是 `NetworkPolicy`，而不是 OpenSandbox 的 sidecar [M6, M7, R25]。

### Kata（可选，需要 Lima）

**嵌套虚拟化在这台 M4 上可用，Kata Pod 也能启动**，但需要两处配置覆盖。在验证里实际执行过 [K4 到 K10]：

1. 带嵌套虚拟化的 Lima 虚拟机：存在 `/dev/kvm`。
2. `kata-deploy` 4.4.0 用本仓库的 values 安装，并创建 `kata-qemu-runtime-rs` 这个 RuntimeClass [K6]。
3. 用 chart 的默认值，Kata Pod **起不来** [K7]：
   - QEMU 退出，报 `Property 'host-arm-cpu.pmu' not found`。Kata 传的是 `-cpu host,pmu=off`，而嵌套的客户机 CPU 没有 PMU 属性。
   - 修掉这一点之后，运行时等不到客户机里的 agent 就放弃了。这里客户机启动大约需要 7 s；默认的等待时间是 3 s。
4. 通过 chart 的 `shims.qemu-runtime-rs.dropIn` 值设置 `cpu_features = ""` 和 `reconnect_timeout_ms = 60000` 之后（[`profiles/local/kata-values.yaml`](../profiles/local/kata-values.yaml)），Pod 能运行。Pod 里的内核是 `6.18.62`（Kata 的客户机内核）；节点的是 `7.0.0-38-generic` [K8]。
5. OpenSandbox 1.2.1 用这个 RuntimeClass 创建了一个沙箱，在里面运行了一条命令，然后删除；之后 Pod 消失了 [K10]。

从创建 Pod 到 Ready 的冷启动，三次尝试都是约 20 s；镜像已在节点上时，runc Pod 是 0.6 s [K9]。这是桌面机上的嵌套虚拟化；它说明不了 Kata 在裸金属上的情况。

### 文档里如何称呼 Local 的隔离

- 沙箱**确实是**一台有自己内核的虚拟机。这是真的，可以展示。
- 它**不作为安全边界来介绍**。宿主机的 hypervisor 是桌面操作系统上的 Apple Virtualization.framework，KVM 这一层是嵌套的，没有人评估过这种组合。应当使用的说法："虚拟机隔离的沙箱（嵌套虚拟化，仅供演示）"。

### runc

始终可用：OpenSandbox 不配 `[secure_runtime]`。这时每块屏幕、每份文档都必须写明：**"Sandbox pods share the VM's kernel. No isolation beyond a container."** 它是实验 2 的基线，也是最后的退路，而不是运行演示的方式。

## 5. Local：推理

### 为什么模型运行在集群之外

这是查过的，不是假设 [K1]：OrbStack 虚拟机和 Lima 虚拟机都不暴露 GPU 设备（没有 `/dev/dri`），而原生启动的 llama.cpp 能列出 `MTL0: Apple M4`。所以 Pod 只有 CPU 可用。小模型作为 macOS 进程运行，Agentgateway 把它当作外部后端来访问。

### 原生运行时

| 运行时 | OpenAI 兼容的端点 | 工具调用 | 结论 |
| --- | --- | --- | --- |
| **llama.cpp `llama-server`** v1.1.0（build b12774） | 有 | 有，需要 `--jinja`（使用模型的 chat 模板） | **选用**。已验证：[K16, K17] |
| Ollama v0.40.18 | 有；Agentgateway 有 `Ollama` provider | 支持的模型可以 | 没有验证 [K27]。一个守护进程加它自己的模型存储；同样可行 |
| MLX（`mlx_lm.server`） | 有 | 取决于模型的模板 | 没有验证。这台机器上已有的那份导入失败（负责人的 conda 环境里 `tokenizers` 版本冲突） |

模型：**Qwen3-4B，GGUF，`Q4_K_M`**（2.33 GiB，Apache-2.0，不设访问门槛），来自发布方自己的 `Qwen/Qwen3-4B-GGUF` 仓库。它和 Cloud 用的是同一个模型，所以提示词和工具定义可以通用，但它**量化到了 4 bit，并由另一个引擎提供服务**：输出质量和速度都不能与 vLLM 上的 BF16 相比。

验证结果 [K16, K17]，只有一个请求，不是基准测试：给它两个工具和 "make everyone fly"，模型返回了一条格式正确的 `tool_calls`，调用 `edit_image`。提示词处理 238 token/s，生成 28.9 token/s，275 个提示词 token 加 36 个生成 token 的墙上时间是 2.4 s。`Q5_K_M`（2.69 GiB）和 `Q8_0`（3.99 GiB）在磁盘上也放得下；`Q8_0` 会把内存余量用到零。

### Agentgateway 如何路由到它

一个 `AgentgatewayModel`，`provider: OpenAI`，`baseURL: http://host.orb.internal:8080/v1`，挂在 Gateway 上（[`profiles/local/manifests/gateway.yaml`](../profiles/local/manifests/gateway.yaml)）。`host.orb.internal` 是从 OrbStack 虚拟机里看到的 Mac；在 Lima 下这个名字是 `host.lima.internal`。在 Lima 下验证过：发给集群内 Gateway 的请求，由 Mac 上的 `llama-server` 应答，而它只监听 `127.0.0.1` [K12]。在 OrbStack 下验证过：Pod 用这个名字访问到了只监听 Mac `127.0.0.1` 的进程 [M22]；经 Agentgateway 的同一个请求在那里没有重做 [M23]。模型服务不需要监听局域网。

### 本地的 llm-d：推理模拟器

EPP 选择的是 `InferencePool` 里的 Pod；Mac 上的进程不是 Pod。把它变成 Pod（每个 "副本" 一个代理 Pod）就是自定义适配器，而项目的原则排除了这种做法。所以 Local 有**两个网关**，它们从不共用 URL：

| 网关 | 后端 | 真实还是模拟 |
| --- | --- | --- |
| `inference-gateway` | 原生模型和外部图像 API | 真实。演示用的是这个。这条路径上没有 EPP：只有一个端点 |
| `sim-gateway` | 由两个 `llm-d-inference-sim` Pod 组成的 `InferencePool`，由 llm-d EPP 选择 | 路由真实，后端模拟 |

`llm-d-inference-sim` 是 llm-d 自己的 vLLM 替身。固定为 **`v1.2.0`**（`ghcr.io/llm-d/llm-d-inference-sim:v1.2.0`，有 arm64 版本 [K18]）。它导出 EPP 读取的那些 vLLM 指标 [K14]。验证过：在 Agentgateway v1.7.0 之后，EPP 调度了 26 个请求，每个模拟器 13 个 [K13]。

限制，凡是模拟器出现的地方都要写明 [K15]：

- 它输出的文字是随机句子，时延是 [`llm-d-sim.yaml`](../profiles/local/manifests/llm-d-sim.yaml) 里的数字。Local 里这条路径上的任何数字都不是对推理的测量。
- 它用内置的近似分词器运行。上游提醒说，这会破坏前缀缓存感知路由的保真度；精确分词需要一个 vLLM render sidecar（每个 Pod 里再加一个运行 vLLM CPU 镜像的容器），为了省内存没有加。
- 对外的模型名是 `ail-sim`，所以模拟出来的应答不会被当成真实模型的。

## 6. Local：HAMi、语音和图像 API

### HAMi

**HAMi 只在云上有。本地没有任何可以老实展示的东西**。

- HAMi 的 device plugin 通过 NVML 发现 NVIDIA GPU。这里一块都没有。
- 上游的 `mock-device-plugin`（v1.0.1，也是 HAMi chart 的一个选项）并不是假 GPU。它读取真实的 HAMi device plugin 写在节点注解 `hami.io/node-nvidia-register` 里的设备列表，把显存和算力资源镜像到节点的 capacity 里 [K23]。没有真实的 GPU，就没有东西可镜像。
- 手工写这个注解，也许能让 HAMi 调度器针对一块虚构的 GPU 放置 Pod。上游没有记载这种模式，这里也没有试过；它展示的会是一个不存在的设备的账目，同时什么都不强制执行。不采用。

### 语音转文字

| 在哪里 | 方案 | 需要 | 状态 |
| --- | --- | --- | --- |
| Local，默认 | **不做服务端 STT**。手机页面有一个文本框；"语音" 就是手机键盘自带的听写 | 无 | 这样设计本身就能工作；音频不会到达本实验环境 |
| Local，选项 A | whisper.cpp v1.9.6，基于 Metal 原生运行，量化的 `whisper-large-v3-turbo`（文件 547 MiB），像小模型一样注册在 Agentgateway 之后 | 大约多用 1 GiB 内存（估计），预算里没有；它的 server 的响应是否符合 OpenAI 的转写格式，没有查过 | 没有验证 [K28] |
| Local，选项 B | Agentgateway 之后的外部 STT API | 一个密钥；按量付费 | 由负责人决定 |
| Cloud | **vLLM v0.31.0** 上的 Whisper `large-v3-turbo`（MIT，1.51 GiB），vLLM 提供 `/v1/audio/transcriptions` [L3]；作为另一个 Deployment，有自己的 HAMi 配额（[`whisper.yaml`](../components/vllm/manifests/whisper.yaml)） | 3 GiB 的配额（假设）[L23]；镜像里的音频依赖是否齐全未知 [L28] | 在 `minimal` 和 `full` 里；未验证 |

Agentgateway v1.7.0 把 `/v1/audio/transcriptions` 和 `/v1/images/edits` 当作模型流量来路由 [L1]，所以语音和图像调用走的是和 chat 相同的网关。

### 外部图像编辑 API（Local）

只是候选。**没有注册账号，没有获取密钥，也没有做过付费调用；下面的价格和时延来自第三方的对比页面，不是服务商自己的价目表，也没有亲自核实 [L15]**。全都需要账号和 API 密钥。

| 候选 | 是什么 | 计费方式（未核实） | 时延（未核实） | 说明 |
| --- | --- | --- | --- | --- |
| Black Forest Labs API，FLUX.2 [klein] | Cloud 方案所提议模型的托管版 | 按张，几美分或更低 | 几秒 | **两种方案用同一个模型家族**，Local 和 Cloud 因此保持可比 |
| Google Gemini 图像模型（"Nano Banana"） | 基于指令的编辑，擅长让人物保持可辨认 | 按张、按分辨率，约 0.04 到 0.15 USD | 数秒 | Agentgateway 有 `Gemini` provider；图像调用是否对应 `/v1/images/edits` 未知 |
| OpenAI GPT Image | `/v1/images/edits`，清单已经假定的 API 形态 | 按 token；每张图几美分，视质量而定 | 数秒到数十秒 | 不用改动就符合 `gateway.yaml` 里的占位配置 |
| fal.ai 或 Replicate | 托管的模型目录，有很多编辑模型，包括上面这些 | 按张或按百万像素 | 几秒 | 一个密钥，很多模型；它们的 API 不是 OpenAI 形态 |
| 阿里云百炼，Qwen-Image-Edit | 托管的 Qwen-Image-Edit | 按张 | 几秒 | 区域和账号方面的限制没有查过 |

**选哪家服务商由负责人决定**（第 10 节）。除了价格，还要权衡：服务商对真人照片的内容政策，照片在哪里处理、保留多久，以及它的 API 是 OpenAI 形态（不需要额外代码）还是需要在演示应用里写适配器。

## 7. Cloud：图像模型与 GPU 预算

### 模型

| 候选 | 许可证 | 磁盘占用 | 结论 |
| --- | --- | --- | --- |
| **FLUX.2 [klein] 4B** | **Apache-2.0**，不设访问门槛 | 权重 14.9 GiB（transformer 7.22，文本编码器 7.50，VAE 0.16）[L7] | **在 `minimal` 和 `full` 里**。一个模型同时做生成和编辑，蒸馏到 4 步；模型卡说大约需要 13 GB 显存 [L6] |
| Qwen-Image-Edit-2511 | Apache-2.0，不设访问门槛 | 仓库 53.8 GiB | llm-d 的指南在 NVIDIA 上用的模型，以 H100 80 GB 为参考。在 48 GB 的卡上，它和别的任何东西都放不到一起 [L11] |
| FLUX.2 [klein] 9B、FLUX.1 Kontext [dev] | 非商用许可证，设访问门槛 | 49 到 54 GiB | 因许可证排除 [L24] |

### 服务栈

vLLM 只提供文本输出。llm-d v1.0.0 在它的 "omni-serving" 指南里记载了在 **vLLM-Omni** 上提供图像服务：一个图生图的池，在 llm-d 路由器之后应答 `/v1/images/edits`，镜像是 `docker.io/vllm/vllm-omni:v0.30.0` [L4]。vLLM-Omni v0.30.0 为 NVIDIA GPU 列出了 `Flux2KleinPipeline` 和 `black-forest-labs/FLUX.2-klein-4B` [L5]。所以图像模型可以放进现有的各层，请求路径上不需要新项目：

```text
Agentgateway -> (llm-d EPP, optional for a single replica) -> vLLM-Omni pod -> GPU slice (HAMi)
```

vLLM-Omni 是 vLLM 在同一个上游组织下的兄弟项目。它被列为推理引擎层的一部分，而不是新的一层；这样理解 "一层一个项目" 是否可以接受，由负责人决定。需要注意：llm-d 把它的 omni 指南标为 "community"（不在它的 nightly 测试范围内），而且它的 NVIDIA 配方用的是 Qwen-Image-Edit，不是 FLUX.2 klein [L4]。ComfyUI（GPL-3.0）和手写的 `diffusers` server 都考虑过，并被否决：前者是一个带自己 API 的新项目，后者是自定义代码。

### L40S 上的单 GPU 预算

**负责人 2026-11-27 的决定：方案 A**（[`design.md`](design.md) 第 10 节）。**这是纸面预算。下面的内容都没有实测过**，这块卡的可用显存也没有读过（如果 "48 GB" 是十进制的，就是 44.7 GiB）。

| 租户 | HAMi 配额 |
| --- | --- |
| 两个 LLM 副本（vLLM 上的 Qwen3-4B） | 2 x 11 GiB |
| 图像编辑（vLLM-Omni 上的 FLUX.2 [klein] 4B） | 18 GiB |
| 语音转文字（vLLM 上的 Whisper） | 3 GiB |
| **合计** | **43 GiB** [L10] |

这些配额写在 `minimal` 和 `full` 的清单里，按租户的算术在 `design.md` 第 6 节。简要如下：

- **图像模型**。如果所有东西都留在 GPU 上，权重是 14.9 GiB [L7]，再加上做一次 1024 x 1024 编辑的工作显存，后者这里没有人测过。模型卡上的 "13 GB" 低于权重总和，所以它大概是按在步骤之间把文本编码器移出 GPU 来算的 [L8]。配额是 18 GiB；要测试的下限是 16 GiB。
- **LLM 副本**。做这个决定之前，计划是两个 20 GiB 的副本，加上图像模型和语音就需要 61 GiB。按 11 GiB 算，一个副本留下 7.5 GiB 的权重，扣掉 vLLM 自身的开销之后，纸面上还有大约 **0.4 到 1.4 GiB 的 KV cache** [L27]。一个完整的 8192 token 上下文需要 1.13 GiB，而 vLLM 如果容纳不下一个就拒绝启动 [L26]。所以副本可能需要更小的上下文，或更高的利用率设置，才能启动。负责人决定保留 8192 并做测试；失败时依次改什么，见 `design.md` 风险 R14。它的总容量是几千个 token，够演示里简短的规划调用用，但撑不起好几个长上下文。

  **更正**。做决定时依据的那一版表格，对方案 A 写的是 "约 2.4 GiB 的 KV cache：两个完整的 8192 token 上下文"。那里漏掉了 `design.md` 为 CUDA 上下文和激活值假定的 1 到 2 GiB。上面的数字是更正后的；它让方案 A 比当初呈现的更紧。

**测量结果不符时的后备方案**，取自当初做决定时的备选项。方案 A 内部的头几步（利用率、上下文长度）在风险 R14 里。

| # | 后备 | LLM | 图像 | 语音 | 合计 | 取舍 |
| --- | --- | --- | --- | --- | --- | --- |
| E | 语音不占 GPU | 2 x 12.5 GiB | 18 GiB | 0 | 43 GiB | 改动最小：像 Local 一样用手机听写，或者在 CPU 上跑 Whisper。每个副本多 1.5 GiB，纸面上 KV cache 为 1.75 到 2.75 GiB |
| B | 一个 LLM 副本 | 1 x 20 GiB | 18 GiB | 3 GiB | 41 GiB | 简单，宽裕。但没有副本可选了：EPP 路由和实验 1 的 GPU 共享对比都失去了对象 |
| C | 更大的 GPU，或第二块 GPU | 2 x 20 GiB | 20 GiB | 4 GiB | 64 GiB | 需要 A100 80 GB 的规格（标价 2.397 USD/h，L40S 是 1.671），或者第二台 GPU 实例。这改变了项目赖以得名的硬件 |
| D | Cloud 里图像编辑也走外部 API | 2 x 20 GiB | - | 3 GiB | 43 GiB | 这样在两种方案里，演示最核心的一步都离开了集群 |

把图像模型放在共享的卡上的风险（`design.md`，R15 到 R17）：

- **HAMi-core 在 vLLM-Omni 下的表现未知** [L9]，和 vLLM 的 CUDA 13 用户态是同一类缺口（`compatibility.md`，D7）。
- **算力是共享的，没有限制**。一次 4 步的图像编辑在运行期间会占用 LLM 副本的 GPU 时间。占多少没有测过，而这也是演示要展示的内容之一。
- 模型下载：`gpu-0` 上要多预拉约 15 GiB。

## 8. Profile 与 `make`

| Profile | 方案 | 在哪里 | 在这个 pull request 里的状态 |
| --- | --- | --- | --- |
| `local`（新增） | **Local** | Mac Mini，OrbStack 虚拟机 | 新增 `profile.yaml`、values 和清单；由 `make virtual-test` 检查 |
| `minimal`（默认） | **Cloud** | Vultr，CPU + 1 块 GPU | LLM 配额降到 11 GiB；新增步骤 `image-model` 和 `speech`（第 7 节）；最前面加一个 `namespaces` 步骤。演示应用**还没有加进来** |
| `full` | Cloud | 同 `minimal` | 同 `minimal`，另加 kagent 和 kagent 依赖的 Agent Substrate。K3s 启动时必须带三个 feature gate（[`design.md`](design.md) 第 2 节） |
| `external-api` | 都不是 | Vultr，只有 CPU | 最前面加一个 `namespaces` 步骤；其余不变。在没有 GPU 的云上试执行路径和上下文路径时仍然有用；现在有了 `local`，是否还保留它，由负责人决定 |

自演示的第二版起，每个 profile 还有 `tracing`、`tracing-wiring`、`mcp` 和 `demo-entry` 这几个步骤（`design.md` 第 4 节）。在 `minimal`、`full` 和 `external-api` 里，链路追踪始终安装；在 `local` 里，两个追踪步骤带开关。

`make` 选择 profile 的方式和以前一样：`PROFILE=<name>`，默认 `minimal`。对 `local`，链路追踪默认关闭，`TRACING=on` 加上它。桩目标在其他 profile 下会拒绝 `TRACING=off`。

| 目标 | `minimal`、`full`（Cloud） | `local` |
| --- | --- | --- |
| `provision` | Terraform：Vultr VPC、防火墙、服务器 | 创建 OrbStack 虚拟机（选用 Kata 时是 `limactl start`）。不用 Terraform |
| `bootstrap` | 节点准备，两个节点上的 K3s，CRD，Kata，HAMi | 虚拟机里的 K3s，CRD，带本地覆盖配置的 Kata。在 Mac 上启动 `llama-server` |
| `deploy` | profile 的各个步骤 | profile 的各个步骤 |
| `verify`、`demo`、`benchmark` | 按设计 | 同样的目标；`benchmark` 跳过 Local 测不了的内容，并给模拟的结果加标注 |
| `destroy` | `terraform destroy` | 删除虚拟机，停掉 `llama-server` |
| `virtual-test` | 检查所有 profile，包括 `local`；`local` 在开启追踪时再检查一次 | |

除 `virtual-test` 之外，所有目标都还是桩。桩接受 `local` 作为 `PROFILE` 的值。

`local` 的安装顺序在 [`profiles/local/profile.yaml`](../profiles/local/profile.yaml) 里。和 `minimal` 的区别：没有 `hami` 和 `vllm`；用 `llm-d-sim` 代替 `vllm`；网关清单带外部后端和第二个模拟网关；它自己的 MCP 清单，其中摄像头目标是 Mac（[`profiles/local/manifests/mcp.yaml`](../profiles/local/manifests/mcp.yaml)）；更小的 Jaeger；以及追踪开关。唯一的节点带有标签 `agentic-infra-lab/gvisor=true`（选用 Kata 时是 `agentic-infra-lab/kata=true`）和 `agentic-infra-lab/node=cp-0`：它扮演 `cp-0` 的角色，这样共用的 PowerContext 清单不用改就能用。

## 9. 本地验证做了什么

2026-11-27 和 28 日，在 Mac Mini 上做了四次验证。第三次是为三幕演示做的，第四次是为方案 V1 和 Agent Substrate 做的，都在本节末尾说明。下表是第一次，在带 Kata 的 Lima 虚拟机里，按表中的顺序进行。第二次在带 gVisor 的 OrbStack 虚拟机里（现在的默认路线），列在 [`sandbox-options.md`](sandbox-options.md) 以及 `compatibility.md` 的 M3 到 M8、M15 和 M22 行；它没有重做下面的第 11 到 14 行。所有操作都从临时目录运行；没有往系统里安装任何东西；虚拟机已删除，模型服务已停止，OrbStack 保持原来的停止状态。

| # | 检查 | 结果 | 行 |
| --- | --- | --- | --- |
| 1 | 宿主机 API：是否支持嵌套虚拟化 | `true` | K2 |
| 2 | OrbStack 2.2.5 虚拟机：`/dev/kvm` | 没有；`HYP mode not available` | K3 |
| 3 | 带嵌套虚拟化的 Lima v2.3.0 `vz` 虚拟机：`/dev/kvm` | 有 | K4 |
| 4 | 该虚拟机里的 K3s `v1.37.2+k3s1` | 节点 Ready，arm64，containerd 2.3.7-k3s1 | K5 |
| 5 | 用仓库 values 安装 `kata-deploy` 4.4.0 | 已安装 | K6 |
| 6 | 用 chart 默认值的 Kata Pod | 失败两次（PMU 属性、agent 超时） | K7 |
| 7 | 带两处覆盖的 Kata Pod，随后改为通过 chart 设置 | 能运行；客户机内核与节点的不同 | K8 |
| 8 | Kata 冷启动，三个 Pod | 约 20 s；runc 0.6 s | K9 |
| 9 | Kubernetes 1.37 上带 Kata 的 OpenSandbox 1.2.1：创建、执行、删除 | 可用 | K10 |
| 10 | OpenSandbox 的命名空间 | 发现两个问题；此后已在每个 profile 里修好 | K11 |
| 11 | 基于 Metal 的 llama.cpp，Qwen3-4B Q4_K_M：API、工具调用、内存 | 可用；3.42 GiB | K16, K17 |
| 12 | Agentgateway v1.7.0 到 Mac 上的模型 | 可用 | K12 |
| 13 | Agentgateway v1.7.0 之后的 llm-d EPP v1.0.0，带两个模拟器 | 可用；13/13 均分 | K13 |
| 14 | 6 GiB 虚拟机里已部署的栈的内存 | 空闲 2.9 GiB，带两个沙箱 3.7 GiB | K21 |
| 15 | Rust 运行时下 kata-monitor 的指标 | 没有 `kata_shim_pod_overhead_*` | K25 |

没有覆盖到的：PowerContext（它的镜像没有构建）、监控目标是否真的被抓取、OpenSandbox 的 egress sidecar、任何带负载的情况、任何超过几分钟的运行、带着整套栈重启虚拟机。

### 第三次验证：经网关的工具调用、限流、链路追踪

在一台一次性的 OrbStack 虚拟机里，K3s `v1.37.2+k3s1`，事后已删除；摄像头工具的替身作为 Mac 上的原生进程从临时目录运行，之后已停止。没有往系统里安装任何东西。哪些东西代替了还没写的代码，以及验证里没有什么（没有模型、没有 EPP、没有 gVisor、没有 PowerContext），写在 `compatibility.md` N 节的开头。

| # | 检查 | 结果 | 行 |
| --- | --- | --- | --- |
| 1 | K3s 的服务环境里带着 Mac 的代理设置 | 起不来；只带 containerd 的代理变量时能起来 | N53 |
| 2 | 带两个监听器的 Gateway；已提交的 MCP 清单（本地变体）、公开路由、限流和追踪策略 | 全部被接受并挂上 | N6, N23, N33 |
| 3 | `/mcp` 不带密钥；带 `agent` 密钥；带 `operator` 密钥 | 401；25 个工具里的三个；一个工具 | N6 |
| 4 | 规则之外的工具 | 不出现在列表里；调用被拒绝 | N6 |
| 5 | Mac 上的一个自定义 MCP server，在网关之后 | 可用，经 `host.orb.internal` | N9 |
| 6 | 网关之后基于 Streamable HTTP 的 `opensandbox-mcp` 1.2.1，在沙箱里运行命令 | 可用（runc） | N8 |
| 7 | 从沙箱里发起的上传尝试，分别用名字和地址 | 失败；工具结果里带着退出码 28 和 7 | N22 |
| 8 | 三个工具 server 里有两个不可用 | 第三个照常工作；不应答的 server 让每次会话开始多花 10 s | N10 |
| 9 | 在限流的路由上同时发 120 个请求 | 40 个通过，80 个得到带限流响应头的 429；网关按 `reason="RateLimit"` 计了数 | N18, N19 |
| 10 | 在公开监听器上访问模型路径和工具路径；在内部监听器上访问公开路径 | 两个方向都是 404。替身自己的 MCP 路径能从公开入口访问到，因此才有了第二个端口 | N23, N24 |
| 11 | 用仓库 values 的 Jaeger：来自网关的 span、延续外部提供的 trace、工具 server 处的 trace 上下文、按路径采样 | 可用 | N27, N28, N33, N34 |
| 12 | 从另一个命名空间连接 MCP server 和应用 | 被拒绝 | N14 |
| 13 | 内存：Jaeger、MCP server、网关代理 | 30 到 48 Mi、66 Mi、25 到 35 Mi | N27, N52 |

没有覆盖到的：harness、任何模型、EPP 和 vLLM 的 span、PowerContext、gVisor 与 MCP 路径一起、摄像头本身、隧道、任何持续负载下的情况。

### 第四次验证：方案 V1，以及为 kagent 准备的 Agent Substrate

2026-11-27 和 28 日，在一台一次性的 OrbStack 虚拟机里，K3s `v1.37.2+k3s1` 加 gVisor，事后连同它用过的所有文件一起删除；模型服务的替身作为 Mac 上的原生进程运行，之后已停止。没有往系统里安装任何东西；Go 工具链和 `kagent` CLI 解压在一个临时目录里，用后已删除。

| # | 检查 | 结果 | 行 |
| --- | --- | --- | --- |
| 1 | harness SDK `0.2.2rc2`，provider 和 MCP 的请求头里带 `traceparent`，经网关 | 一个任务是一条 19 个 span 的 trace；模型服务收到了 trace id | P1 |
| 2 | 三个任务同时运行，各有一个 harness 运行时 | 三条独立的 trace | P2 |
| 3 | 一个运行时，一个本该随请求变化的请求头 | 不会变：启动时就固定了 | P3 |
| 4 | harness 经网关调用沙箱工具 | 可用，名字是 `mcp__tools__sandbox_command_run` | P4 |
| 5 | 运行时的启动时间和内存 | 约 1 s；空闲 0.3 GiB，一个会话之后 0.55 GiB | P5 |
| 6 | 在新的运行时里发后续指令 | 能恢复之前的会话 | P6 |
| 7 | 同样的事，改在节点上而不是 Pod 里做 | 第一轮等了 21 s；原因没有查明 | P8 |
| 8 | OpenSandbox 创建的 gVisor 沙箱，带代理变量：检查用主机、被放行的主机、任何其他主机 | 200、200、**网关返回 403** | P10 |
| 9 | 这次拒绝在网关的指标、日志和 trace 里 | 计数器、日志行和 span，如各行所引 | P11, P16 |
| 10 | 经代理访问 HTTPS | 默认 405；路由 CONNECT 之后是 403；没法用这种方式放行 | P12, P13 |
| 11 | 绕过代理：用地址、用名字、裸 TCP、网关的其他端口 | 全部失败 | P14 |
| 12 | 同样的事，去掉 `NetworkPolicy` | 沙箱直接连上了互联网 | P15 |
| 13 | 上游的 Substrate v1.0.1（Go 构建的安装器）装在本实验环境的栈旁边 | 能安装；trace 到达了本环境的 Jaeger；会留下一个集群级的对象 | P27 |
| 14 | `kagent install` 1.0.1（来自 kagent fork 的 Substrate、一个共用的 PostgreSQL、kagent）装在本实验环境的栈旁边 | 能安装；所有 Pod 都在运行；request 2.3 Gi，实际使用 0.55 Gi | P23 到 P26 |

验证里犯过的一个错误，记录在案：清理第 13 步的遗留物时，一个按名字过滤的命令把这个一次性集群里五个内置的 `ClusterRole` 和 `ClusterRoleBinding` 对象也删掉了；K3s 重启时重新创建了它们，第 14 步是在那之后做的。

没有覆盖到的：真实的模型、EPP 和 vLLM、PowerContext 及其插件、演示应用、Kata 和 runc、x86_64、任何 kagent agent、带本仓库 values 的 kagent、Substrate 旁边有 HAMi 或 GPU 的情况、任何带负载的情况。

### 同样涉及 Cloud 设计的发现

这些是验证带出来的，涉及属于 Cloud 设计的文件（[`design.md`](design.md)）。发现 1 和 2 此后已在全部四个 profile 里修好（`design.md` 第 4 节），虚拟测试现在会检查这一类问题 [F7]。

1. **没有任何步骤创建 `opensandbox` 命名空间**。`components/opensandbox/values.yaml` 让 server 在那里创建沙箱，但 chart 创建的是 `opensandbox-system` 和 `opensandbox-dataplane`。在这个命名空间存在之前，创建沙箱会失败，报 `namespaces "opensandbox" not found` [K11]。
2. **API 密钥的 Secret 没法在 chart 之前创建**。chart 自己创建 `opensandbox-system`，并且拒绝接管不是它创建的命名空间，所以 "Secret 在部署时创建" 要么需要 `base.fastSandbox.namespaces.createSystem: false`（现在每个 profile 都设了），要么在安装之后再创建 Secret [K11]。
3. **llm-d v1.0.0 在 Agentgateway v1.7.0 之后能工作**，至少在这次验证里是这样；这正是 `compatibility.md` 的 B11 行所推断、风险 R5 所担心的那一对。证据来自 arm64 和模拟器，所以对 Cloud 来说 B11 的状态不变，这只是一项支持 [K13]。
4. **OpenSandbox 1.2.1 在 Kubernetes 1.37.2 上跑起来了**，也就是已接受的缺口 G1（A11 行）。同样要注意：在 arm64 上做一次创建、执行和删除，只是支持，不等于计划中在真实集群上的那项检查 [K10]。
5. **Rust 运行时下不导出 `kata_shim_pod_overhead_*`**，这就是 E11 行的未决问题和风险 R11 [K25]。

## 10. 留给负责人的待定事项

1. **2026-11-27 已决定：gVisor 是默认的沙箱运行时，Local 运行在 OrbStack 里**。Kata 是可选项，需要 Lima。沙箱管理器仍是 OpenSandbox。不再是待定事项（[`design.md`](design.md) 第 10 节）。
2. **Local 演示用专用的 Mac**。在这台机器当前的工作负载旁边，内存预算不成立。
3. **Local 的外部图像编辑服务商和模型**，包括它对真人照片的条款。
4. **Local 里的语音**：只用手机听写（默认）、原生 Whisper，还是外部 STT API。
5. **2026-11-27 已决定：Cloud 的 GPU 预算采用方案 A**（第 7 节），**并且在 11 GiB 配额下 LLM 的上下文长度保持 8192**：到真实硬件上测试，只有副本启动失败时才调低（`design.md` 第 10 节和 R14）。不再是待定事项。
6. **把 vLLM-Omni 作为推理引擎层的一部分**，并以 FLUX.2 [klein] 4B 作为图像模型。预算的决定给了图像模型它的切片；清单假定的是这一对，而对 "一层一个项目" 的这种理解还没有得到确认。
7. **保留还是弃用 `external-api` profile**。
8. **Local 里模拟器的保真度**：用近似分词器（现状），还是加上 render sidecar 并为它付出内存。
9. **2026-11-27 已决定：Local 里链路追踪默认关闭**，需要时用 `TRACING=on` 开启。不再是待定事项。打开之后，虚拟机的上限升到 6.75 GiB，还剩 0.25 GiB 的余量（第 3 节）。
11. **2026-11-28 已决定：Local 方案一次只跑一个任务**；并发在 Cloud 方案里演示。不再是待定事项。当时的备选做法是：保留两个任务并去掉 PowerContext；或者保留两个任务但共用一个 harness 运行时，在 Local 里放弃每个任务一条 trace。
10. **演示在哪里进行**。三幕演示的摄像头在 Local 里最简单，因为 Mac 就在台上；在 Cloud 里试得最少，因为需要从台上的机器建隧道 [N11]。而只有 Cloud 能展示 GPU 划分和真实的副本路由。见 [`demo.md`](demo.md) 第 8 节第 17 项。
