---
title: Agentic Infra Lab
source_hash: 4fb7b0cbee1aca69
---

Agentic AI 基础设施的参考实现：小、可复现、模块化。思路和 "Kubernetes The Hard Way" 一样，只是对象换成了 agentic 基础设施。

> **状态：设计已完成，只做过纸面检查。目前还不能部署，真实验证尚未开始**。仓库里有一份具体设计（[`docs/design.md`](docs/design.md)）、一份针对已固定版本的兼容性矩阵（[`docs/compatibility.md`](docs/compatibility.md)）、每个组件的 Helm values 和清单，以及`make virtual-test`。后者不需要集群，只做渲染和 schema 校验。这些内容都没有在 GPU 或云上目标环境里跑过。真正执行过的检查，只有在一台 Mac Mini 的一次性虚拟机里做的几次可行性验证（[`docs/deployment-options.md`](docs/deployment-options.md) 第 9 节）。Terraform 代码和摄像头工具都还没有写。演示应用有了第一版（[`apps/demo`](apps/demo/)）：演示的第一幕和第三幕可以在 Local 方案里端到端跑通。图像这一步是外部服务商做的真实编辑：主用 Azure（`gpt-image-2.5-flare`），同一请求同时发三份，取最先返回的图片；Azure 拒绝或失败时，由阿里云百炼（Bailian）接手。一个任务耗时 17.5 到 21 秒，这是在一台空闲的 Mac 上用合成测试图片测得的；没有凭证时运行的是桩（stub）。用真人照片的彩排，以及从这台 Mac 之外发起的运行，都还没有做过。安装自动化只覆盖 Local 方案：`PROFILE=local` 下的 `make provision`、`bootstrap`、`deploy`、`verify`和 `destroy` 可以在 Mac 上的一台 OrbStack 虚拟机里把整套栈拉起来，但不含 PowerContext（[`docs/local.md`](docs/local.md)）。Cloud 方案只有一步：`make deploy-kagent PROFILE=full`，它安装 Agent Substrate 和 kagent，只在一个一次性的本地集群上跑过一次，从未在云上目标环境运行。其余的 `make` 目标都会报 "not implemented yet" 并失败。

## 定位

Agentic Infra Lab 用现有的开源项目搭出一套 agentic AI 技术栈，展示各层如何衔接。规模刻意做小：**两台云服务器、一块 GPU、一个 Kubernetes 集群、一个开源模型**。

它**不是**企业级 agent 平台，也不打算造一个新的基础设施产品。它是一个实验环境：小到可以从头读到尾，并且就是为了反复创建和销毁而设计的。

![逐层的技术栈：每一层由哪个项目承担，Cloud 方案和 Local 方案各是什么](docs/assets/diagrams/overview-zh.svg)

*逐层的技术栈。实线框是今天在 Local 方案中运行的部分；虚线框是计划中或可选的部分，尚未部署。图中的 logo 是各自所有者的商标（[来源与条款](docs/assets/logos/README.md)）。*

### 两种运行方式

| | **Local** | **Cloud** |
| --- | --- | --- |
| 用途 | 不花云上费用，先把整套栈跑起来看看 | 参考部署，以及现场演示 |
| 硬件 | 一台 Mac Mini（Apple M4，16 GB），没有 NVIDIA GPU | 两台 Vultr 服务器，一块 L40S 48 GB |
| 小模型 | 在 macOS 上原生运行 | 两个 vLLM 副本，通过 HAMi 共享 GPU |
| 图像编辑 | 外部 API | 同一块 GPU 上自托管的开放权重模型 |
| 没有的部分 | HAMi 和 GPU 共享；推理路由对接的是模拟器 | - |
| 链路追踪 | 默认关闭以节省内存；`TRACING=on` 开启 | 始终开启 |
| 舞台摄像头（演示用） | 接在 Mac 上，Mac 放在台上 | 接在台上的一台机器上，经隧道访问（未试过） |
| 沙箱运行时 | gVisor，跑在 OrbStack 里（默认）。可选 Kata，需要 Lima 虚拟机 | gVisor（默认）。可选在裸金属节点上用 Kata |
| Profile | `local` | `minimal`、`full` |

两种方式里，每一层哪些是真实的、哪些是模拟的、哪些被替换、哪些没有，见[`docs/deployment-options.md`](docs/deployment-options.md)。

## 设计原则

- **One Layer, One Project**：技术栈的每一层只用一个项目。有一处例外，是负责人的决定：沙箱之下的运行时可以选择，默认 gVisor，可选 Kata。链路追踪是 2026-11-27 新增的一层，由 Jaeger 承担，所以整套栈比原来多了一个组件。
- **Minimal Integration**：只用官方集成、标准协议和 Helm chart，不写自定义适配器。
- **Small Footprint**：一块 GPU，单副本控制面，不做高可用。
- **Reproducibility First**：版本固定，部署和销毁都自动化。
- **Representative Workload**：用一个真实的 agent 任务验证整套栈。这个任务就是现场照片编辑演示，一场三幕的演示。为此只写两小段代码，别的都不写：一个很薄的 Web 应用和一个摄像头工具。（改成三幕设计之前只有一段。）

## 技术栈

| 层 | 项目 | 说明 |
| --- | --- | --- |
| Agent Harness | [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) | agent 循环。通过 SDK 嵌入，和演示应用一起运行在集群里。最初的计划是在开发者的 MacBook 上作为终端程序运行 |
| Agent 控制面 | [kagent](https://github.com/kagent-dev/kagent) | 可选模块（`full` profile），不在 harness 的必经路径上。kagent 1.0.1 依赖 [Agent Substrate](https://github.com/agent-substrate/substrate)，所以 `full` 也会安装它，但只是作为 kagent 的依赖：它不是演示路径上的一层，演示路径上的沙箱由 OpenSandbox 管理 |
| AI 与 Agent 网关 | [Agentgateway](https://github.com/agentgateway/agentgateway) | 单个网关，单副本；调用 llm-d EPP。它也是 agent 工具调用（MCP）的网关：一个静态密钥，每个工具一条规则。它对外发布演示应用并做限流。它还是沙箱的 HTTP 出口代理：不允许的请求会被拒绝，拒绝会被计数并记入 trace |
| 上下文运行时 | [PowerContext](https://github.com/oceanbase/powercontext) | 单实例，由 harness 直接访问 |
| 数据库 | [seekdb](https://github.com/oceanbase/seekdb) / [OceanBase](https://github.com/oceanbase/oceanbase) | 优先使用嵌入式 seekdb |
| 沙箱管理 | [OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) | 按需创建沙箱。agent 通过它的 MCP server 访问，MCP server 位于 Agentgateway 之后 |
| 沙箱运行时（可选择） | [gVisor](https://github.com/google/gvisor)（默认）、[Kata Containers](https://github.com/kata-containers/kata-containers)（可选）或 runc | 只用于沙箱 Pod。`SANDBOX_RUNTIME=gvisor\|kata\|runc`；负责人于 2026-11-27 决定（[`docs/sandbox-options.md`](docs/sandbox-options.md)） |
| 推理编排 | [llm-d](https://github.com/llm-d/llm-d) | 只用 EPP 和基本路由 |
| 推理引擎 | [vLLM](https://github.com/vllm-project/vllm) | 两个小副本。Local 方案改用 Mac 上的 [llama.cpp](https://github.com/ggml-org/llama.cpp) |
| GPU 管理 | [HAMi](https://github.com/Project-HAMi/HAMi) | 一块 GPU，分给两个副本、图像模型和语音模型。仅 Cloud |
| 编排 | [K3s](https://github.com/k3s-io/k3s) | 关闭 Traefik；如果 Kata 或 HAMi 在 K3s 的 containerd 上有问题，退回 kubeadm |
| 指标 | [Prometheus](https://github.com/prometheus/prometheus) + [Grafana](https://github.com/grafana/grafana) | 保留期短；单个 Grafana 实例，带预置仪表盘 |
| 链路追踪 | [Jaeger](https://github.com/jaegertracing/jaeger) | 为三幕演示新增。一个 Pod，trace 存在内存里，OTLP 接入，不用 collector。`local` profile 默认关闭，`TRACING=on` 开启 |
| 云 | [Vultr](https://www.vultr.com/) | 不用 Vultr VKE，因为它不能接入裸金属 worker。Local 方案用一台 [OrbStack](https://orbstack.dev) 虚拟机；选用 Kata 时用 [Lima](https://github.com/lima-vm/lima) 虚拟机 |

演示还需要一个图像编辑模型和语音转文字。在 Cloud 方案里，它们是推理引擎层的另外两个工作负载（vLLM-Omni 上的 FLUX.2 [klein] 4B，vLLM 上的 Whisper），各占一份 GPU；在 Local 方案里，它们分别是外部 API 和手机自带的听写。见 [`docs/demo.md`](docs/demo.md)。

固定的版本，包括 chart 版本和镜像 tag，都在 [`versions.yaml`](versions.yaml) 里。它们能配在一起的依据，以及仍然未知的事项，见 [`docs/compatibility.md`](docs/compatibility.md)。

**目前不在范围内**：Istio、Redis、Kafka、独立的向量数据库、Argo CD、KEDA、分布式存储、完整的日志平台、身份提供方，以及 OpenTelemetry Collector。

### 成熟度提示

各层的成熟度并不一样。下层（Kubernetes、gVisor、Kata Containers、vLLM）是成熟的。上层（DeepSeek Harness、PowerContext）还在快速演进；选它们是因为在生态里有代表性、集成方便，而不是因为它们已经定型。可以预期，上层的变动会比下层频繁。

## 架构概要

观众用手机打开一个网页，网页由集群里一个很薄的演示应用提供。应用把每个请求交给 agent 循环，agent 循环走三条路径：

- **推理**：Harness → Agentgateway → llm-d EPP → vLLM 副本 → GPU 切片（HAMi）。图像编辑和语音转文字走同一个网关。
- **执行**：Harness → Agentgateway（MCP）→ OpenSandbox → 运行在所选沙箱运行时上的沙箱 Pod（默认 gVisor，可选 Kata Containers）。agent 的工具（沙箱和图像编辑；设计里的第三个工具，即舞台摄像头，已在 2026-11-28 取消，它的配置已在 2026-11-30 删除）都经网关访问，这是负责人 2026-11-27 的决定；此前 harness 直接和 OpenSandbox 的 MCP server 通信。
- **上下文**：Harness → PowerContext → seekdb。

这取代了早先的做法：由一个人在开发者 MacBook 的终端里驱动 harness。集群内的三条路径没有变。agent 循环就是 DeepSeek Harness，通过 SDK 运行在集群里。手机如何访问这个页面，还是一个待定事项（[`docs/demo.md`](docs/demo.md)）。操作者仍然用 `kubectl` 访问集群，kubeconfig 从 K3s server 取回。

Prometheus 抓取各组件的指标，Grafana 负责展示。Jaeger 收集来自网关、EPP、vLLM 和 PowerContext 的 trace；演示应用把每个任务的 trace 上下文交给该任务的 harness 运行，所以一个请求就是一条 trace。kagent 是可选的，位于这些路径旁边而不在路径上；在 `full` profile 里它会带上 Agent Substrate。概览见 [`docs/architecture.md`](docs/architecture.md)，具体方案见 [`docs/design.md`](docs/design.md)：哪台服务器跑什么、端口和协议、安装顺序，以及 GPU 显存预算。

### 模型方案（计划值，未实测）

| 项目 | 计划 |
| --- | --- |
| 模型 | Qwen3-4B，BF16 |
| 副本数 | 2 |
| GPU | 1x L40S 48 GB |
| HAMi 配额 | 每个副本 11 GiB |
| GPU 上的其他负载 | 图像编辑（FLUX.2 [klein] 4B）18 GiB，语音（Whisper）3 GiB；合计 43 GiB |
| 上下文长度 | 8192 |
| 并发 agent 数 | 2-4 |
| 张量并行度 | 1 |
| 工具调用解析器 | Hermes |

这些都是设计目标，没有一项实测过。GPU 的划分是负责人 2026-11-27 的决定，也只是纸面预算：按纸面计算，11 GiB 的副本留给 8192 token 上下文的余量很小。负责人决定保留 8192，到真实硬件上再验证；只有在副本启动失败时才调低（[`docs/design.md`](docs/design.md) 第 6 节和风险 R14）。

## Profile

| Profile | 方案 | 硬件 | 内容 |
| --- | --- | --- | --- |
| `local` | Local | Mac Mini，没有 NVIDIA GPU | 虚拟机里的单节点 K3s；原生运行的小模型和外部图像 API，都在 Agentgateway 之后；llm-d 对接模拟器；没有 HAMi；链路追踪默认关闭 |
| `minimal`（默认） | Cloud | CPU + 1 块 GPU | 默认配置 |
| `full` | Cloud | CPU + 1 块 GPU | 在 `minimal` 之上加 kagent、Agent Substrate（kagent 的依赖）和全部实验 |
| `external-api` | - | 只有 CPU，没有 GPU | 不做本地推理的整套栈；模型是外部 API |

见 [`profiles/`](profiles/)。

## 计划中的命令接口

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
make docs                      # build the public documentation site into .out/site; works today
make docs-serve                # serve it on http://127.0.0.1:8000
make docs-publish              # PUBLISHES the public build of main to Cloudflare Pages
```

`PROFILE` 默认是 `minimal`。`SANDBOX_RUNTIME=kata|gvisor|runc` 选择沙箱 Pod 的运行时；默认 `gvisor`，`kata` 是可选项，需要节点上有 KVM。链路追踪（Jaeger）在 Cloud 的各个 profile 里始终安装；`PROFILE=local` 下默认关闭，用 `TRACING=on` 加上。目前可用的有：`make help` 和 `make virtual-test`；`PROFILE=local` 下的 `provision`、`bootstrap`、`deploy`、`verify`、`demo` 和 `destroy`（[`docs/local.md`](docs/local.md)）；以及 `make deploy-kagent PROFILE=full`，它是该 profile 的 `deploy`的最后一步（会修改当前 kubeconfig context 指向的集群）。其余的目标或 profile 都会提示尚未实现，并以非零状态退出。Local 方案一次只跑一个任务；并发在 Cloud 方案里演示。`make docs` 用 [`site/`](site/) 里的短页面构建对外的文档站点，`make docs-publish` 负责发布；这些长文档是内部文档，只在 `DOCS_AUDIENCE=internal` 时构建（[`website/README.md`](website/README.md)）。

### 虚拟测试

`make virtual-test` 需要 `helm`、带 PyYAML 的 `python3` 和网络，但不需要集群，也不需要凭证。对每个 profile，它会拉取每个已固定版本的 chart，用固定的 Kubernetes 版本检查 chart 的 `kubeVersion` 约束，用仓库里的 values 文件渲染，按 Kubernetes 和 CRD 的 schema 校验渲染结果，检查自定义资源和此前安装的 CRD 版本是否一致，并检查引用的镜像 tag 是否存在。它会打印一张 pass/fail/skip 表，有任何失败就以非零状态退出。每个 pull request 都会跑一次。每个 profile 对每种沙箱运行时各检查一次，`local` 在开启链路追踪时再多检查一次。它还检查路由、策略和 MCP 目标引用的对象是否存在，以及追踪端点是否指向渲染出来的 Jaeger。对 `local` profile，它还检查每个镜像是否有 `linux/arm64` 版本。

这是纸面检查。它证明不了 GPU、NVIDIA 驱动、gVisor、KVM 或 Kata 能工作，证明不了任何东西在运行时能调度或路由，也说明不了性能。集群之外运行的东西它也看不到，比如 Local 方案里原生运行的模型服务，或者外部 API。

## 演示任务与实验

有代表性的工作负载是一场现场互动演示，分三幕，大约八分钟。**第一幕**：agent 用台上的摄像头给会场拍一张照片，观众用手机投票选一个主题，编辑后的合影出现在大屏上。**第二幕**：任何人都可以扫二维码，拍一张照片，说出或输入一条指令（"让所有人登上月球"），结果会出现在照片墙上，旁边是基础设施的实时视图。**第三幕**：两次有意安排的拦截和一条 trace：全场点击，网关限流；试图把照片从沙箱里发出去，失败；一个请求的 trace 显示每一跳花的时间。收尾用到记忆："再夸张一点" 会接着那张合影继续改。整个过程中，agent 用小模型做规划，在沙箱里运行图像处理代码，调用图像模型，并且所有工具都经网关访问。设计见 [`docs/demo.md`](docs/demo.md)。

三幕是这个演示的第二版；第一版只有一条流程，现在是第二幕。

它取代了更早的工作负载：一个 agent 在终端里分五步构建 Kubernetes GPU 工作负载配置检查器（推理、经 MCP 在沙箱里执行、记忆、会话交接、并发）。新的演示同样会用到这五项能力。

计划做三个实验（见 [`experiments/`](experiments/)）：

1. GPU Sharing & Inference Routing（GPU 共享与推理路由）
2. Secure Agent Execution（安全的 agent 执行）
3. Context Continuity（上下文连续性）

## 仓库结构

```text
LICENSE           Apache License 2.0
Makefile          Command interface (virtual-test, deploy-kagent, and provision to destroy for PROFILE=local)
versions.yaml     Pinned upstream versions, chart versions and image tags
hack/             The virtual test; hack/local: the Local option's provision, bootstrap, deploy, verify, destroy
infra/            Terraform for Vultr, Kubernetes bootstrap
components/       One directory per in-cluster component: values files and manifests
                  (components/demo holds the gateway routes of the demo application)
harness/          Agent harness configuration (runs in the cluster through its SDK, see docs/demo.md)
profiles/         local, minimal, full, external-api: ordered install steps per profile
experiments/      The three experiments
dashboards/       Grafana dashboards
docs/             Architecture, design, deployment options, sandbox options, demo, compatibility
                  matrix, roadmap
site/             The public documentation site: short pages for visitors, in English and Chinese
mkdocs.yml        The public site's configuration; mkdocs.internal.yml: the internal edition, every document
website/          The documentation site: how the two editions are built, and how the public one is published
```

演示应用在 [`apps/demo/`](apps/demo/)。摄像头工具已取消（2026-11-28），没有写；会场照片在主持人的页面里用浏览器的摄像头拍摄。

## 状态

| 领域 | 状态 |
| --- | --- |
| 仓库结构、文档、命令接口 | 已搭好骨架 |
| 设计 | 已写完：[`docs/design.md`](docs/design.md)（Cloud）、[`docs/deployment-options.md`](docs/deployment-options.md)（Local 和 Cloud 对照）、[`docs/demo.md`](docs/demo.md)（演示，第二版：三幕）。都是方案，其中有留给负责人的待定事项 |
| 版本固定 | 已落实到 chart 版本和镜像 tag。兼容性做了纸面检查：[`docs/compatibility.md`](docs/compatibility.md)（310 条论断：121 条由来源验证，27 条由 dry-run 验证，77 条由一次性的本地验证确认，38 条为推断，47 条未知） |
| 组件 values、清单、profile 定义 | 已写完；由 `make virtual-test` 渲染并做 schema 校验；未在云上目标环境验证 |
| Local 方案 | 在一台 Mac Mini 的一次性虚拟机里做过可行性验证：整套栈在 Lima 加 Kata 下跑过一次，沙箱路径在 OrbStack 加 gVisor（现在的默认）下跑过一次，三幕演示的网关一侧在 OrbStack 下跑过一次（经网关的工具调用、限流、链路追踪）。自 2026-11-28 起，`make provision` 到 `make verify` 可以在一台带 gVisor 的 OrbStack 虚拟机里把它拉起来（[`docs/local.md`](docs/local.md)）；PowerContext 被跳过（没有构建）。演示的第一幕和第三幕可以在这里端到端跑通，图像由外部服务商编辑（见 "演示应用" 一行） |
| 真实验证（服务器、GPU、运行中的云上集群） | 未开始 |
| 基础设施自动化（`provision` 到 `destroy`）、harness 配置 | Local：已实现，不含 PowerContext。Cloud 和 harness 配置：计划中 |
| 演示应用 | 第一版：第一幕和第三幕可以在 Local 方案里、在 localhost 上端到端跑通（[`apps/demo`](apps/demo/)，`docs/runbook.md`）。图像这一步用 Azure（`gpt-image-2.5-flare`）：每次编辑同时发三个相同的请求，取最先返回的图片；三个都被拒绝或失败时，由阿里云百炼（Bailian）接手；没有凭证时运行的是桩。一个舞台任务耗时 17.5 到 21 秒（八个任务，中位数 18.4 秒；2026-11-29，空闲的 Mac，合成测试图片）。自 2026-11-30 起，已实现的演示是主持人笔记本上的一个页面，同时投在大屏上：他在页面里拍照、选主题（没有观众投票，也不用手机），页面实时显示任务的每一步、trace 的时间线和两个护栏控件。当晚负责人用真人照片彩排过一次，用的还是这个页面之前的版本（每个任务 19 到 26 秒，据他本人反馈）。2026-12-01，这个页面在这台 Mac 上对接真实环境跑过一次：用合成测试图片跑了两个任务，分别用时 17.9 和 18.5 秒，另有一次突发和一次演练。还没做的：在页面里使用真实摄像头，从这台 Mac 之外发起的运行，记忆 |
| 文档站点 | 有两个版本（[`website/README.md`](website/README.md)）。对外的版本是写给访客的七个短页面，有英文和中文（[`site/`](site/)），由 `make docs` 构建，用 `make docs-publish` 手动发布。内部版本包含这个仓库里的全部文档，包括这些长文档，用 `DOCS_AUDIENCE=internal` 构建，从不发布 |
| 实验、仪表盘 | 计划中 |
| 摄像头工具 | 已取消（2026-11-28）：会场照片在主持人的页面里拍摄 |

各阶段见 [`docs/roadmap.md`](docs/roadmap.md)。

## 许可证

采用 [Apache License, Version 2.0](LICENSE) 许可。

本实验环境所组合的上游项目，各自按其自己的许可证分发。图中出现的项目名称和 logo 是各自所有者的商标，在这里只用来指代这些项目；本实验环境与它们没有隶属关系，也没有得到它们的认可。来源与条款见 [`docs/assets/logos/README.md`](docs/assets/logos/README.md)。
