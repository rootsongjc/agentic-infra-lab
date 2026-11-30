---
title: 演示：照片编辑 agent 的三幕现场演示
source_hash: f8546c9d8ede26ed
---

状态：**这是一份设计，其中一个精简版本已经构建并能运行**。演示应用已有第一版（[`apps/demo`](../apps/demo/README.md)）：第一幕和第三幕在 Local 方案里可以端到端运行。图像这一步是 Azure 上的真实编辑（`gpt-image-2.5-flare`）：每次编辑同时发出三个相同的请求，采用最先返回的图片；三个请求都被拒绝或失败时，由阿里云百炼（Bailian）接手。一个舞台任务用时 17.5 到 21 s，是在一台空闲的 Mac 上用合成的测试卡测得的；2026-11-30 晚上负责人用真人照片彩排时，一个任务用时 19 到 26 s（据他本人反馈）。**自 2026-11-30 起，已实现的演示是主持人 MacBook 上的一个页面，同时投在大屏上**（负责人的决定，[`design.md`](design.md) 第 10 节）：主持人在这个页面里用浏览器的摄像头拍下会场照片（他的 iPhone 是这台 Mac 的摄像头之一），并自己选主题；页面实时显示任务真实发生的每一步、原图和结果并排、根据 trace 画出的任务各跳的时间线，以及第三幕的两个护栏控件和它们的结果。**不再有观众投票，也不再有给手机用的页面**：本文关于投票、观众手机、二维码和点击视图的内容（第 4、10、11 节以及其他地方）是当时的设计，没有实现。**舞台摄像头工具已经取消**（2026-11-28），所以本文关于摄像头工具的内容（第 6 节和第 11 节，以及其他地方的摄像头步骤）同样是当时的设计。**没有构建或没有运行过的**：第二幕、用 PowerContext 做的记忆收尾、Cloud 方案、任何真实 GPU 上的运行。**还没有做的**：在这个页面里使用真实摄像头（2026-12-01 它已经用测试卡对接真实环境跑过一次，见 [`runbook.md`](runbook.md) 的 "What was run"），以及从会场接入这条路径上的一次运行。本文其余部分是 2026-11-27 的设计，没有改动。时延都是估计值，除非 [`compatibility.md`](compatibility.md) 里有对应的行另有说明；方括号里的 ID，如 [L1]、[K9] 或 [N22]，指的就是那些行；用演示应用测得的数据在它的 README 里。本设计的网关一侧（经 Agentgateway 的工具调用、限流、公开监听器、链路追踪、沙箱经网关出站）已经写成清单，并在一次性的本地虚拟机里应用过，缺失的代码用替身代替（`compatibility.md` 的 N 节和 P 节）。它运行在哪里，见 [`deployment-options.md`](deployment-options.md)。

**这是演示设计的第二版**（负责人 2026-11-27 的决定，[`design.md`](design.md) 第 10 节）。它替换了什么，保留了什么：

| | 第一版 | 第二版（本文） |
| --- | --- | --- |
| 主线 | 一条流程：扫码、上传照片、下指令、看结果 | **约 8 分钟的三幕**：合影、观众接管、护栏。第一版的流程现在是第二幕，实质内容不变 |
| 工具调用 | harness 直接和 OpenSandbox MCP server、演示应用通信；MCP 是否经过 Agentgateway 当时未定 | **每一次工具调用都经过 Agentgateway**，由它认证调用方，并对每个工具授权 |
| agent 的工具 | 两个：`sandbox`、`edit_image` | 三个：新增舞台摄像头 |
| 可观测性 | 只有指标 | 指标加**分布式链路追踪**（Jaeger），Local 方案默认关闭。一个任务就是一条 trace：演示应用把每个任务的 trace 上下文交给 harness（第 10 节） |
| 沙箱出口 | 由 `NetworkPolicy` 封闭；被拦截的尝试只表现为一次失败的工具结果 | **经过 Agentgateway 的一个监听器**，由它拒绝，并留下状态码、计数器、日志行和 span；`NetworkPolicy` 留在它后面，负责强制执行 |
| 新代码 | 一段，即演示应用 | **两小段**：演示应用和摄像头工具 |

形式上参考的是 KubeCon + CloudNativeCon North America 2026 的闭幕 keynote（"Drone 2"）：一个现场的、看得见的场景，把各项技术串起来，并且有观众参与。它的作者描述了运行在 agent-substrate 和 kagent 上的 agent、承担三种角色的 Agentgateway（LLM 网关、出口网关、带身份提供方的 MCP 网关），以及用 OpenTelemetry 和 Jaeger 展示限流错误和每次工具调用的耗时 [N48]。agent 让无人机做了什么，那段描述里没有写 [N49]。本设计借鉴的是形式，而不是照搬：没有无人机，没有可操控的硬件，没有身份提供方；出口网关这个角色也比 keynote 里的简单：在那里它是 agent-substrate 的一部分，按身份识别沙箱 [N12]；在这里网关是沙箱的 HTTP 代理，按地址识别沙箱（第 10 节）。

第一版**取代**了更早的代表性工作负载：一个 agent 在终端里分五步构建 Kubernetes GPU 工作负载配置检查器。它用到的五项能力（推理、沙箱内执行、记忆、会话交接、并发）现在仍然都会用到；第 5 节给出了对应关系。

**已经实现的精简版演示**，放在设计之前。第一幕和第三幕在 Local 方案中运行：

![已实现的第一幕：主持人的手机、Agentgateway、演示应用与 harness、Mac 上的模型、沙箱、同时发出三个请求并带后备的图像服务商、大屏](assets/diagrams/demo-act1-zh.svg)

*Local 方案中已实现的第一幕，按一个任务的顺序（1 到 5）。底部的虚线框在下面的设计里有，但尚未实现。*

![已实现的第三幕：网关的限流、沙箱被拦截的出站请求，以及一个任务的 trace](assets/diagrams/demo-act3-zh.svg)

*已实现的第三幕：网关拒绝超出限额的点击，拒绝沙箱的上传，一个任务就是一条 trace。右侧是大屏各视图读取的内容。*

## 1. 观众看到什么

**第一幕，合影（约 1 分 45 秒）**。主讲人让 agent 看一看会场。屏幕上显示二维码，观众用手机投票选主题，例如太空或水墨画。投票结束后，agent 用台上的摄像头拍一张照片，按胜出的主题编辑，大屏上出现变了样的会场。只有一个请求，事先准备并彩排过：这是可靠的开场。

**第二幕，观众接管（约 2 分 30 秒）**。也就是第一版的流程。任何人都可以扫二维码，用自己的手机拍点什么，说出或输入一条指令，结果会出现在照片墙上。很多请求同时到来，照片墙旁边的基础设施就看得见了：哪个模型副本应答的，GPU 显存怎么分的，沙箱不断出现又消失。

**第三幕，护栏（约 2 分 15 秒）**。两次有意安排的拦截和一条 trace。

- (a) 主讲人请所有人尽可能快地点一个按钮。网关每秒只放行固定数量的请求，其余的拒绝；每部手机和大屏上都能看到被拒绝的次数在往上涨。
- (b) 一条要求把照片发到外部站点的指令。命令在沙箱里运行并失败：沙箱没有出路。屏幕上显示这次失败的尝试。
- (c) 打开第一幕那个请求的 trace：从网关经过模型和沙箱到图像模型，每一跳花了多少时间。

**收尾，记忆（约 40 秒）**。"把合影改得再夸张一点。" agent 接着第一幕的那张图继续，不需要告诉它是哪一张。

带时间的脚本，包括主讲人说什么、每块屏幕显示什么，在第 9 节。第一版对单一流程的五步描述，已被第二幕和第 3 节取代；第 3 节仍然给出了它的请求时序。

负责人更早提到的参考，是某次 CNCF keynote 上的现场照片演示，没有找到关于它的公开描述 [L20]。

## 2. 组成部分

```mermaid
flowchart LR
  subgraph audience
    PH[Phone page]
    BS[Big-screen page]
  end
  subgraph stage
    CAM[Camera tool<br/>new code, on the machine<br/>the camera is plugged into]
  end
  subgraph cluster
    GWP[Agentgateway<br/>public listener]
    GW[Agentgateway<br/>internal listener:<br/>models, /mcp]
    APP[Demo app<br/>new code]
    DSH[DeepSeek Harness<br/>agent loop, SDK runtime<br/>in the demo app's pod]
    PC[PowerContext + seekdb]
    OMCP[OpenSandbox MCP server]
    OSB[OpenSandbox]
    SB[Sandbox pod<br/>gVisor by default, Kata as opt-in]
    EPP[llm-d EPP]
    PROM[Prometheus]
    JG[Jaeger]
  end
  subgraph models
    LLM[Small model<br/>Cloud: 2x vLLM on HAMi slices<br/>Local: llama.cpp on the Mac]
    IMG[Image editing<br/>Cloud: FLUX.2 klein on vLLM-Omni<br/>Local: external API]
    STT[Speech to text<br/>Cloud: Whisper on vLLM<br/>Local: none by default]
  end
  PH -- HTTPS --> GWP
  BS -- HTTPS, WebSocket --> GWP
  CAM -- HTTPS: the frame --> GWP
  GWP --> APP
  APP --> DSH
  DSH -- model calls --> GW
  DSH -- MCP, API key --> GW
  GW -- MCP: capture_frame --> CAM
  GW -- MCP: command_run --> OMCP --> OSB --> SB
  GW -- MCP: edit_image --> APP
  APP -- images, audio --> GW
  APP -- create, fill, delete sandboxes --> OSB
  GW --> EPP --> LLM
  GW --> IMG
  GW --> STT
  DSH --> PC
  APP -- fixed queries --> PROM
  APP -- fixed queries --> JG
  GW -. spans .-> JG
```

一个 Agentgateway，两个监听器。**公开**监听器供手机、大屏和摄像头工具的上传访问；它只接受来自演示应用所在命名空间的路由。模型流量和 MCP 端点在**内部**监听器上，从外部访问不到 [N23]。

### 手机页面

由演示应用提供的单个静态页面。不用安装，不用账号。它显示哪个视图取决于主讲人进行到哪一幕，由页面的 WebSocket 推送：**投票**、**上传**或**点击**。

- **投票（第一幕）**：每个主题一个按钮。见第 11 节。
- **相机（第二幕）**：`<input type="file" accept="image/*" capture="environment">`，它会打开手机的相机应用。浏览器里不会弹出相机权限提示。
- **上传之前，在浏览器里**：把照片缩小到长边不超过 1536 px，并通过 canvas 重新编码。这样上传量降到几百 KB，并且去掉了 EXIF 数据，包括 GPS 位置。
- **指令**：一个文本框。语音输入有两种：手机键盘自带的听写（始终可用，音频不会到达本实验环境）；或者在 Cloud 方案里录一段音频送去转写。在页面里录音需要 `getUserMedia`，浏览器只允许 HTTPS 页面使用 [L21]。
- **点击（第三幕 a）**：一个大按钮和两个计数器，"已接受" 和 "被网关拒绝"。见第 10 节。
- **告知与同意**：在第一次上传之前（第 7 节）。
- **之后**：排队位置、进度步骤、结果、一个后续指令输入框，以及 "删除我的图片" 按钮。

### 大屏页面

一个页面，由主讲人用带 token 的 URL 打开。主讲人用键盘在各个视图之间切换；每个视图的数据都来自同一个 WebSocket。

| 视图 | 用在 | 显示 |
| --- | --- | --- |
| **投票** | 第一幕 | 二维码，每个主题一根实时增长的柱子，票数，然后是胜出者 |
| **舞台** | 第一幕、收尾 | 舞台任务的各个步骤（摄像头、沙箱、图像模型）随发生随显示，然后是全屏的图片，标注 "AI-edited" |
| **照片墙** | 第二幕 | 照片墙，最新的在前，每张图带着它的指令和 "AI-edited" 标注；旁边是下面的基础设施面板 |
| **护栏** | 第三幕 a、b | 左边：点击计数器和当前生效的限额。右边：出站尝试、它的命令和网关的应答（`403`），网关的出站拒绝计数器在上涨，而接收端的计数器停在零 |
| **Trace** | 第三幕 c | 一个请求的瀑布图，也就是一条 trace：每一跳一行，条形按比例，耗时以毫秒计（第 10 节） |

每个面板都写明自己的数据来源；在当前方案里没有来源的面板会如实说明，而不是显示假数据。

| 面板 | Cloud 的来源 | Local |
| --- | --- | --- |
| 投票统计 | 演示应用（内存中） | 相同 |
| 哪个副本应答 | llm-d EPP 的 `llm_d_epp_scheduler_attempts_total`，按端点；vLLM 的 `vllm:request_success`，按 Pod | 只对模拟池显示，标注 "simulated backends"。真实的模型是 Mac 上的一个进程 |
| GPU 显存划分 | HAMi 的 `hami_vgpu_memory_used_bytes` 和 `hami_vgpu_memory_limit_bytes`，按容器 | **"Not available in Local: no NVIDIA GPU."** |
| 沙箱的创建与销毁 | 命名空间 `opensandbox` 里的 Pod（kube-state-metrics，或演示应用自己的 watch） | 相同 |
| 队列和各阶段耗时 | 演示应用 | 相同 |
| 被接受的点击 | 演示应用：到达 `/api/tap` 的请求 | 相同 |
| 被拒绝的点击 | Prometheus：`agentgateway_requests_total`，其中 `route="demo/demo-tap"`、`status="429"`、`reason="RateLimit"` [N19]，每 5 s 抓取一次；另外实时显示各手机自己数到的拒绝次数之和，标注 "as seen by phones" | 相同 |
| 被拦截的出站 | Prometheus：`agentgateway_requests_total`，其中 `listener="egress"`、`route="inference/sandbox-egress-deny"`、`status="403"` [P11]，每 5 s 抓取一次；实时显示这次尝试的工具结果，里面带着网关的 `403` 和它的消息；任务 trace 里被拒绝请求的 span；演示应用里接收端点的命中计数器 | 相同；span 只在 `TRACING=on` 时有 |
| Trace | 经演示应用访问 Jaeger 的查询 API [N28] | 开启链路追踪（`TRACING=on`）时相同。Local 默认关闭：这时显示演示应用自己的各阶段耗时，标注 "timings measured by the demo application, not a trace" |

"这张图是由副本 B 应答的" 这种逐请求的归属，在第一版里是一个未决点。网关的日志和 span 上有一个字段可以用：`inferencepool.selected_endpoint` [N35]；但还没有在运行中的系统里见到过它。在见到之前，上面的计数器给出的是一段时间内的分布，而不是某一张图的归属。

- **主讲人的控制项**：下一个视图；开启和关闭投票；启动舞台任务；启动出站演练；暂停接收；批准或拒绝一张被扣留的图片；清除全部内容。
- **二维码**，带一个简短的活动码，主讲人可以更换。

### harness 现在放在哪里

**负责人 2026-11-27 的决定：DeepSeek Harness 就是 agent 循环，通过 SDK 嵌入，运行在集群里**（[`design.md`](design.md) 第 10 节）。

harness 原本设计为开发者 MacBook 上的终端程序。这个位置已经不合适：入口是一个 Web 应用，请求路径上没有人坐在终端前。harness 本身仍然合适。它提供 SDK 模式（"serve SDK clients over stdio JSON-RPC"）和一个 Python SDK，SDK 里打包了 Linux x64 和 arm64 的运行时 [L16, L30]。

使用方式：

- 演示应用导入 SDK（`deepseek-harness-sdk`）。SDK 把打包的 `dsh` 运行时作为演示应用的子进程启动，就在演示应用的 Pod 里。没有单独的 harness Deployment。
- **每个任务一个运行时进程**（由负责人 2026-11-27 关于链路追踪的决定推出；第 10 节）。演示应用启动它时带一个 profile 补丁，把该任务的 `traceparent` 放进模型 provider 和 MCP server 的请求头里，任务结束时关闭它。请求头在运行时启动时就固定了，所以一个运行时不能用两个 trace id 服务两个任务 [P3]。在验证里，一个运行时启动约 1 s，任务运行期间占用约 0.55 GiB [P5]。在最初的设计里，是保留一个运行时并复用。
- 每个观众会话对应一个 harness 会话；后续指令之所以能接着做，靠的就是会话 id。后续指令是一个新任务，因此也是一个新的运行时：它从 Pod 卷上的 harness home 恢复会话，那是之前的运行时写下的 [P6]。
- harness 经 Agentgateway 调用模型，经 Agentgateway 的 MCP 端点调用它的三个工具（一个 Streamable HTTP URL，请求头里带一个静态密钥 [N15]），并用 PowerContext 做记忆。在第一版里，它的工具是两个它直接访问的 MCP server。
- 它要按无人值守、多租户的场景来配置：不带自己的 shell 或文件工具（只有第 3 节的三个工具；见下面的注意事项），在 Pod 的卷上有它自己的 harness home，并且关闭默认向 DeepSeek 上传会话日志事件的行为 [L25]。

**已知的注意事项，要在真实硬件上检查**（也就是 `design.md` 里的风险 R18 到 R21）：

| 注意事项 | 已知情况 | 如何检查 |
| --- | --- | --- |
| 固定的版本 | 2026-11-27 决定：固定的是 SDK `deepseek-harness-sdk==0.2.2rc2`，它打包了运行时 `0.2.2rc2` [L30]，因为能跑起来的就是它。它替换了 CLI 的固定版本 `0.2.2-rc.1`，后者没有发布对应的 SDK。引用的 harness 文档已在 `rc.2` tag 上重读过 [L34]；运行时是从这个 tag 构建的，这一点是推断 [L31] | agent 循环的第一次运行 |
| PowerContext 插件 | **未知，并且在固定版本时就接受了这一点**。PowerContext 1.6.0 的文档只说明它的插件针对 CLI `0.2.2-rc.1` 验收过，并说不要据此推断支持其他版本（`compatibility.md`，G8）。固定的 SDK 运行时，以及 SDK 的最小 profile（它省去了基础 profile 的一部分 [L17]），都没有任何依据覆盖 | 把插件装进 SDK 的 harness home；运行 `/pc doctor` 或等价的检查；写入并读出一条记忆 |
| 启动时间和内存 | **测过一次，用的是替身模型和只有一个工具的对话** [P5]：启动约 1 s；空闲时常驻 0.3 GiB，第一个会话之后约 0.55 GiB；一个运行时带四个并发会话是 0.58 GiB。按每个任务一个运行时计算，每个进行中的任务约 0.55 GiB，超过了 Local 预算为整个应用预留的 256 Mi（`deployment-options.md` 第 3 节）。带图片的真实对话会有所不同 [L32] | 在 agent 循环的第一次运行里，用真实的模型和真实的提示词再测一次 |
| 它自带的 shell 工具 | SDK 的最小 profile 包含本地执行，并固定为完全访问；上游说要在一次性的检出目录或容器里运行它 [L33]。本设计希望 agent 只有第 3 节的三个工具。能否通过 profile 补丁去掉本地执行，没有检查过。在检查之前，harness 的 shell 运行在演示应用的 Pod 里，和应用的凭证在一起 | 阅读运行时所在 tag 的 bundle 参考文档；尝试一个 profile 补丁。如果去不掉，就把运行时放进它自己的、锁紧的容器里运行 |
| 是否适合这个任务 | 一个面向编码的 harness，比 "用三个工具规划一次图片编辑" 要重。它的循环配上 Qwen3-4B 能否按顺序选对工具，是未知的 [L18]；它能否按网关给出的名字找到这些工具，也是未知的 [N16] | 让一组固定的指令走一遍循环 |
| 链路追踪 | harness 不产生 trace span，也不传递它自己的 trace 上下文 [N44]。但它会发送配置给它的静态请求头，所以演示应用给每个任务的运行时一个 `traceparent`，网关随后把该任务的每一次模型调用和工具调用都放进这个任务的 trace。跑过一次，用的是替身模型 [P1, P2, P4] | 在 agent 循环的第一次运行里，用真实的模型和提示词 |

**这些检查失败时的后备方案**，取自当初做决定时的备选项：

| 后备 | agent 循环 | 代价 |
| --- | --- | --- |
| B | kagent，从可选提升到必经路径 | 改变分层表：harness 层消失，或者只用于开发。kagent 需要 PostgreSQL（`compatibility.md`，H3）。这里没有评估 |
| C | 在演示应用里写一个工具调用循环 | 演示里不再有 Agent Harness 层：项目将自己写这一层，而不是组合现成的。大约一百行 |

两者都需要负责人重新决定。

## 3. 工具与请求时序

### 三个工具，全部经过 Agentgateway

**已实现的情况（Local 方案里的精简版演示）：两个工具，三次调用。** 舞台摄像头工具已在 2026-11-28 取消，所以 agent 拥有的是 `sandbox_command_run` 和 `image_edit_image`，一个任务就是经网关对它们的三次调用：沙箱里的 `normalize`、`edit_image`、沙箱里的 `finish`（[`apps/demo`](../apps/demo/README.md) 的“一个任务做什么”）。在 2026-11-30 之前，清单里仍然声明着第三个目标 `camera`、它的规则和一个 Secret；它没有后端，网关会跳过它（`failureMode: FailOpen`）。这些配置已在 2026-11-30 按负责人的决定删除（[`design.md`](design.md) 第 10 节）：清单现在只有一份，各 profile 共用，声明两个目标和针对这两个工具的规则。这次删除先通过渲染和测试检查过（virtual test 的 `mcp-tools`：规则允许 agent 使用的工具正是 agent 调用的那两个，每个目标和规则条目都对得上），随后在 2026-11-30 在运行中的 Local 集群上验证过：用 agent 的密钥调用 `tools/list`，得到的正是这两个工具，并且跑通了一个任务。本节其余部分是带三个工具的设计，保持原样：它不是清单现在的内容。

**负责人 2026-11-27 的决定：所有工具调用都经过 Agentgateway**（[`design.md`](design.md) 第 10 节）。第一版留下的那个问题就此了结；当时 harness 直接访问 OpenSandbox MCP server 和演示应用。

harness 只配置了一个 MCP server：`http://inference-gateway.inference.svc.cluster.local/mcp`，`Authorization` 请求头里带一个静态密钥。在这一个端点之后，网关复用三个 MCP server，给每个工具加上所属 server 的名字作为前缀，展示给 agent 的**正好是三个工具**（[`mcp.yaml`](../components/agentgateway/manifests/mcp.yaml)）：

| agent 看到的工具 | 由谁提供 | 做什么 | 用途 |
| --- | --- | --- | --- |
| `camera_capture_frame()` | 摄像头工具，在台上的那台机器上（第 11 节） | 取一帧静态画面，上传到演示应用，返回对它的引用 | 只用于第一幕 |
| `sandbox_command_run(sandbox_id, command)` | OpenSandbox MCP server，`opensandbox-mcp` 1.2.1 | 在该任务的沙箱里运行一条命令 | 所有用普通代码处理图片字节的工作：解码上传的文件、检查并规范化，以及对结果做收尾（标签、缩略图） |
| `image_edit_image(prompt)` | 演示应用 | 请图像模型编辑会话的当前图片；应用把请求转发到 Agentgateway 的 `/v1/images/edits`（这是设计；已实现的做法是应用自己调用服务商，见下面的“图像编辑”） | 编辑本身 |

网关是怎么做到的，以及依据：

- **声明**。一个带三个 MCP 目标的 `AgentgatewayBackend`，内部监听器上一条指向 `/mcp` 的 `HTTPRoute` [N1]。到每个 server 的传输都是 Streamable HTTP；Kubernetes API 里没有 stdio 目标 [N2]，所以 OpenSandbox MCP server 作为网络服务运行，而不是像最初的设计那样作为 harness 的子进程。
- **认证**。Agentgateway 自带的 API 密钥检查，密钥放在一个 Secret 里。没有身份提供方 [N4]。不带密钥时网关返回 401 [N6]。
- **逐工具授权**。一条针对工具名和 server 的规则。OpenSandbox MCP server 提供 21 个工具，其中包括创建、列出和终止沙箱；agent 从中只得到 `command_run`，别的都没有。规则之外的工具不会出现在工具列表里，对它的调用会被拒绝 [N5, N6]。有两个密钥，对应两个角色：`agent` 给 harness；`operator` 给演示应用在第三幕里按脚本进行的演练，它可以在沙箱里运行一条命令，仅此而已。
- **两类 server 都适用**。在一次验证里，OpenSandbox MCP server 和集群外的一个小型自定义 server 都通过同一个 backend 提供了服务，还没写的那两个用替身代替 [N8, N9]。
- **是强制执行的，不只是配置**。一条 `NetworkPolicy` 只允许网关的代理 Pod 访问 OpenSandbox MCP server 和演示应用 [N14]。沙箱的 `NetworkPolicy` 没有变：MCP server 所在的命名空间本来就是它放行的。

仍然未知的：harness 作为这个端点的客户端，由 Qwen3-4B 在带前缀的名字里做选择 [N16]；Cloud 方案里的摄像头目标 [N11]。有三个限制需要知道：

- **静态密钥标识的是 agent，不是任务**。规则没法表达 "只能用这个沙箱"：一个被诱导的 agent 如果知道别的任务的沙箱 id，就可以指名那个沙箱。沙箱 id 是随机的，只存在几秒钟；生命周期类的工具是隐藏的。要做到每个任务一个凭证，就需要身份提供方，而这是有意不引入的。
- **创建和删除沙箱不是工具调用**。演示应用和以前一样，通过 OpenSandbox SDK 直接做这件事。只有 agent 决定做的事才经过网关。
- **一个挂掉的工具 server 会损失时间，但不会影响正确性**。backend 被设置为跳过失败的 server。在验证里，拒绝连接的 server 没有任何代价，但不应答的 server 会让每次会话开始或列出工具时多花 10 s [N10]。

小模型只处理文本。它从不看照片。它把指令，加上 PowerContext 记住的会话内容，变成一条精确的编辑提示词，并决定调用哪些工具。大屏上也会写明这一点：agent 负责规划，图像模型负责看。出于同样的原因，工具从不把图片字节返回给 agent：摄像头工具返回一个引用，图片本身直接传给演示应用（第 11 节）。

### 一个观众任务的时序（第二幕）

```mermaid
sequenceDiagram
  autonumber
  participant P as Phone page
  participant G as Agentgateway
  participant A as Demo app
  participant S as Speech model
  participant H as DeepSeek Harness (SDK)
  participant C as PowerContext
  participant E as llm-d EPP
  participant L as Small model
  participant M as OpenSandbox MCP server
  participant O as OpenSandbox
  participant K as Sandbox pod (gVisor)
  participant I as Image-editing model
  participant B as Big-screen page

  P->>G: POST /api/jobs (public listener, multipart: photo, text or audio)
  G->>A: HTTP (rate limit applied at the gateway)
  A-->>P: 202 job id, queue position
  A--)B: WebSocket: job queued
  opt audio clip (Cloud)
    A->>G: POST /v1/audio/transcriptions
    G->>S: HTTP
    S-->>A: text
  end
  par while the agent plans
    A->>O: create sandbox (HTTP, API key)
    O->>K: BatchSandbox, pod with the RuntimeClass of the selected runtime
    A->>O: upload the photo into the sandbox
  and
    A->>H: run(instruction, session id, sandbox id) (stdio JSON-RPC)
    H->>C: prepare context for this session (HTTP, bearer token)
    C-->>H: earlier instructions, prompts, current image id
    H->>G: POST /v1/chat/completions with tools
    G->>E: which replica? (gRPC ext-proc, Cloud)
    G->>L: HTTP
    L-->>H: tool call: sandbox_command_run(normalise)
  end
  H->>G: MCP tools/call sandbox_command_run (API key)
  G->>M: MCP (allowed by the tool rule)
  M->>O: run command
  O->>K: execd: decode, validate, resize
  K-->>H: ok, image facts
  H->>G: chat completion (tool result)
  G->>L: HTTP
  L-->>H: tool call: image_edit_image("...")
  H->>G: MCP tools/call image_edit_image
  G->>A: MCP
  A->>G: POST /v1/images/edits (multipart)
  G->>I: Cloud: vLLM-Omni pod. Local: external API over HTTPS
  I-->>A: edited image
  A->>O: put the result into the sandbox
  H->>G: MCP tools/call sandbox_command_run (label, thumbnail)
  G->>M: MCP
  K-->>A: final image and thumbnail
  H->>C: store the turn: instruction, prompt, image id
  H-->>A: done
  A->>O: delete sandbox
  A--)B: WebSocket: result, stage timings
  A-->>P: result (polling or WebSocket)
```

### 舞台任务的不同之处（第一幕和收尾）

舞台任务就是同样的任务，只是由主讲人而不是手机发起，并且最前面多一次工具调用：

1. 投票结束。演示应用根据胜出的主题生成指令（第 11 节）："Take a picture of the room with the stage camera, then put everyone on the Moon."
2. 它创建任务和任务的沙箱，并运行 harness。
3. 模型的第一次工具调用是 `camera_capture_frame`。网关把它转发给台上的摄像头工具。工具取一帧，经公开入口上传到演示应用，也就是观众照片走的那个入口；应用把它放进任务的沙箱并应答；工具返回 `{image_id, width, height}`。
4. 从这里开始，时序就和上面一样：在沙箱里规范化、编辑、收尾。
5. 收尾（"把合影改得再夸张一点"）是舞台会话里的一条后续指令：不调用摄像头，当前图片来自记忆。

摄像头失败时，任务从主讲人上传的一张照片继续；见第 12 节。

关于各跳的说明：

- **公开入口**。演示应用通过同一个 Agentgateway 发布，是它自己那个监听器上的普通 `HTTPRoute`，所以所有流量都由一个组件终结并限流 [L2, N23]。
- **语音**。Agentgateway 把 `/v1/audio/transcriptions` 当作模型流量 [L1]；在 Cloud 方案里它去往 vLLM 上的 Whisper [L3]。
- **EPP 这一跳只在 Cloud 里有**。在 Local 方案里，小模型是单个外部后端 [K12]；EPP 在另外那个模拟网关上演练。
- **每个任务一个沙箱**。任务开始时创建，结束时删除，所以观众能看到沙箱来来去去。上传的文件第一次被解码是在沙箱**里面**：解析不可信的图片，正是沙箱该干的活。沙箱没有网络出口（它所在命名空间上的 `NetworkPolicy` [M7]）；图像模型由演示应用调用，而不是从沙箱里调用。
- **图像编辑**在两种方案里都经过 Agentgateway [L1]。在 Local 方案里，服务商的密钥由网关持有；演示应用和沙箱都看不到它。**暂时不是这样**（负责人 2026-11-29 的决定）：使用服务商适配器时，密钥由演示应用持有，并由它自己调用服务商（[`design.md`](design.md) 第 10 节）。Local 方案的服务商是 Azure（`gpt-image-2.5-flare`），Azure 拒绝或失败时由阿里云百炼（Bailian）接手；两者都对照片本身做编辑。
- **`image_edit_image` 会两次经过网关**：一次是对演示应用的工具调用，一次是应用发出的模型调用。负责人的决定点名的是摄像头工具和沙箱工具；本设计让第三个工具也走同样的路，这样 "每一次工具调用都在网关上认证、授权并记入 trace" 这条规则就没有例外。应用在它自己的一个端口上提供这个工具，没有任何公开路由指向这个端口 [N24]。
- **记忆**。像 "再夸张一点" 这样的后续指令没有宾语。harness 向 PowerContext 要这个会话的上下文，拿回上一条指令、当时用的提示词和当前图片的 id，模型据此写出新的提示词。说白了：单是 "当前图片" 这个指针，放在 cookie 里就行。PowerContext 之所以在路径上，是因为跨轮次、跨设备地携带意图正是它的职责，而实验 3 要测量的也是这个。PowerContext 自己需要哪些生成模型和嵌入模型，还没有定论（`compatibility.md`，G13）；如果它需要一个这套栈里没有的嵌入模型，后备做法是通过它的 HTTP API 确定性地存取每一轮的记录 [L19]。

## 4. 访问方式、限额与时延

### 观众如何访问

手机用的是移动数据或会场 Wi-Fi，所以页面需要一个它们访问得到的 URL；如果页面要录音，还需要 HTTPS [L21]。对外发布的只有网关的**公开监听器**（端口 8080），别的都不发布。

| | Cloud | Local |
| --- | --- | --- |
| 公开 URL | 需要。`design.md` 目前什么都不对外发布，所以这是一处改动：要么从集群向外建隧道，要么在 `cp-0` 上开一个公开监听器，配域名和证书 | 从 Mac 或某个 Pod 建隧道。Mac 在 NAT 之后 |
| 仅限会场局域网 | 不适用 | 只有会场 Wi-Fi 允许客户端互访时，Mac 的局域网地址才可用，而访客网络常常禁止互访；并且是明文 HTTP，所以页面里不能录音 |
| 隧道候选 | Cloudflare Tunnel。Quick Tunnel 不需要账号，给出一个 HTTPS URL，同时进行中的请求上限为 200，并且不支持 Server-Sent Events [L22]；命名隧道需要账号和域名 | 相同 |

因此不用 Server-Sent Events：页面使用 WebSocket，以轮询作为后备。WebSocket 经 Quick Tunnel 是否撑得住，没有测试过。

**第三幕 (a) 改变了入口需要承载的量**。全场一起点击，就是持续二十秒、每秒几百个请求。Quick Tunnel 的 200 个进行中请求的上限，可能比网关的限额先被触及，那样做出拒绝的就是隧道而不是网关。正式演示建议用命名隧道或公开监听器；Quick Tunnel 用来试这套栈仍然够用。两种情况都没有测过。

二维码编码的是 URL 加一个简短的活动码。主讲人可以更换活动码，旧的二维码随之失效，而 URL 不变。

### 限流与排队

这一版已写成清单（[`demo-entry.yaml`](../components/demo/manifests/demo-entry.yaml)）；数字都是建议值。

- **在网关上，常设**：整个入口每分钟 30 个新任务（突发 10），作用于 `POST /api/jobs`。
- **在网关上，为第三幕 (a) 安排**：`/api/tap` 每秒 20 个请求（突发 20），全场共用一个桶。见第 10 节。
- **还没写**：网关上的请求体大小限制。
- **在演示应用里**：每个浏览器会话同时只有一个活动任务；每个会话在每场活动里的任务数有上限（建议：5）；一个有界队列（建议：30），超出后回答 "已满，请一分钟后再试"；固定的并发任务数，**Cloud：4，Local：1**（负责人 2026-11-28 的决定；此前 Local 是 2）；每个浏览器会话一票。应用从 ConfigMap `demo-limits` 读取这些数字（[`demo-limits.yaml`](../components/demo/manifests/demo-limits.yaml)；local profile 有自己的一份，值为 1），所以同时进行的任务数属于部署方案，虚拟测试可以核对它与 profile 声明的是否一致。一个任务从它的沙箱开始创建到图片交付，一直占着它的槽位；舞台任务、收尾和出站演练也和其他任务一样，要等槽位。
- **可见**：手机显示自己的排队位置；大屏显示队列长度。

### Local 方案展示不了的内容

负责人 2026-11-28 的决定：**Local 方案一次只跑一个任务，并发在 Cloud 方案里演示**。每个进行中的任务都需要自己的 harness 运行时和自己的沙箱，而 Mac Mini 的内存只够各放一个（[`deployment-options.md`](deployment-options.md) 第 3 节）。三幕在 Local 里仍然能跑；但其中下面这些部分跑不了，主讲人不应暗示能跑：

| 幕 | Local 里展示不了 | 改为展示 |
| --- | --- | --- |
| 第二幕 | **多个任务同时运行**。请求一起到达，但一个接一个地处理 | 队列：手机显示自己的位置，屏幕显示队列长度。这一幕预计有 5 到 10 张图，而不是 40 到 75 张（估计值） |
| 第二幕 | **沙箱并排出现和消失**。同一时刻只有一个沙箱 | 每个任务创建并销毁一个沙箱，依次进行 |
| 第二幕 | **真实并发负载下的副本路由**。Mac 上只有一个模型进程，同时只有一个任务，演示永远不会有两个请求可供分配 | 模拟池的路由，和以前一样标注 "simulated backends" |
| 第二幕 | **GPU 共享**。没有 NVIDIA GPU（未变） | 面板如实说明 |
| 第三幕 (a) | 没有损失：限流是网关的事，不依赖任务 | - |
| 第三幕 (b) | **演练与正在运行的观众任务并行**。演练本身是一个任务，所以要等槽位；主讲人在演练前先暂停接收 | 网关同样的拒绝 |
| 第三幕 (c) | **靠 trace 区分并发的任务**，而这正是 "每个任务一条 trace" 的用处。一次只有一个任务时，每条 trace 本来就是孤立的。并且 Local 默认关闭链路追踪 | `TRACING=on` 时：舞台任务的 trace。否则：应用自己的耗时，并有标注 |
| 收尾 | 没有损失 | - |

实验 1 的各并发档位，以及任何 "同时 N 个任务" 的说法，都是 Cloud 的结果。

### 各阶段的预期时延

都是**估计值**，除非写明了验证行。没有任何阶段在真实环境里测过。

| 阶段 | Cloud（估计） | Local（估计） | 依据 |
| --- | --- | --- | --- |
| 浏览器内缩小后的上传 | 1 到 3 s | 1 到 3 s | 几百 kB，走移动数据 |
| 摄像头取帧：拍摄、缩小、上传（第一幕） | 1 到 3 s | 1 到 2 s | 未测。Cloud 多一段从台上机器出发的隧道 |
| 语音转文字 | 1 到 2 s | 0（手机上听写） | 未测 |
| 规划，二到四轮模型对话 | 2 到 6 s | 5 到 10 s | Local：验证里带一次工具调用的一轮用了 2.4 s [K17]。Cloud 未测。舞台任务多一轮 |
| 网关在一次工具调用上的开销 | 几毫秒 | 几毫秒 | 验证里无法单独分出网关自己的部分；经它完成一次完整的 `command_run` 往返用了 0.23 s [N34] |
| 沙箱就绪（gVisor，默认） | 约 2 s（**推断** [M11]） | 约 2 s（**由本地验证确认**：镜像已在节点上时，OpenSandbox 的创建调用为 2.0 到 2.2 s [M5, N8]） | 与规划并行。立刻发出的命令可能失败，会重试 [M8] |
| 沙箱就绪，选用 Kata | 1 到 3 s（估计，未测） | **冷启动约 20 s**（由本地验证确认，嵌套虚拟化 [K9]） | 不是默认 |
| 沙箱内的步骤（规范化、收尾） | 1 到 2 s | 1 到 2 s | 未测 |
| 图像编辑 | 2 到 6 s | 5 到 20 s | 两者都未知 [L14, L15] |
| **一个观众任务，不排队** | **约 8 到 15 s** | **约 12 到 30 s**（选用 Kata 时：冷启动 25 到 35 s） | 以上各项之和；估计值 |
| **舞台任务（第一幕）** | **约 10 到 18 s** | **约 15 到 35 s** | 同上，另加摄像头步骤和一轮模型对话 |

用默认的 gVisor，沙箱约 2 s 就绪，不需要预置池：每个任务创建自己的沙箱，用完删除。选用 Kata 时，Local 那 20 秒的沙箱启动会成为主要耗时；只有这时，演示应用才保留一个小的预创建沙箱池（Local：1 个，因为一次只有一个任务），用后补充。按这些速率，系统在 Local 里每分钟大约处理 2 到 4 张图（一次一个任务），在 Cloud 里是 15 到 30 张；几百人的会场会排队，上面的上限把它变成一段看得见的、有界的等待。在第二幕的两分半钟里，Cloud 大约是 40 到 75 张图，Local 是 5 到 10 张：照片墙会被填满，而会场里的大多数人是在看，轮不到自己。要在台上把这一点说清楚。

## 5. 这个工作负载上的三个实验

[`../experiments/README.md`](../experiments/README.md) 里的实验保留各自的问题，并在演示任务上运行。细节在那个文件里；简要如下：

| 实验 | 一个 "任务" 指什么 | 第一版改了什么 | 这一版增加了什么 |
| --- | --- | --- | --- |
| 1. GPU 共享与推理路由 | 并发的演示任务发出的规划调用，同时图像编辑运行在同一块 GPU 上 | 卡上多了第三个租户。新指标：图像编辑时延，以及有编辑在运行时 LLM 的首 token 时间。并发变量变成并发任务数。所有任务共用一个系统提示词，所以前缀缓存路由能区分的东西变少了 | 直方图之外的逐请求证据：网关包住每次模型调用的 span、EPP 的调度 span 和 vLLM 自己的 span，三者在一条 trace 里对齐的地方 [N32, N36, N38]；某个请求选中的副本，前提是网关的那个字段有值 [N35] |
| 2. 安全的 agent 执行 | 每个任务一个沙箱，在不可信的上传文件上运行规范化和收尾步骤 | 启动时间现在处在观众要等的路径上，所以要报告 "沙箱给一个任务增加的时间" | 出站检查走的是 agent 的真实路径，即经网关的工具调用；拒绝是网关做出的决定，有状态码、计数器和 span [P10, P11, P16]。各运行时下工具调用的耗时可以从网关的 span 里读出 [N34]。沙箱本身没有新东西：OpenSandbox 不产生 trace [N41] |
| 3. 上下文连续性 | 第一次编辑之后的一条后续指令（"再夸张一点"），来自同一部手机，或者来自加入该会话的第二部手机 | 成功的标准是：后续指令编辑的是会话的当前图片，并且提示词带着之前的意图 | 验收规则可以对照网关为工具调用记录的内容来检查，而不是对照 harness 的对话记录；如果 PowerContext 开着链路追踪运行，它自己的 span 能给出它的指标里没有的记忆时延 [N42, N43] |

旧工作负载的五个步骤对应如下：推理（规划）、沙箱内执行（图像代码）、记忆（后续指令）、会话交接（第二台设备接着一个会话做）、并发（很多手机同时来）。

## 6. 新代码：演示应用和摄像头工具

**本项目组合现有项目，自己能少写就少写。这一版之后，要写的是两小段而不是一段，整套栈也多了一个组件（Jaeger）**。这两段之所以存在，是因为没有上游项目提供它们；两者都必须足够薄，能一口气读完。演示应用已经写出第一版，覆盖 Local 方案里的第一幕和第三幕（[`apps/demo`](../apps/demo/README.md)）。摄像头工具已在 2026-11-28 取消，没有写。

### 演示应用

它之所以存在，是因为上游没有任何东西提供 "一个手机页面、一面墙和一个队列"。

**范围之内**

- 手机页面（投票、上传和点击视图）和大屏页面（五个视图），都是静态文件，不需要框架。
- `POST /api/jobs`、任务状态、照片墙、一条 WebSocket 通道。
- 一个有界的内存任务队列，以及按会话的各项限额。
- 投票：每个会话一票，一份统计，一个胜出者（第 11 节）。
- 舞台任务，以及 `POST /api/frames`，摄像头工具或主讲人的手机把画面送到这里。
- `/api/tap`，只计数，别的什么都不做；以及出站演练和它的接收端点（第 10 节）。
- 经 Agentgateway 调用语音转文字和图像编辑。
- 通过 SDK 启动并驱动 harness，作为应用自己 Pod 里的子进程；`edit_image` MCP 工具，在第二个端口上。
- 通过 OpenSandbox SDK 创建、填充、清空和删除沙箱，第一条命令带重试（只有选用 Kata 时才有一个小的预热池）。
- 基础设施面板：一份固定的 Prometheus 查询列表和一组固定的 Jaeger 查询，转给屏幕。没有自由查询的端点。
- 它自己为任务产生的 trace span（OpenTelemetry SDK，一个标准库，开关和 PowerContext 用的是同一个可选 ConfigMap），并把任务的 trace 上下文传下去：每个任务一个 harness 运行时，启动时带一个生成的 profile 补丁，里面是该任务的 `traceparent`（第 10 节）。
- 给它创建的每个沙箱设置代理变量，指向网关 `egress` 监听器的地址（第 10 节）。
- 主讲人的控制项：视图、投票、舞台任务、演练、暂停、扣留待批准、清除。
- 按计划删除图片（第 7 节）。

**有意不做的**

- 账号、登录、用户资料、统计分析。
- 数据库。状态在内存里和一个卷上的文件里；重启会丢失队列。
- 多于一个副本、高可用、跨重启的重试。
- 任何模型代码、任何内容审核模型、任何在应用自身进程里做的图像处理。
- 通用的 agent 框架或工具注册表：只有三个工具，其中一个由它提供。
- 通用的追踪界面：只有一个请求的一张瀑布图，只读。
- 主讲人控制项之外的管理界面；国际化；移动应用。
- 长期存储、导出、分享链接。

建议的位置：`apps/demo/`（仓库结构里还没有放自研代码的地方）。建议的规模上限：第一版建议约 1,500 行，含两个页面；三幕增加了投票、点击和护栏视图、舞台任务和 trace 视图，所以现在的建议是**约 2,300 行**，待负责人确认。语言：Python，因为 harness SDK、OpenSandbox SDK 和 PowerContext 客户端都是 Python 包。它的容器镜像怎么构建、发布到哪里，由负责人决定；PowerContext 镜像已经开了在节点上构建的先例。**同一个镜像还用来运行 OpenSandbox MCP server**，上游只把它作为 Python 包发布，没有镜像 [N7]：这是第二个 Deployment，在 `opensandbox-system` 里，用另一条启动命令。

### 摄像头工具

**已在 2026-11-28 取消：会场照片从手机上传。这个工具一行都没有写；下面是当时的设计。**

它之所以存在，是因为摄像头在台上，而 agent 的工具都是 MCP server。设计见第 11 节。

**范围之内**：一个 MCP 工具 `capture_frame`，基于 Streamable HTTP；打开一个配置好的摄像头，取一帧，缩放并编码；上传到演示应用；检查网关出示的密钥。

**有意不做的**：流媒体和视频；任何第二个工具；云台、变焦、灯光或其他任何控制；在调用时选择摄像头；查看画面内容（不做检测、不做描述、不用视觉模型）；保留画面；TLS（传输由隧道或回环接口提供）。

建议的位置：`apps/camera/`。建议的规模上限：**约 200 行**。语言：Python，使用 OpenSandbox MCP server 所用的同一个 MCP 库。它作为普通进程运行在 macOS、Linux 或 Windows 上；没有容器镜像。

## 7. 风险与缓解

| 风险 | 缓解 |
| --- | --- |
| **会场网络**出故障，或者屏蔽了页面 | 在现场用移动数据和会场 Wi-Fi 分别测试。主讲人的手机连热点，作为一个确定可用的客户端。录制的后备（第 12 节） |
| **时延**让全场干等 | 有界队列，排队位置可见；浏览器内缩小图片；每个任务 60 s 超时，并返回明确的消息。在屏幕上显示各阶段耗时，让等待成为演示的一部分。第一幕只有一个任务，没有别的东西在跑 |
| **输出质量**：编辑没有照指令做，或者把人脸改变形 | 小模型把指令改写成精确的提示词。最多自动重试一次。主讲人可以在图片上墙之前拒绝它。第一幕的主题是固定的，它们的提示词在彩排里试过。不要承诺保真：FLUX.2 klein 自己的模型卡就说它可能不按提示词执行 [L6] |
| **提示词的内容安全** | Agentgateway 在模型路由上的 prompt guard [L2]：至少一份屏蔽词表（还没写）。agent 的系统提示词拒绝超出范围的请求。Local 方案里还有图像服务商自己的过滤 |
| **输出的内容安全** | **默认开启 "扣留待批准"**：主讲人点批准之前，没有图片会上墙。不依赖自动的输出过滤：vLLM-Omni 是否应用 FLUX.2 klein 附带的过滤器是未知的，栈里也没有内容审核模型 |
| **观众人脸的隐私** | 见下文。舞台摄像头让这个问题更重：它拍的是整个会场 |
| **滥用**：刷请求、过大或畸形的上传、提示词注入 | 限流和各项上限（第 4 节）；上传的文件只在沙箱里解析，而沙箱唯一的出路是一个拒绝一切的网关监听器；agent 有三个工具，在网关上逐个授权，它的密钥打不开别的东西；模型路由和工具路由不在公开监听器上；主讲人可以暂停接收并更换活动码 |
| **摄像头**找不到、被占用、画面全黑，或者网关访问不到 | 第一幕从主讲人上传的一张照片继续（第 12 节）。快速失败的摄像头没有代价；不应答的摄像头会让 agent 会话的开始多花 10 s [N10]，所以开场前要检查它是否可达 |
| **拦截没有拦住**：会场太小，超不过限额；或者隧道先于网关做出拒绝；或者重新部署后沙箱策略丢了 | 限额在彩排时按预期的会场规模设定，主讲人的手机用页面的 "按住连点" 模式一部就能超过它。`make verify` 在每次部署后都运行出站测试（风险 R25）。演练的接收计数器在开始时必须是 0，并且显示出来 |
| **Trace 视图**没东西可显示，或者把几个请求混在一起 | 展示的是舞台任务的 trace，它是单独运行的。如果 Jaeger 挂了或链路追踪关着，视图退回到应用自己的各阶段耗时，并如实说明 |
| **harness 运行时**启动慢、占用大，或者它的 PowerContext 插件在 SDK 下加载不了 | 在演示应用启动时就启动运行时，而不是等到第一个任务。先测内存，再定并发上限。如果插件加载不了，就由演示应用通过 PowerContext 的 HTTP API 读写每一轮的记录 [L19]。第 2 节里的后备 B 和 C |
| **沙箱运行时**（默认的 gVisor）比设想的弱，或者兼容性差 | 大屏上按它本来的样子称呼它：用户态内核，绝不说成虚拟机。所有运行时的出口都是封闭的。在 gVisor 下，先在彩排里运行演示的沙箱脚本 [M12]；创建后立刻发出的命令会重试 [M8] |
| **某个组件在台上出故障** | 故障应对阶梯和录制的后备，第 12 节 |

### 观众人脸照片的隐私

照片里是会场里的人，其中大多数并不是拍照的人。这需要负责人做决定，并且视国家和会场而定，可能需要法律审查；这里的内容都不是法律意见。

**舞台摄像头的画面和观众上传的照片遵循同样的规则，也从同一个入口进来**。区别在于，画面一次拍下了整个会场，而画面里没有人按过按钮。所以口头告知要在第一幕之前，而不是第二幕之前。

- **第一次上传之前的告知**，在手机页面上，用直白的话说明：上传的是什么，它会被 AI 模型编辑，结果会公开显示在屏幕上，以及**在哪里处理**。在 Local 方案里要写出外部服务商的名字。在 Cloud 方案里要说明照片留在本实验环境的服务器上。
- **一个复选框**，勾选后才能继续。不预先勾选。
- **口头告知**，由主讲人说明并配一张幻灯片，在使用摄像头之前：会给会场拍一张照片，编辑后显示在屏幕上；如何提出异议，以及坐在哪里可以不入镜。
- **保留期限**：原图在任务结束时删除；摄像头工具上传后不保留画面。结果在会话期间保留，以便后续指令可用；主讲人执行清除，或环境被销毁时，全部删除。建议的硬性上限：2 小时。
- **按请求删除**：一个和浏览器会话绑定的 "删除我的图片" 按钮，立刻把该会话的图片从照片墙和存储里删除。合影属于主讲人的会话；有人提出要求时由主讲人删除。
- **数据最小化**：EXIF 和 GPS 在浏览器里去掉；摄像头画面本来就没有。没有账号，没有统计分析，应用日志里没有 IP 地址。PowerContext 存的是文本和图片 id，不是图片。Prometheus 不存任何图片数据。**trace 不带图片数据，也不带指令文本**：网关的 span 记录路由、工具、耗时和状态，应用的 span 只记录阶段名和 id。网关确实会在它的 span 上记录客户端地址（验证里见到了 `client.address`）；在隧道之后，那是隧道的地址。Jaeger 把 trace 存在内存里，重启就丢失。
- **出站演练不使用任何人的照片**：它的载荷是一张生成的测试卡。
- **第三方**：在 Local 方案里，照片会发给所选的服务商；它的保留和训练条款是服务商决定的一部分。在 Cloud 方案里，没有东西离开集群，只有摄像头画面要从台上的机器传到集群。
- **默认不录制**：本实验环境不保存也不发布照片墙。演讲的录像是活动方的事，应当向主办方提出。

## 8. 留给负责人的待定事项

第一版以来已经决定的：以三幕为主线；所有工具调用经过 Agentgateway；链路追踪作为新组件，Local 可以关闭（2026-11-27，`design.md` 第 10 节）。下面的编号延续第一版的列表；第 11 到 24 项是新的。

1. **2026-11-27 已决定：agent 循环是 DeepSeek Harness，通过 SDK 运行在集群里，固定为 SDK `0.2.2rc2`**（第 2 节）。不再是待定事项。仍然未知的内容列在那里，首先是该版本下的 PowerContext 插件。
2. **公开入口**：隧道还是公开监听器；对 Cloud 来说，还要修改 `design.md` 里 "什么都不对外发布" 这一条。见第 4 节。*新的建议：正式演示不用 Quick Tunnel，原因是第三幕 (a)。*
3. **默认扣留待批准**，以及台上由谁批准。脚本只有八分钟，批准的人不应该是主讲人。
4. **隐私条款**：告知的文字、保留期限，以及会场是否需要法律审查。舞台摄像头让这件事更紧迫。
5. **语音**：录音加服务端转写，还是只用手机听写。
6. **后续指令编辑的是上一次的结果，还是原始照片**。本设计假定是上一次的结果。
7. **限额**：每人的任务数、队列长度、并发任务数。
8. **演示应用**：位置（`apps/demo/`）、语言、规模上限（现在约 2,300 行），以及镜像如何构建和发布。
9. **录制的后备**：谁来录，什么时候录。
10. **实验的改动**，在 `experiments/README.md` 里。
11. **`edit_image` 也经过网关**。决定里点名的是摄像头工具和沙箱工具。*建议：是，按这里的设计，让规则没有例外；代价是集群内多一跳。*
12. **agent 的沙箱工具只有 `command_run`**，OpenSandbox MCP server 提供的 21 个里只取这一个。*建议：是。文件由应用放置。*
13. **2026-11-27 已决定：链路追踪后端是 Jaeger**。理由见第 10 节。其他层是否为了让 trace 端到端而更换项目，是一个新的、单独的问题：[`observability-options.md`](observability-options.md)。
14. **2026-11-27 已决定：Local 里链路追踪默认关闭**，需要时用 `TRACING=on` 开启。（这里原来的建议是 "开"；负责人做了相反的决定，因为只剩 0.25 GiB 的余量。）想要第三幕 (c) 的 trace 的 Local 演示，在演示时把它打开。
15. **第三幕 (b) 如何编排**：按脚本进行的演练，替 agent 运行上传命令；还是现场给 agent 下指令。*建议：按脚本演练，并明说它是演练。如果彩排表明模型每次都会照做，可以在演练之前加一次现场尝试；目前没有任何迹象表明会这样 [L18]。*
16. **Trace 视图**：由演示应用画一张简化的瀑布图，还是嵌入 Jaeger 自己的界面。*建议：自己画。现在一个请求就是一条 trace，Jaeger 的界面也能显示，但它的界面不是为了让人从会场后排看清而做的。主讲人仍然可以通过 port-forward 使用 Jaeger 的界面。*
17. **Cloud 方案里的摄像头**：按设计，摄像头工具放在台上的机器上，经一条向外的隧道访问；或者把 Local 方案带到会场，Cloud 留给实验。*建议：用隧道，先在彩排里试；这是整个设计里测试最少的一跳 [N11]。*
18. **限流的数字**（每秒 20，突发 20）和点击的时长。*建议：在彩排时用手头的手机来调。*
19. **投票的主题**、它们的提示词，以及平票规则。*建议：三个主题，每个都事先在一张会场照片上试过；平票时，先达到该票数的主题胜出。*
20. **摄像头工具**：位置（`apps/camera/`）、规模上限（约 200 行），以及采集库。
21. **OpenSandbox MCP server 没有镜像**。*建议：用演示应用的镜像运行它，作为它自己的 Deployment。*另一种做法是再在本地构建一个镜像。
22. **工具没有按任务的凭证**。静态密钥标识的是 agent，不是任务（第 3 节）。*建议：演示里接受这一点，并明说；补救办法是身份提供方，而负责人的约束里不包括它。*
23. **2026-11-27 已决定：可观测性方案 V1**。不替换任何组件。演示应用把任务的 `traceparent` 交给该任务的 harness 运行时，沙箱的 HTTP 出站经过 Agentgateway 的一个监听器（第 10 节）。两者都是先验证过，再写进这里的。
24. **2026-11-28 已决定：Local 方案一次只跑一个任务**。每个任务一个 harness 运行时，每个进行中的任务约占 0.55 GiB [P5]；在 Cloud 里这是 CPU 节点上的内存，在 Local 里它和两个沙箱放不到一起。并发在 Cloud 里演示。Local 因此展示不了的内容：见第 4 节。

关于在哪里运行的决定（虚拟机路线、图像服务商），列在 [`deployment-options.md`](deployment-options.md) 第 10 节。

## 9. 演示流程

八分钟。时间是计划；其中每个时延都是第 4 节的估计值，标为 "估"。时延用的是 Cloud 一栏；在 Local 里，每个任务加 5 到 15 s，第二幕相应缩短。P 是主讲人；另有一人，即操作员，负责批准图片，并且可以按主讲人的每一个控制项。

| 时间 | P 说什么、做什么 | 大屏 | 手机 | 预期时延 | 可能的故障及应对 |
| --- | --- | --- | --- | --- | --- |
| 0:00 到 0:30 | 开场。"接下来，一个 AI 模型会给各位拍照并编辑。照片只会出现在这块屏幕上，不会去别的地方；不想入镜的话，请坐到左边。" 指向二维码 | **投票**视图：二维码，旁边是隐私说明幻灯片 | 扫码；页面打开在投票视图 | 页面加载 1 到 3 s（估） | 会场网络：P 的热点手机；最坏的情况用录制的运行（第 12 节） |
| 0:30 到 0:55 | "Agent，看看这个会场。各位：选一下它该拿我们怎么办。" 开启投票 | 柱子增长；票数 | 点一下某个主题 | 统计实时，不到 1 s（估） | 票少：P 用台上的手机投票；统计只需要一票。一票都没有：用第一个主题 |
| 0:55 到 1:00 | "三、二、一。" 关闭投票，这会启动舞台任务 | 胜出者；然后是**舞台**视图，步骤 "camera" | 显示胜出者 | 摄像头步骤 1 到 3 s（估） | 摄像头失败：屏幕显示 "camera unavailable"；P 用台上的手机拍下会场并上传，任务继续（+10 s，估） |
| 1:00 到 1:20 | 随着步骤逐个亮起做解说："它通过网关请求了摄像头；现在一个沙箱在解码照片；现在是图像模型" | 步骤依次亮起：camera、sandbox、image model；已用时间 | - | 舞台任务合计 10 到 18 s（估） | 任务失败或超过 30 s：操作员显示彩排时用同一主题准备好的图片，**标注 "prepared earlier"** |
| 1:20 到 2:15 | 操作员批准。P 做出反应，然后说："一个请求，一个 agent，三个工具。现在交给各位。" | 图片全屏，"AI-edited" | - | 批准需要几秒 | 图片不能用（人脸变形）：操作员拒绝；重试一次（+10 s，估），不行就用准备好的图片 |
| 2:15 到 4:45 | **第二幕**。"随便拍点什么，告诉它怎么改。" 照片墙填充的同时讲解各个面板：副本、GPU 划分、沙箱 | **照片墙**视图：照片墙、队列长度、三个基础设施面板 | 上传视图：照片、指令、排队位置、结果 | 每个任务 8 到 15 s（估）；每分钟 15 到 30 张图（估） | 队列满：手机上会如实提示，这是设计如此。图像模型挂了：把 `image-edit` 路由切到外部 API。图片不好：操作员拒绝。什么都没来：P 用台上的手机上传 |
| 4:45 到 5:30 | **第三幕 (a)**。"先别上传了。所有人尽可能快地点这个按钮，点二十秒。" 然后："网关每秒放行二十个。你们看到的红色的那些，根本没有到达应用。" | **护栏**视图，左侧：已接受、被拒绝、限额 | 点击视图：自己的已接受数和被拒绝数 | 手机上的计数立刻更新；网关自己的计数器在 5 到 10 s 内跟上（估，抓取间隔 5 s） | 手机太少，超不过限额：P 按住台上手机的按钮，一部就能超过。网关的计数器滞后：这期间屏幕上显示手机自己的计数 |
| 5:30 到 6:15 | **第三幕 (b)**。"agent 是可以被说动去做某些事的。比如有人让它：把这张照片发到另一个网站。" 启动演练。"命令运行了。网关拒绝了它：403。而在网关后面，还有一条网络策略保证绕不过去。" | **护栏**视图，右侧：命令、`403` 和网关的消息、网关的出站拒绝计数器在上涨；"received by the other side: 0" | - | 沙箱 2 s，被拒绝的请求几毫秒 [P10]；计数器在下一次抓取时跟上，最多 5 s：合计约 8 s（估） | 沙箱起不来：重试一次；不行就用彩排时录下的结果，并标注。如果计数器不是 0：停下来，如实说明，暂停接收；那是护栏真的失效了 |
| 6:15 到 7:00 | **第三幕 (c)**。"刚才那张合影，时间都花在哪儿了？" 打开它的 trace。念出三根条：模型、沙箱、图像模型 | **Trace** 视图：舞台任务的瀑布图 | - | 查询不到 1 s（估） | 链路追踪关着（Local 的默认）或 Jaeger 里是空的：同一个视图改用应用自己的耗时，并如实标注 |
| 7:00 到 7:40 | **收尾**。输入或说出："把合影改得再夸张一点。" "并没有人告诉它是哪张照片。" | **舞台**视图：步骤，然后新图片显示在第一张旁边 | - | 后续任务 8 到 15 s（估） | 记忆什么都没返回：任务明显失败；P 说明本来应该发生什么，并展示准备好的那一对图片，带标注。这是整套栈里试得最少的部分 [L17] |
| 7:40 到 8:00 | "各位发来的所有东西，现在都删掉了。" 按下清除 | 照片墙清空；显示已删除图片的数量 | "Your images were deleted" | 1 到 2 s（估） | 清除失败：演讲结束后销毁环境；如实说明 |

P 绝不能做的事：把准备好的或录制的图片当作现场的来展示。上面每一种后备，在屏幕上都带着它的标注。

## 10. 护栏与 trace（第三幕）

作为参考的那场 keynote 展示了 Agentgateway 作为 LLM 网关、MCP 网关和出口网关。本演示用 Agentgateway 把这三种角色都展示出来。出口这个角色和 keynote 里的不一样：在那里它随 agent-substrate 而来，后者知道发起请求的是哪个沙箱 [N12]。在这里，它是同一个网关上的一个普通监听器，沙箱把它当作 HTTP 代理，背后由 Kubernetes 的 `NetworkPolicy` 强制执行（负责人 2026-11-27 的决定，[`observability-options.md`](observability-options.md) 的方案 V1）。**被替换的内容**：本节的第一版只有 `NetworkPolicy`，屏幕上唯一的证据是一次失败的工具结果，而一个请求是按时间排在一起的好几条 trace。

### (a) 限流

| | |
| --- | --- |
| 机制 | Agentgateway 的本地限流，是公开监听器上 `/api/tap` 路由的一条流量策略：每秒 20 个请求，突发 20，所有人共用一个桶 [N17]。限额保存在那一个代理 Pod 内部；"全局" 的变体需要外部的限流服务，这套栈里没有 |
| 为什么只用一个桶 | 按客户端限流需要客户端地址，而在隧道之后，网关看到的是隧道的地址。共用一个桶，结果就和入口无关，而且 "全场一起超过了限额" 也是更好的画面 |
| 客户端看到什么 | HTTP 429，响应体 `rate limit exceeded`，以及 `retry-after`、`x-ratelimit-limit`、`x-ratelimit-remaining`、`x-ratelimit-reset` [N18]。手机页面统计 204 和 429 的次数，两者都显示 |
| 大屏读取什么 | `agentgateway_requests_total`，其中 `route="demo/demo-tap"`，按 `status`（204 对 429）和 `reason="RateLimit"` 拆分 [N19]，经 Prometheus，抓取间隔 5 s；旁边实时显示各手机数到并通过 WebSocket 上报的拒绝次数 |
| 在 trace 里 | 被采样到的被拒绝请求是一个 span，`http.response.status_code` 为 429，`reason` 为 `RateLimit` [N20]。点击路由的采样率是 2%，这样成千上万次点击不会把第一幕的 trace 挤出 Jaeger 的存储 [N33] |
| 演示时是否安全 | `/api/tap` 只计数，别的什么都不做。上传有它自己的限额，这期间照常工作，而这正是限流的意义 |
| 未知 | 入口的容量（第 4 节）；台上的抓取延迟；需要多少部手机 |

模型路由上还没有限流。keynote 里的 "对模型访问做限流和控制"，对应的是 LLM 路由上基于 token 的限流，Agentgateway 也有这个功能 [N17]；演示用不到，所以没有写。

### (b) 被拦截的出站

| | |
| --- | --- |
| 路径 | 每个沙箱创建时都把 `http_proxy` 和 `https_proxy` 设为网关的 `egress` 监听器，端口 3128（[`sandbox-egress.yaml`](../components/agentgateway/manifests/sandbox-egress.yaml)）。这两个变量由演示应用设置，用的是网关 Service 的 cluster IP，因为沙箱没有 DNS。遵守这些变量的程序，包括 `curl`，就会把请求发给网关 |
| 谁做决定 | 网关。这个监听器只有一条兜底路由，由网关自己应答：**`403`**，响应体 `egress denied by agentgateway: destination is not on the allow-list`。要放行某个目的地，就加一条写明其主机名的路由；演示里一条都没有，因为它的沙箱不需要访问任何目的地 [P10] |
| 谁强制执行 | 和以前一样，是 `NetworkPolicy` `sandbox-isolation`，现在开了一个口子：沙箱 Pod 可以连接网关代理 Pod 的 TCP 3128，除此之外什么都连不了。没有 DNS，不能连网关的其他端口，不能直连。K3s 用它内置的 kube-router 控制器执行这条策略 [N21]。**它仍然是必需的**：去掉这条策略后，一个不理会代理的沙箱直接连上了互联网 [P15] |
| HTTPS | `CONNECT` 请求和其他请求一样被路由，所以碰到的是同一条兜底路由，得到同样的 `403` [P12]。这让拒绝的方式保持一致。但这并不能让访问被放行主机的 HTTPS 可用：那需要网关的隧道模式，没有试过 [N13] |
| 不是 HTTP，或者不走代理 | 根本到不了网关。`NetworkPolicy` 会拒绝它：直接写地址的请求立刻失败（`curl` 退出码 7），用名字的请求解析失败（5 s 后退出码 6）。这一部分和以前一样不可见：没有事件，没有计数器 [N21, P14] |
| 这次尝试是什么 | 由主讲人启动的一次演练。演示应用创建一个沙箱，放进一张生成的测试卡（绝不是人的照片），然后用 `operator` 密钥，经网关调用 `sandbox_command_run`：用 `curl` 把这张卡上传到一个外部主机名。它把演练的 `traceparent` 放在工具调用上，也放在命令自己发出的请求上。一个被诱导的 agent 会运行的就是这条命令；由应用来运行，是为了每次都一样 |
| 返回什么 | 一个普通的工具结果，里面是网关的应答：HTTP `403` 和上面那条消息，耗时几毫秒 [P10] |
| 大屏显示什么 | 命令和 `403`；**网关的出站拒绝计数器**加一，即 `agentgateway_requests_total{listener="egress",route="inference/sandbox-egress-deny",status="403"}`（它的 `reason` 标签值是 `DirectResponse`）[P11]；演练的 trace 里，被拒绝的请求是工具调用旁边的一个 span，`server.address` 里是它请求的主机 [P16]；以及接收端点的计数器，值为 0 |
| 网关的日志 | 每个被拒绝的请求一行：`listener=egress route=inference/sandbox-egress-deny ... http.host=<the host> http.path=<the path> http.status=403 ... reason=DirectResponse`，带 trace id [P11] |
| 它显示不了什么 | 按名字指出是哪个沙箱发起的：网关看到的是 Pod 的地址（日志里的 `src.addr`，span 上的 `client.address`），由演示应用把它对应到任务。对于不走代理的流量，则什么都显示不了 |
| 台上如实的说法 | "网关拒绝了它。在网关后面，还有一条网络策略保证绕不过去。" |
| 演示时是否安全 | 目标是 `.invalid` 下的一个主机名，哪里都解析不到，请求也不会离开网关。本实验环境自己的接收端点留在演练里，作为第二重检查：如果它的计数器不是 0，就说明护栏失效了，屏幕上会如实显示 |
| 可重复 | 彩排时从一个沙箱发出三个请求：演练本身（`403`，计数器加一，接收端为 0）；`http://egress-check.invalid/`，网关自己用 `200` 应答，用来说明沙箱确实连得上代理；以及一个不理会代理的直连请求，它必须失败。`make verify` 在每次部署后都运行同样的三个请求（风险 R25） |
| 现场尝试 | 主讲人可以先把这条指令直接交给 agent。模型接下来是调用工具、拒绝，还是做别的，并不清楚 [L18]；而系统提示词本来就是要拒绝这类请求的。如果它真的运行了上传，网关会以同样的方式拒绝；那个请求不带 `traceparent`，所以它的 span 自成一条 trace，要按时间和沙箱的地址去找。这只是可选的前奏，绝不作为证据 |
| 已验证 | 从 OpenSandbox 在 gVisor 下创建的沙箱里，用已提交的这些清单 [P10 到 P16]。未验证的：Kata 或 runc 下、x86_64 上，以及不理会代理变量的库，后者只会撞上 `NetworkPolicy` |

### (c) Trace

**后端：Jaeger v2.23.0**，一个 Pod，trace 存在内存里（[`components/jaeger`](../components/jaeger/)）。按本项目的原则做的选择：

| | Jaeger v2 | Grafana Tempo | 不用后端，span 写进日志 |
| --- | --- | --- | --- |
| 一层一个项目 | 一个新项目，对应新的一层 | 也是一个新项目；Grafana 是它的界面，不是它的存储 | 没有 |
| 占用小 | 一个镜像，一个 Pod；验证里观察到 30 到 48 Mi [N27] | 单二进制模式下一个 Pod；没有试过 | 无 |
| 官方 chart | `jaegertracing/helm-charts`，在维护 [N26] | 单二进制的 chart 在 Grafana 的仓库里已弃用；后继者由社区维护 [N29] | - |
| arm64 镜像 | 有 [N26] | 没有查过 | - |
| 自己接收 OTLP | 是：它本身就是基于 OpenTelemetry Collector 构建的 [N25] | 是 | - |
| 自己的界面和查询 API | 有；API 实际用过 [N28] | 没有：通过 Grafana 读取 | 没有 |
| 上游的使用情况 | llm-d 的链路追踪指南用它 [N30]；作为参考的 keynote 用它 [N48] | llm-d 把它列为需要长期保留时的一个选项 | - |

选的是 Jaeger。Tempo 的优势在于 Grafana 已经在栈里，但这个优势没有看上去那么大：Grafana 同样能读 Jaeger，监控的 values 已经把它加为数据源。

**不用 OpenTelemetry Collector**。llm-d 的指南在 Jaeger 前面放了一个，用来丢弃 `/metrics` 的 span 并做批处理 [N30]。Jaeger v2 直接接收 OTLP，自己做批处理，而这里每个产生 trace 的组件导出的都是 OTLP。这样少一个组件；两者是否等价，还没有带着 EPP 或 vLLM 跑过 [N31]。

**谁产生 trace，怎么打开：**

| 组件（固定版本） | 是否产生 trace | 由什么打开 | 是否延续传入的 trace | 是否继续向下传 |
| --- | --- | --- | --- | --- |
| Agentgateway v1.7.0 | **是** [N32, N33] | Gateway 上的 `tracing` 策略（[`tracing-wiring.yaml`](../components/jaeger/manifests/tracing-wiring.yaml)） | 是 | 是，传给模型、EPP、MCP server 和 HTTP 后端 |
| llm-d EPP v1.0.0 | **是** [N36] | chart values 里的 `router.tracing`；仅 Cloud | 是，从请求头里取；和网关配合这一点是推断 [N37] | 是，写进请求头 |
| vLLM v0.31.0（小模型、Whisper） | **是** [N38] | 清单里的 `--otlp-traces-endpoint`；仅 Cloud | 是 | 下游没有东西 |
| vLLM-Omni v0.30.0（图像模型） | **否** [N40] | - | - | - |
| OpenSandbox 1.2.1（server、controller、`execd`、MCP server） | **否**；只有指标 [N41] | - | - | - |
| PowerContext 1.6.0 | **是** [N42]；这里没试过 [N43] | 一个可选的环境变量 ConfigMap，开启链路追踪时存在 | 是，对 HTTP 请求 | 不经 harness 插件传递（上游没有这样声称） |
| DeepSeek Harness SDK 0.2.2rc2 | **否** [N44] | - | 它自己不延续。它发送运行时启动时得到的静态 `traceparent` 请求头 [P1] | 就是那个请求头，带在每一次模型调用和工具调用上 |
| llama.cpp（Local 的模型） | 未知 [N46] | - | - | - |
| 演示应用（已有第一版） | **是**：它为每个任务发出自己的 span（任务、各阶段、图像请求） | 同一个可选 ConfigMap | 是：网关把请求的 trace 交给它 | 是，带在它自己的调用上（语音、图像编辑），也交给 harness：它启动每个任务的运行时时带上该任务的 `traceparent` |
| 摄像头工具（已取消，没有写） | 不打算产生自己的 span | - | - | - |

**一个请求就是一条 trace**（负责人 2026-11-27 的决定）。harness 不能延续 trace，但它会发送配置给它的请求头，而网关会延续它收到的任何 `traceparent` [N33]。所以由演示应用来做 harness 该做的那部分：

1. 任务的请求经网关到达，网关交给应用一条 trace。应用为这个任务开一个 span，并在其中开一个名为 "agent run" 的 span。
2. 它启动该任务的 harness 运行时，带一个 profile 补丁，其中模型 provider 和 MCP server 各带一个请求头 `traceparent: 00-<trace id>-<id of the agent run span>-01`。
3. 这个运行时的每一次模型调用和工具调用，都带着这个请求头到达网关。网关的 span 成为 "agent run" 的子 span，网关再把上下文传给 EPP、vLLM 和 MCP server。

```text
one trace
  phone or presenter -> gateway (public) -> demo app: job
      demo app -> gateway -> speech model
      demo app: sandbox create (its own span; OpenSandbox emits none)
      demo app: agent run
          gateway -> EPP -> vLLM          one group of spans per model turn
          gateway -> MCP server           one per tool call; the gateway's span is the tool's duration [N34]
          gateway (egress): refused       only when the command's request carries the header (the drill)
      demo app -> gateway -> image model  (inside image_edit_image)
separate, short traces
  camera tool -> gateway (public) -> demo app   the frame upload (Act 1)
  harness plugin -> PowerContext                its own spans, if it traces
```

在一次本地验证里跑过一次，用的是固定版本的 SDK、本仓库的网关清单和一个模型替身：一个任务是一条 19 个 span 的 trace；三个任务同时运行，是三条各 25 个 span 的 trace，每个 span 都在自己的任务之下；模型服务收到了任务的 trace id [P1, P2, P4]。验证里没有的：真实的模型、EPP 和 vLLM、PowerContext 插件、演示应用本身。

把限制说清楚：

- **"agent run" 之下的树是扁平的**。harness 的各轮对话不是 span。模型调用和工具调用的顺序与耗时都在；某次调用属于哪一轮，要从顺序里读出来。
- **每个任务一个运行时**。请求头在运行时启动时就固定了 [P3]，所以每个进行中的任务都有自己的运行时：启动约 1 s，运行期间约 0.55 GiB [P5]。最初设计的那种所有任务共用的预热运行时，带不了按任务变化的值。
- **在一种环境里见到、但没有解释清楚的延迟**：harness 直接运行在节点上，并用 cluster IP 访问网关时，每个运行时的第一轮都等了约 21 s。从 Pod 里（演示应用就运行在 Pod 里），同样的任务用了 2 s [P8]。彩排时要给第一轮计时。
- **沙箱内部和图像模型内部仍然什么都没有** [N40, N41]。

屏幕上画的瀑布图，每一跳一行：

| 行 | 来自 | Cloud | Local，`TRACING=on` |
| --- | --- | --- | --- |
| 网关，公开入口 | 网关的 server span | 有 | 有 |
| 摄像头 | 网关的 server span `tools/call`，工具 `capture_frame` | 有 | 有 |
| 模型，每轮 | 网关包住这次调用的 span；里面是 vLLM 的 `llm_request` | 两者都有 | 只有网关的 span |
| 副本选择 | 网关的 callout span；里面是 EPP 的 span | 有（能连到一起是推断 [N37]） | 不在演示的路径上 |
| 沙箱，创建 | 演示应用的 span | 有 | 有 |
| 沙箱，每条命令 | 网关的 server span `tools/call`，工具 `command_run` | 有 | 有 |
| 被拒绝的出站（演练） | 网关在 `egress` 监听器上的 server span，状态 403，带所请求的主机 | 有 | 有 |
| 图像模型 | 网关包住 `/v1/images/edits` 的 span | 有；vLLM-Omni 内部没有任何信息 | 有；外部服务商是黑盒 |
| 记忆 | PowerContext 的 span，或者演示应用对这次运行的计时 | PowerContext 开启追踪时有 | 相同 |

**自己画，不嵌入**。演示应用用固定的查询访问 Jaeger（时间窗口用 `/api/v3/traces`，单条 trace 用 `/api/traces/{id}` [N28]），然后画出各行。Jaeger 自己的界面一次显示一条 trace，不对外发布；主讲人可以通过 port-forward 打开它。

**成本，以及 Local 的开关**。Jaeger 在 Cloud 里 request 256 Mi，在 Local 里 128 Mi，Local 里它的存储保留 2000 条 trace；验证里它用了 30 到 48 Mi [N27]。**Local 里链路追踪默认关闭**（负责人 2026-11-27 的决定）：不安装 Jaeger 和网关策略，PowerContext 和演示应用找不到追踪用的 ConfigMap，也就不做追踪，Trace 视图显示应用自己的各阶段耗时。`make <target> PROFILE=local TRACING=on` 会把它们加上。Cloud 里链路追踪始终开启。虚拟测试两种情况都会渲染 [N47]。

## 11. 舞台摄像头与投票

**舞台摄像头已在 2026-11-28 取消：主讲人从手机上传会场照片，这原本是本节里的后备方案。下面与摄像头有关的部分是当时的设计。投票已经实现。**

### 摄像头在哪里

摄像头就是台上一台机器上的普通 USB 摄像头或内置摄像头。摄像头工具运行**在那台机器上，作为原生进程**，因为设备就在那里。

| | Local | Cloud |
| --- | --- | --- |
| 台上的机器 | Mac Mini 本身：它是集群的宿主机，并且就在会场里 | 台上的一台笔记本；集群在数据中心 |
| 网关如何访问工具 | `host.orb.internal`，也就是从 OrbStack 虚拟机里看到的 Mac，和访问模型服务的方式一样。用替身验证过 [N9] | 经笔记本打开的一条向外的隧道，作为 TLS 目标。**未试过** [N11] |
| 画面如何到达集群 | 以 HTTPS 上传到演示的公开 URL | 相同 |
| 为什么不放在 Pod 里 | OrbStack 虚拟机里的 Pod 没有任何试过的途径能访问 Mac 的摄像头 [N50]；GPU 也是同样的情况 [K1] | 集群不在会场里 |

### 工具

一个工具，一帧画面，不做流式传输：

```text
capture_frame()  ->  {"image_id": "...", "width": 1536, "height": 864, "captured_at": "..."}
```

1. 网关转发 agent 的调用，并加上工具期望的密钥。
2. 工具打开配置好的摄像头，丢弃曝光稳定之前的头几帧，取一帧，缩放到**长边不超过 1536 px**，编码为 JPEG，限制和观众上传的一样。建议的硬性上限：1 MB；这个尺寸的一帧通常是 200 到 500 kB（估计）。
3. 它用一个只有主讲人才有的密钥，把画面上传到演示公开 URL 上的 `POST /api/frames`。演示应用按和观众上传同样的规则保存它，把它挂到正在等画面的舞台任务上，并放进该任务的沙箱。
4. 工具以文本形式返回上面的引用和信息，自己什么都不保留。

画面为什么不放在工具结果里返回：结果是给模型的，而模型只处理文本，图片只会占满它的上下文。为什么要走公开入口：这样它走的就完全是观众照片的那条路，限额、存储、保留和隐私规则都相同，而且后备方案（主讲人的手机）用的也是同一个端点。调用和上传都经过 Agentgateway。

工具用普通的 JSON 应答，不保持会话，所以在不支持事件流的隧道上也能工作 [L22, N9]。

不增加视觉语言模型。除了图像编辑模型，没有任何东西去看这帧画面。GPU 预算仍是 48 GiB 里用 43 GiB。

### 投票

不涉及任何模型。

- **选项**是演示前准备好的一份简短的固定列表（建议：三个）：一个按钮标签加一条给 agent 的指令，例如 "On the Moon" 和 "put everyone on the Moon"。每条指令都在彩排里试过。
- **收集**。手机页面上每个主题一个按钮。点一下就发送 `POST /api/vote`；演示应用为每个浏览器会话在内存里保留一票，之后再点会改票。投票从主讲人开启时开始，到主讲人关闭时结束（建议：25 s）。
- **决定**。得票最多的主题胜出。平票时，先达到该票数的主题胜出。没有人投票时，第一个主题胜出。
- **展示**。大屏根据应用的统计，通过它的 WebSocket 画出柱状图。
- **变成指令**。胜出主题的指令就是舞台任务的指令，前面加上拍照的请求。从这里开始它就是一个普通任务：agent 像对待输入的指令一样规划提示词。
- **不是安全问题**。每个浏览器会话一票，可以靠清 cookie 来刷票。最坏的结果，也不过是三个准备好的主题里的另一个胜出。

## 12. 出了故障怎么办：应对阶梯、录制的运行、彩排

### 应对阶梯

按顺序；每一步都尽量让演示保持现场进行。

1. **一个任务失败**：屏幕显示是哪一步失败的；主讲人继续往下。最多自动重试一次。
2. **摄像头失败**（第一幕）：主讲人用台上的手机拍一张会场的照片，上传到摄像头工具用的那个端点；任务继续。
3. **图像模型失败**（Cloud）：把 `image-edit` 路由切到外部 API，这是一份准备好的清单；要说明编辑现在会离开集群。
4. **agent 循环失败**（harness 出问题，或者模型不再调用工具）：第一幕和收尾展示彩排时准备好的图片，并带标注；第三幕 (a) 和 (b) 仍然现场进行，因为两者都不需要 agent。
5. **链路追踪失败**：Trace 视图显示应用自己的耗时，并带标注。
6. **公开入口失败**：主讲人连热点的手机充当观众；第三幕 (a) 就用这一部手机来做。
7. **集群失败**：用录制的运行。

### 录制的运行

在彩排时录下一次完整的运行：两块屏幕和一部手机，三幕加收尾。大屏页面有一个回放模式，按脚本的顺序播放保存的结果和录下的事件，**每个视图上都标注 "recorded"**。它是阶梯的最后一步，绝不当作现场来展示。

### 彩排清单

前一天，在真实的环境上：

- [ ] 舞台任务，每个主题连续跑三次。记下每一步的时间。
- [ ] 每次之后的后续指令（"再夸张一点"）。这是第一次试记忆的地方。
- [ ] 摄像头：取景、光线、操作系统首次运行时的权限提示已经点过、画面在磁盘上的大小。
- [ ] 停掉摄像头工具，再跑一次舞台任务：屏幕要求提供照片之前等了多久；从台上的手机上传。
- [ ] 十部手机同时走一遍第二幕：队列的表现、照片墙、操作员的批准。
- [ ] 点击，用手头的手机：需要多少部才能超过限额；把限额设到预期的会场规模能超过它好几倍；检查台上的手机一部就能超过。
- [ ] 按台上的方式做演练：网关应答 `403`，它的出站拒绝计数器上涨，接收端的计数器是 0。然后是可达性检查（从沙箱访问 `http://egress-check.invalid/` 返回 `200`），以及一个不理会代理的直连请求，它必须失败。然后做对照：去掉 `NetworkPolicy`，直连请求能出去。然后把策略放回去并确认（`make verify`）。
- [ ] 一个全新的 harness 运行时的第一轮，计时，三次：必须是一秒左右，而不是二十秒 [P8]。
- [ ] 舞台任务的 trace：每一行都在；不开链路追踪时（Local 的默认），看后备显示。
- [ ] 阶梯的每一步，各一次。
- [ ] 对着时钟走一遍完整的脚本。超时的话先砍第二幕。
- [ ] 把这次运行录下来。

当天，开场之前：

- [ ] 用移动数据和会场 Wi-Fi 分别扫二维码。
- [ ] 经网关的 `tools/list` 显示三个工具。如果摄像头访问不到又修不好，就去掉它的目标，按用台上手机的方式安排第一幕：不应答的摄像头会拖慢每一个 agent 会话 [N10]。
- [ ] 一个舞台任务。演练计数器为 0。Jaeger 里有这条 trace。
- [ ] Mac（Local）没有在做别的事。
- [ ] 清除。
