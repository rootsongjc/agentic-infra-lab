---
title: 可观测性选型：哪套栈能做到一个请求一条 trace
source_hash: abbb9f8621ccc614
---

状态：**已决定**。负责人在 2026-11-27 选了 **V1**：不替换组件，链路追踪的缺口就地补上。V1 现在就是 [`demo.md`](demo.md) 第 10 节、[`design.md`](design.md) 第 3.5b 和 3.11 节以及各清单里的方案。**V2a 仍是指定的次选；V2b 和 V3 是评估过的选项**。随同一个决定，Agent Substrate 进入了 `full` profile，只是因为 kagent 依赖它（`design.md` 第 3.10a 节）；那不是 V2。第 1 到 8 节是当时交给负责人的对比；第 9 节说明决定了什么，以及之后对 V1 的验证显示了什么；第 10 节列出仍未定的事项。

它回应的是负责人 2026-11-27 在 pull request 4 上给出的方向：为了更好的链路追踪和可观测性，可以替换原计划里的组件，也可以安装 agent-substrate。"一层一个项目" 保持不变。

每一条结论在 [`compatibility.md`](compatibility.md) 里都有对应的行（本文对应 O 节和 P 节，更早的链路追踪工作对应 N 节），并带有那里使用的五种状态之一。为此做了几次一次性的本地验证，之后都删除了；第 7 节和第 9 节写明了到底运行过什么。这里的内容都没有在 GPU 上、在 x86_64 上或在 Vultr 目标环境上运行过。

**已决定的状态（V1），用两张图表示。** 得出这个决定的对比从下面开始。

![哪些组件向 Jaeger 发送 span，哪些被 Prometheus 抓取，以及谁读取这两者](assets/diagrams/telemetry.svg)

*trace 和指标从哪里来。虚线：为 Cloud 设计，尚未部署。（图中文字为英文。）*

![一个任务的 trace 包含什么：任务、沙箱、带有模型调用和工具调用的 agent 运行、图像编辑，以及一次被拒绝的出站请求](assets/diagrams/one-trace.svg)

*一个任务就是一条 trace。条形不按比例。（图中文字为英文。）*

## 1. 问题：四个发现

pull request 4 里的那套栈留下四个缺口：

| # | 缺口 | 依据 |
| --- | --- | --- |
| 1 | DeepSeek Harness 不产生 span，也不发送 `traceparent`，所以它发起的每一次模型调用和每一次工具调用，都在网关处开始一条单独的 trace。观众的一个请求不是一条 trace | [N44, N45] |
| 2 | vLLM-Omni v0.30.0 不产生 trace。图像编辑是网关的一个 span，里面什么都没有 | [N40] |
| 3 | OpenSandbox 1.2.1 的 server、controller 和 `execd` 都不产生 trace。一次工具调用是网关的一个 span，里面什么都没有 | [N41] |
| 4 | 被拦下的出站请求由 `NetworkPolicy` 强制执行，而 K3s 的控制器既不产生 Event，也没有丢包计数器。屏幕上只能显示失败的工具结果。在作为参考的那场 keynote 里，Agentgateway 的出口网关角色是 "as part of agent-substrate" 而来的 | [N21, N22, N48] |

缺口 1 是破坏 "一个请求一条 trace" 的那个。缺口 2 和 3 只是让人看不到某一跳内部发生了什么，而这一跳的耗时网关已经显示了 [N34]。缺口 4 关系到第三幕 (b)，与 trace 无关。

## 2. agent-substrate 是什么

这个名字对应一个真实的上游项目：[`agent-substrate/substrate`](https://github.com/agent-substrate/substrate)，读的是 tag `v1.0.1`，并在本地运行过一次（第 7 节）。

| 问题 | 回答 | 状态 |
| --- | --- | --- |
| 它是什么 | 一个运行沙箱化工作负载的运行时：它把许多 "actor" 映射到数量更少的、预热好的 "worker" Pod 上，支持快照、挂起和恢复。用它自己的话说，是 "a low-opinion runtime, not an agent SDK"，并且 "framework and agent harness agnostic"：它运行的是 OCI 镜像 | Verified by source [O1] |
| 它覆盖我们的哪些层 | **沙箱管理**（actor、模板、worker pool）、**沙箱运行时的选择**（沙箱类别 gVisor 和 microVM）以及**出口控制**（一个出口网关，带按 actor 的 `EgressPolicy`，默认拒绝，可选的凭据注入）。还有一个入口 router 和按 actor 的身份。**它不是 agent 循环**，也不是 MCP 网关 | Verified by source [O1, O4, O9] |
| 发布和成熟度 | v1.0.0 于 2026-11-05，v1.0.1 于 2026-11-20，Apache-2.0。它的 README 说 "the project is VERY young" | Verified by source [O2] |
| Kubernetes 1.37 | 上游的目标是支持最新的稳定版本和前一个次版本。它需要在 API server 里开启三个 feature gate（`ClusterTrustBundle`、`ClusterTrustBundleProjection`、`PodCertificateRequest`）和 `certificates.k8s.io/v1beta1`。上游的文档写的是 kind 和 GKE，没有 K3s | Verified by source [O5]。在带这些 gate 的 K3s v1.37.2+k3s1 上，它装上并运行了：Verified by local probe [O15] |
| arm64 | 镜像为 amd64 和 arm64 发布；arm64 的运行过 | Verified by source [O6]，Verified by local probe [O15] |
| 安装方式 | **没有 Helm chart**。安装器 `ate-setup` 要从仓库的检出目录用 Go 构建，它应用 Kustomize 清单；发布包里只有 `kubectl-ate` 插件。这不符合本仓库 "官方 chart，固定版本" 的模式 | Verified by source [O7]，Verified by local probe [O15] |
| 依赖 | PostgreSQL（自带清单，请求 1 Gi）、用于快照的对象存储（S3 或 GCS；kind 的 overlay 自带一个）、它自己的 Pod 证书控制器。**它不需要 kagent，不需要单独安装的 Agentgateway，也不需要外部身份提供方** | Verified by source [O8] |
| 资源占用 | 不算它自带的遥测栈是 12 个 Pod；空闲时使用约 290 Mi，带一个 worker Pod 时内存请求 2.3 Gi | Verified by local probe，空闲，一个 actor [O16] |
| 沙箱 | `ActorTemplate`（镜像按 digest 固定）做一次快照；actor 从快照创建，第一次使用时恢复。恢复用了 0.7 到 1.1 s；actor 运行在 gVisor 下 | Verified by local probe [O17] |
| 出口策略 | actor 的所有 TCP 都从出口网关出去。没有 `EgressPolicy` 时一切都被拒绝：HTTP 得到 `403`，域名得到 NXDOMAIN，其他 UDP 被丢弃。规则只有放行（`http`、带拦截的 `https`、`tls_passthrough`）。策略按 actor 设置；默认不套用任何策略 | Verified by source [O9]；默认拒绝：Verified by local probe [O18] |
| 遥测 | OpenTelemetry 的 trace、指标和日志，带 `ate.*` 属性。默认头部采样（控制面 10%，router 1%），跟随父级。上游说 actor 级别的关联在路线图上，还没有做 | Verified by source [O10] |
| 与 Agentgateway | 入口 router 和出口网关各自可以是 Envoy（默认）或 Agentgateway；Agentgateway 的 overlay 固定在 `v1.7.0`，正是我们固定的版本。它按配置文件独立运行 Agentgateway，而不是通过本仓库安装的 Gateway API 控制器。出口的 overlay 没有设置链路追踪策略 | Verified by source [O11]；以 Agentgateway 作为数据面运行过：Verified by local probe [O15] |
| 作为 MCP 网关 | Substrate 不做这件事。在 keynote 里，那是 Agentgateway 的第三个角色，与 Substrate 分开 | Verified by source [N48, O1] |
| kagent | kagent 是另一个使用 Substrate 的项目。**kagent v1.0.1 已经作为 `full` profile 的可选步骤固定下来，它声明自己依赖 Substrate v1.0.0**。设计那个步骤时并不知道这一点 | Verified by source [O12] |

## 3. 各变体

- **V0** 是 pull request 4 的那套栈，不做改动。
- **V1** 保留每一层的项目，就地补上缺口。
- **V2a** 加入 Substrate 来做沙箱管理和出口，保留 DeepSeek Harness 作为 agent 循环。
- **V2b** 加入 Substrate，并让 kagent 成为 agent 循环，和 keynote 里一样。
- **V3** 是单独的一项替换，可以和上面任何一种组合：更新的 vLLM-Omni。

### V0：pull request 4 的现状

trace 按时间拼接。演示应用自己的调用留在请求的 trace 里；harness 发起的每一次模型调用和工具调用，在网关处都是一条单独的 trace；大屏按时间戳把它们对齐，只有在只有一个任务运行时才是精确的 [N45]。见 [`demo.md`](demo.md) 第 10 节。

### V1：就地补上缺口

| 缺口 | 补法 | 补回了什么 | 状态 |
| --- | --- | --- | --- |
| 1，harness | 演示应用为每个任务开一个 span，并在 harness 接受静态请求头的两个地方，即模型 provider 和每个 MCP server，带着 `traceparent` 请求头启动该任务的 harness 会话。这样该任务在网关上的每个 span 都以这个任务的 span 为父 | 一个请求就是一条 trace。任务 span 之下是平铺的：harness 自己的各轮不是 span | 写下这段时是 Inferred；**之后运行过：Verified by local probe** [P1, P2]。它需要每个任务一个 harness 运行时，而不只是一个会话：请求头在运行时启动时就固定了 [P3] |
| 1，演示应用 | 演示应用反正是新代码，它为自己发起的调用创建 span：转写、图像编辑、PowerContext | 这些跳在同一条 trace 里 | Inferred [O27]；只有设计，什么都没写 |
| 2，vLLM-Omni | 在 v0.30.0 上没有办法。网关围绕这次调用的 span 给出耗时。见 V3 | - | Verified by source [N40] |
| 3，OpenSandbox | 没有可以打开的开关：上游把分布式链路追踪排除在范围之外。网关的 `tools/call` server span 给出工具的耗时和名字 | - | Verified by source [N41]，Verified by local probe [N34] |
| 2 和 3，自动插桩或 sidecar | 用 OpenTelemetry agent 包住 vLLM-Omni 或 OpenSandbox 的进程，意味着要为两者构建自定义镜像。没有进一步研究；这样要多做两次镜像构建，换来的只是已经有计时的跳内部的 span | - | **Unknown** [O30] |
| 4，被拦下的出站请求 | 给现有的 Agentgateway 加第二个监听器，作为沙箱的 HTTP 代理（沙箱里的 `http_proxy`），只给允许的目的地配置路由。发往其他任何地方的请求由网关应答：`404`、一行日志和带 `reason="NotFound"` 的 `agentgateway_requests_total`，并带有请求的 trace id。`NetworkPolicy` 仍然负责强制执行，并额外允许沙箱访问那个监听器 | 拦截成为网关做出的决定，有指标、日志和 span。**按验证过的情况，只适用于明文 HTTP**：经那个监听器的 HTTPS 请求（`CONNECT`）得到 `405`，所以它被拒绝并被计数，但无法放行。网关的 API 还有 CONNECT 前端模式和 `dynamicForwardProxy` 后端，没有试过 [N13] | 网关的行为：**Verified by local probe** [O26]。在 gVisor 下的 OpenSandbox 沙箱里、配合改过的策略：写下这段时是推断，**之后运行过：Verified by local probe** [P10 to P15] |

V1 补不回来的：沙箱内部和图像模型内部的 span、作为 span 的 harness 各轮，以及能归到沙箱身份上的出口决定（网关看到的是源地址，不是名字）。

### V2a：用 Substrate 管沙箱和出口，保留 harness

Substrate 取代 **OpenSandbox**（server、controller、MCP server）、**基于 `NetworkPolicy` 的出口设计**，以及为沙箱单独安装 gVisor `RuntimeClass` 的那条路径（Substrate 的 worker 镜像自带 gVisor）。harness、演示应用、PowerContext，以及作为 LLM 网关和 MCP 网关的 Agentgateway 都保留。

它还缺什么：Substrate 没有执行命令或操作文件的工具。agent 调用的沙箱工具，要么是我们自己在 actor 镜像里放的一个小 MCP server（第三段新代码；验证里用的是一个 20 行的替身），要么是单独的 [`agent-substrate/env`](https://github.com/agent-substrate/env) 服务，它还是 alpha（`v0.0.10`），没有试过 [O14, O24]。

### V2b：Substrate 加 kagent，和 keynote 里一样

在 V2a 的基础上，**kagent 取代 DeepSeek Harness** 作为 agent 循环。kagent 把每个 agent 会话运行在一个 Substrate actor 里，并有公开的遥测约定：span `invoke_agent`、`chat <model>`、`execute_tool <tool>`，默认开启 W3C 传播 [O13]。

失去了什么，直说：

- **DeepSeek Harness 作为循环**，连同当初选它的理由：中国观众熟悉它。kagent 可以承载其他运行时（它自己的、Codex、Claude，或自带镜像）；DeepSeek Harness 能否作为其中一种运行，**Unknown** [O23]。
- **给 harness 用的 PowerContext 插件**。PowerContext 只能作为 MCP 工具来访问，或者完全不用；没有研究过，**Unknown** [O23]。
- **对 OpenSandbox 的本地验证**（K、M、N 节：创建、gVisor、网关之后的 MCP server、被拦下的出站请求）。它们要换成对 Substrate 的一次验证。
- **简单**。kagent 需要 PostgreSQL [H3]，Substrate 需要 PostgreSQL 和对象存储；它们能否共用一个 PostgreSQL 没有检查过，**Unknown**。

### V3：用 vLLM-Omni v0.34.0 代替 v0.30.0

这是找到的唯一一项代价小的单组件替换。`v0.34.0`（最新版本）的 vLLM-Omni 有 tracer：span `omni.pipeline` 和 `omni.stage`，OTLP，父级取自 trace 请求头 [O29]。在固定的 `v0.30.0` 里，链路追踪被写死为关闭 [N40]。v0.34.0 的图像编辑端点是否把传入的 `traceparent` 交给那个 tracer，没有确定：图像端点的文件里没有提到链路追踪，**Unknown** [O31]。代价就是当初固定版本的理由：v0.30.0 是 llm-d v1.0.0 指南所带的版本，所以用 v0.34.0 就离开了那个组合，和 vLLM 本身的情况一样 [C2]。没有评估过其他提供图像服务的栈。

## 4. 一个请求的 trace，逐跳来看

"同一条 trace" 指这一跳的 span 带有观众请求的 trace id。

| 跳 | V0 | V1 | V2a | V2b |
| --- | --- | --- | --- | --- |
| 手机到网关到演示应用 | 同一条 trace [N33] | 相同 | 相同 | 相同 |
| 演示应用自己的步骤（队列、转写、上下文） | 只有网关的 span | 演示应用的 span 加网关的 span [O27] | 同 V1 | 应用部分同 V1；agent 的步骤是 kagent 的 span [O13] |
| Agent 循环的各轮 | 没有 [N44] | 没有；各次调用平铺在任务 span 之下 | 同 V1 | `invoke_agent`、`chat`、`execute_tool` span [O13]。Verified by source，没有运行过 |
| 模型调用：网关、EPP、vLLM | 每次调用一条单独的 trace [N45] | **同一条 trace** [O27, N36, N38] | 同 V1 | 同一条 trace，前提是 kagent 的模型客户端经我们的网关传播上下文：Inferred |
| MCP 网关处的工具调用 | 每次调用一条单独的 trace | **同一条 trace**；`tools/call` span，带工具的耗时 [N34] | 同一条 trace | 同一条 trace：Inferred |
| 沙箱内部 | 什么都没有 [N41] | 什么都没有 | Substrate 的 router span，冷启动时还有整个恢复过程：API server、节点代理、拉取快照、恢复 worker（验证里是 107 个 span）。热请求是两个 router span。actor 能收到 `traceparent`。Verified by local probe [O19] | 同 V2a |
| 图像编辑 | 网关的一个 span [N40] | 网关的一个 span，加演示应用的 | 同 V1 | 同 V1 |
| 加上 V3 | | 如果端点传播上下文，就多出 `omni.pipeline` 和 `omni.stage` [O29, O31] | 相同 | 相同 |

对 Substrate 这两列有两点说明。它的默认采样率（router 处 1%）要为演示调高，这是一个有文档的环境变量 [O10]。另外，它的 span 描述的是平台（恢复、还原、路由），不是沙箱里的代码做了什么：上游把 actor 级别的关联列在路线图上 [O10]。

## 5. 第三幕的每一次拦截怎样变得可见

| | V0 | V1 | V2a 和 V2b |
| --- | --- | --- | --- |
| (a) 限流 | Agentgateway 的本地限流：给客户端返回 `429`，带 `reason="RateLimit"` 的 `agentgateway_requests_total`，被采样时有一个 span [N20] | 不变 | 不变。Substrate 不参与 |
| (b) 被拦下的出站请求，强制执行 | 由 K3s 的控制器执行的 `NetworkPolicy` [N21] | `NetworkPolicy`，不变 | Substrate 的出口网关（在我们这里是 Agentgateway），默认拒绝 [O18] |
| (b) 沙箱看到什么 | 连接被拒绝，或者域名解析超时 [N22] | 经代理的 HTTP 在几毫秒内得到 `404 route not found`；其他情况同 V0 [O26] | 对地址是 `403 Forbidden`，对域名是 NXDOMAIN [O18] |
| (b) 屏幕读取什么 | 失败的工具结果 [N22] | 网关在 egress 监听器上带 `reason="NotFound"` 的计数器，以及该请求带主机名的日志行和 span [O26] | 网关的日志行，其中写明 actor 和原因：`http.status=403`、`reason=Authorization`、`ate.actor.name`、`error="actor egress policy denied: ..."` [O18]。在它出厂的安装形态下，那个网关的计数器和 span 是否可用，没有确定 [O20, O21] |
| (b) 台上如实的说法 | "网络策略把它丢弃了" | "网关拒绝了它，后面还有网络策略兜底" | "出口网关拒绝了这个沙箱的请求" |
| (b) 安全的演示安排 | 所有变体里都不变：目标是保留的名字或地址，不上传任何东西（[`demo.md`](demo.md) 第 10 节） | | Substrate 不记录被拒绝的域名（"Nothing logs the denied name" [O9]），所以演示用的目标应当是一个字面地址 |

## 6. 各变体的代价

| | V0 | V1 | V2a | V2b | V3（附加项） |
| --- | --- | --- | --- | --- | --- |
| 增加的组件 | - | 没有。现有网关上多一个监听器和一条路由 | Substrate（12 个 Pod）、PostgreSQL、一个对象存储 | 同 V2a，外加每个 profile 里的 kagent 及其 PostgreSQL | 没有 |
| 去掉的组件 | - | 没有 | OpenSandbox、沙箱的 `NetworkPolicy`、为沙箱安装 gVisor/Kata 的步骤 | 同 V2a，外加从请求路径上去掉 DeepSeek Harness SDK | - |
| 新代码 | 演示应用、摄像头工具 | 同样的两段。演示应用多了创建 span 和注入请求头（很小） | 同样的两段，外加 actor 镜像里的一个沙箱工具 server，除非采用 `env` [O24] | 摄像头工具；演示应用缩减为页面、队列和投票，但给 kagent 写 agent 定义是新工作 | - |
| 安装模式 | Chart | Chart | 从检出目录用 Go 构建的安装器；K3s 启动时设置集群 feature gate [O5, O7] | 同 V2a | 镜像 tag |
| Local 内存（16 GB） | 15.5 GiB，开启链路追踪时 15.75 | 不变 | 按上游的值，请求量约 +0.75 GiB（PostgreSQL 1 Gi，节点代理 128 Mi，对比 OpenSandbox 的 server 和 MCP server 共 384 Mi）：**关闭链路追踪时约 16.25 GiB，开启时 16.5，超过 16 GiB**。只有削减 PostgreSQL 的请求量才放得下；它空闲时用了 51 Mi。Inferred [O32] | V2a 加上 kagent，而 Local 目前不带 kagent。没有估算：**Unknown** | Local 没有 vLLM-Omni |
| Cloud GPU 预算 | 48 GiB 中的 43 GiB | 不变 | 不变（不用 GPU） | 不变 | v0.34.0 配 FLUX.2 klein 的显存用量：Unknown，v0.30.0 也已经是这样 [L9] |
| 与固定版本的兼容性风险 | 已知的缺口 G1 等 | 没有新的 | K3s 上的 Kubernetes feature gate（运行过一次 [O15]）；同一版本的两套 Agentgateway 并存，一套由我们的控制器管理，一套独立运行：Unknown [O22]；一个发布 1.0 才三周的项目 | 同 V2a，外加 kagent 1.0.1 对接我们的网关、模型路由和 Qwen3-4B [H4] | 离开 llm-d 指南里的组合 [C2] |
| 需要重新验证的 | - | 带 `traceparent` 请求头的 harness（和 L17 一起，即 agent 循环的第一次运行）；从 gVisor 沙箱访问代理监听器 | K、M、N 节里所有涉及 OpenSandbox 的内容：经 MCP 网关的沙箱工具、并发、创建和销毁时间、演示用的拦截；Substrate 在 x86_64 上以及与我们的栈并存 | 同 V2a，外加 kagent 上的整个 agent 循环 | 带链路追踪的图像编辑路径；再做一次 L9 |

## 7. 验证里运行了什么

两次都在负责人的 Mac Mini（arm64）上，在一次性的 OrbStack 虚拟机里进行，事后连同验证产生的每个文件和缓存一起删除。不用云资源，不产生花费，不做任何系统级安装。

**Substrate（虚拟机 `ail-probe-v3`）**。带三个 feature gate 的 K3s v1.37.2+k3s1；Substrate v1.0.1 用从该 tag 构建的 `ate-setup` 安装，使用 Agentgateway 数据面和 gVisor 沙箱类别。

| 步骤 | 结果 | 行 |
| --- | --- | --- |
| 安装 | 只有用安装器的 `--kind` 模式才成功，这个模式还会安装一个对象存储和一套遥测栈（Collector、Jaeger、Prometheus）。不用它时，安装器要求提供 Google Cloud 的 service account。15 个 Pod 处于 Running | O15 |
| 内存 | Substrate 自己的 Pod 空闲时使用约 290 Mi，加上它的遥测栈约 500 Mi；请求量 2304 Mi | O16 |
| 一个 actor | 一个带小型 HTTP 命令执行器的模板；快照约 30 s 就绪；第一个请求在 1.07 s 内恢复了 actor，并从内核 `4.19.0-gvisor` 应答；第二个 actor：创建 0.30 s，恢复 0.68 s | O17 |
| 没有策略时的出口 | `wget http://1.1.1.1/` 得到 `403 Forbidden`；域名得到 `bad address`。出口网关在日志里记录了这个决定，带有 actor 的名字和原因 | O18 |
| Trace | 一个带 `traceparent` 发出的请求，是一条贯穿 router、API server、节点代理、快照插件和 worker 的 trace；actor 收到了 `traceparent` | O19 |

**没有运行过的**：放行规则或凭据注入、挂起、microVM 类别、kagent、`env` 服务、我们自己的栈与 Substrate 并存、经我们的网关到某个 actor 的 MCP、任何并发、x86_64。

**Agentgateway 作为正向代理（虚拟机 `ail-probe-v4`）**。K3s v1.37.2+k3s1，Agentgateway v1.7.0 取自本仓库的 chart 缓存和 values；多加一个 `Gateway` 监听器、一条给某个放行主机名的 `HTTPRoute`、一个设置了 `http_proxy` 的客户端 Pod。放行的主机返回 `200`；另一个主机返回 `404 route not found`；HTTPS 的 URL 在 `CONNECT` 上得到 `405`。日志行和 `agentgateway_requests_total` 都显示了每一种情况，前两种带有发出的 trace id [O26]。**没有运行过的**：从 OpenSandbox 沙箱内部、在 gVisor 下、带 `NetworkPolicy`，或带显式的拒绝策略。

## 8. 建议

**建议：V1**。它补上了要紧的那个缺口，即一个请求一条 trace，不增加任何组件，只是在反正要写的代码里加几行；对演示要展示的明文 HTTP 的情况，它把被拦下的出站请求变成网关做出的、带计数器的决定。它有两个未经验证的步骤（harness 携带静态的 `traceparent`，从 gVisor 沙箱访问代理监听器），可以在 P0 无论如何都需要的第一次 agent 循环运行里弄清楚。它保留了迄今做过的所有验证，也保住了 Local 的预算。

**次选：V2a**，用 Substrate 管沙箱和出口，保留 harness。它让第三幕 (b) 更有力：一个默认拒绝的出口网关，能点名它拒绝的是哪个沙箱，这正是 keynote 展示的内容。它本身**不能**补上缺口 1（harness 仍然需要 V1 的请求头），它的 trace 描述的是平台而不是 agent。目前对它不利的有：没有 chart、集群 feature gate、PostgreSQL 和对象存储、只有削减请求量才放得下的 Local 预算、一个要么是新代码要么是 alpha 服务的沙箱工具，以及一个发布 1.0 才三周的项目。

**现在不建议：V2b**。它是唯一能为 agent 自己的各轮提供 span 的变体，但它替换了本实验环境本来要展示的 harness，PowerContext 的集成也悬而未决，而依据只来自源码。

**V3** 只有在出于其他原因决定移动 vLLM-Omni 的固定版本时才值得一并采用；它对图像编辑路径的好处没有验证过。

如果负责人想要 keynote 的那套栈，胜过本实验环境原来的那套，顺序就反过来：V2b 就是那套栈，O23 和 O24 里的三个 Unknown 是首先要验证的。

## 9. 决定了什么，以及对 V1 的验证显示了什么

| # | 交给负责人的问题 | 2026-11-27 的决定 |
| --- | --- | --- |
| 1 | 选哪个变体 | **V1**。V2a 仍是次选，V2b 和 V3 是评估过的选项 |
| 2 | 采用 V1 时，让沙箱出口经过 Agentgateway 的一个监听器 | **是**。每个 profile 都这样 |
| 3 | 进一步验证 Substrate | 没有要求。它后来作为 kagent 的依赖又安装了一次（见下文），这了结了 O22 |
| 4 | `full` profile 里的 kagent 依赖 Substrate | **在 `full` 里安装 Agent Substrate**，只作为 kagent 的依赖；演示路径上的沙箱管理器仍然是 OpenSandbox |
| 5 | vLLM-Omni v0.34.0（V3） | **没有决定**。见第 10 节 |
| 6 | `versions.yaml` 里 `evaluated:` 之下的 agent-substrate | 为上游 v1.0.1（V2a 的候选）保留；`full` 安装的那个作为组件固定 |

建议 V1 时，它的两个机制都只是推断。两者在 V1 写进计划之前都验证过（`compatibility.md` P 节；一台一次性的 OrbStack 虚拟机，K3s v1.37.2，gVisor，arm64，事后删除）。

**harness 携带每个任务的 trace 上下文：可行，但有代价**。

| | 结果 | 行 |
| --- | --- | --- |
| 在 harness 的 provider 和 MCP 请求头里放 `traceparent` | 每次模型调用和工具调用都会带上；网关的 span 并入那条 trace；一个任务是一条 19 个 span 的 trace，模型服务也收到了 trace id | P1 |
| 并发的任务 | 请求头在运行时启动时就固定了；一个本想按请求变化的值并没有变化。所以要让每个任务有自己的值，就需要**每个任务一个 harness 运行时**。三个运行时里的三个任务给出了三条干净的 trace | P2, P3 |
| 这样的代价 | 每个在途任务，启动一个运行时约 1 s，运行时约占 0.55 GiB（替身模型，短对话）。最初的设计是保留一个预热好的运行时；一个运行时里的四个会话一共占 0.58 GiB | P5 |
| 后续指令 | 新的运行时从共享的 harness home 里恢复之前的会话 | P6 |
| 顺带发现的 | 接受 base URL 和请求头的 provider 在 profile `sdk` 里，不在 `sdk-minimal` 里；`sdk` 给模型提供 34 个工具。另外，在节点上而不是在 Pod 里时，每个运行时的第一轮等了 21 s，原因没有查明 | P7, P8 |
| 验证里没有的 | 真实的模型、EPP 和 vLLM、PowerContext 插件、演示应用 | P9 |

**沙箱的 HTTP 出站流量经过网关：用于拒绝是可行的；`NetworkPolicy` 仍然保留**。

| | 结果 | 行 |
| --- | --- | --- |
| 从 OpenSandbox 创建的 gVisor 沙箱里 | 放行的主机成功；其他任何主机在几毫秒内从网关得到 `403` | P10 |
| 什么显示了这次拒绝 | 状态码 `403`；`agentgateway_requests_total{listener="egress",route="inference/sandbox-egress-deny",status="403",reason="DirectResponse"}`；一行带 `http.host` 和 `http.path` 的日志；一个 span，当请求带有上下文时并入工具调用的 trace | P11, P16 |
| HTTPS | `CONNECT` 默认得到 `405`。把 CONNECT 也交给路由之后，得到同样的 `403`。这种方式无法放行它：网关会转发 `CONNECT`，而不是建立隧道 | P12, P13 |
| 不是 HTTP，或者绕过代理 | 根本到不了网关；`NetworkPolicy` 拒绝它，任何地方都不留痕迹 | P14 |
| 还需要 `NetworkPolicy` 吗 | **需要**。没有它，沙箱直接访问到了互联网。它现在只开放一个端口，即监听器的端口 | P15 |

**这会改变建议吗？不会**。两个机制都做到了 V1 需要的事。有两点比建议里说的弱，现在已经写进计划：每个任务一条 trace 的代价是每个任务一个 harness 运行时，这在 Local 里意味着一次只能运行一个任务（`deployment-options.md` 第 3 节）；网关能拒绝 HTTPS，但不能放行它，而演示用不到这一点。如果用上真实的模型之后，每个任务一个运行时被证明太重，V1 仍然能提供的是出口这一半，以及最初设计里按时间对齐的 trace。

## 10. 仍未定的事项

| # | 决定 | 建议 | 每种选择改变什么 |
| --- | --- | --- | --- |
| 1 | **为了 tracer 把 vLLM-Omni 升到 v0.34.0（V3）吗？** | **不升，不能只为了链路追踪**。只有固定的版本因其他原因移动时才一并采用 | 如果升：图像编辑内部可能出现 `omni.pipeline` 和 `omni.stage` span [O29]。之前要重新检查的：图像编辑端点到底是否把传入的 `traceparent` 交给 tracer [O31]；18 GiB HAMi 配额下带 FLUX.2 [klein] 的 `/v1/images/edits`，两个版本下都未知 [L9]；它是否仍然符合 llm-d v1.0.0 指南里的 serving recipe，那里带的是 v0.30.0 [C2]；镜像 tag 及其 CUDA 基础镜像与固定的驱动是否匹配 [C9, C10]；清单里的参数，包括用哪个参数或变量打开它的链路追踪，要在该 tag 处读，不要猜 |
| 2 | Local 里每个任务一个运行时的情况下的并发 | **2026-11-28 已决定：一次一个任务**；并发在 Cloud 里展示 | `deployment-options.md` 第 10 节第 11 项 |
| 3 | `full` 为 kagent 安装哪个 Agent Substrate | **2026-11-28 已决定：kagent 的 fork，版本 v1.0.0**，节点代理只在控制节点上 | `design.md` 第 3.10a 节 |

## 11. 本文里的每一个 Unknown

| 行 | Unknown | 由什么来了结 |
| --- | --- | --- |
| N13 | Agentgateway 的 CONNECT 模式和 `dynamicForwardProxy` 后端，它们可以把 V1 的 egress 监听器扩展到 HTTPS | 只有把决定 2 推进到明文 HTTP 之外时才需要 |
| O20 | 在 Substrate 的安装里，被拒绝的出站请求是否表现为一个 span（它的 Agentgateway 出口配置没有设置链路追踪策略） | 给那份配置加上链路追踪，在一次拒绝之后读 trace |
| O21 | 在 Substrate 的安装里，出口网关的 `agentgateway_requests_total` 是否被抓取 | 直接在出口 Pod 上查询它 |
| O23 | DeepSeek Harness 作为 kagent 的自带运行时，或者放在 Substrate actor 里；以及那里的 PowerContext 插件 | 只有选了 V2 才需要 |
| O24 | Substrate 上的沙箱工具：`agent-substrate/env`（alpha），或者 MCP 网关之后我们自己的 server | 只有选了 V2 才需要 |
| O25 | Substrate 在 x86_64 上、有负载时、多于两个 actor 时的情况 | 只有选了 V2 才需要 |
| O30 | 给 vLLM-Omni 和 OpenSandbox 做 OpenTelemetry 自动插桩或加 sidecar | 不建议；只有想要这些跳内部的 span 时才需要 |
| O31 | vLLM-Omni v0.34.0 的图像编辑端点是否接续传入的 `traceparent` | 在该 tag 处读 `serving` 的代码路径，或者运行它 |
| - | kagent 和 Substrate 能否共用一个 PostgreSQL；V2b 下 Local 的内存 | 只有选了 V2b 才需要 |

| P9 | V1 的 trace 机制配合真实的模型、EPP 和 vLLM、PowerContext 插件和演示应用 | agent 循环的第一次运行 |

O22、O27 和 O28 已由后来的验证了结（第 9 节）。
