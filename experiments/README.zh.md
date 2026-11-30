---
title: experiments
source_hash: 89df9de952edef67
---

状态：计划中。还没有运行过任何实验，**目前没有任何结果**。下面的一切都是设计：假设都没有检验过，计划中的数字（重复次数、样本量）在整套栈运行起来之后可能会变。

三个实验都运行在演示工作负载之上。按负责人 2026-11-27 的决定，这个工作负载是**现场照片编辑演示**（[`../docs/demo.md`](../docs/demo.md)）。它取代了更早的那个：一个 agent 分五步构建 Kubernetes GPU 工作负载配置检查器（推理、经 MCP 在沙箱里执行、记忆、会话交接、并发）。研究问题没有变；变的是 "任务" 指什么，以及一些指标。下面每个实验都说明了变了什么。

演示的第二版（三幕，2026-11-27）没有改动任务本身，但改了它底下的两件事：**agent 的工具调用经过 Agentgateway**，整套栈有了**分布式链路追踪**（Jaeger）。下面每个实验都有一段 "链路追踪和网关的工具路径带来什么"。这些段落里的内容都没有测量过；span 名和属性名只在两种情况下给出：在固定 tag 的源码里读到过，或者在一次本地验证里见到过，并且会说明是哪一种。

## 工作负载

一个**任务**就是观众的一个请求：进去的是一张照片和一条指令，出来的是一张编辑后的图片。在一个任务里，agent 带着工具定义向小模型发起两到三次规划调用，在为该任务创建的沙箱里运行两小段图像处理代码，并调用一次图像编辑模型。**后续指令**是同一会话里的第二个任务，它的指令只有结合第一个任务才说得通（"更有戏剧性"）。

做实验时，手机换成一个脚本，它从一组固定的、有版本的照片和指令里提交任务，这样各次运行可以重复。现场观众的流量绝不用作实验数据。演示里的舞台任务（用摄像头画面代替上传）、它的投票和它的两次演示性拦截，都不是实验的工作负载。

**实验可以在哪里运行**。只有 Cloud 方案的结果才算数。Local 方案（[`../docs/deployment-options.md`](../docs/deployment-options.md)）可以用来演练流程，但它的模型是量化过的，运行在另一种引擎上，它的图像模型是第三方的，它的副本是模拟器，它的沙箱运行在嵌套虚拟化之下。在那里产生的任何数据都标注为 "Local"，涉及模拟器时还要标注 "simulated"；绝不把它和 Cloud 的数字并排报告，好像两者可以比较一样。

## 怎么读指标表

- **来源**一栏写的是暴露该指标的组件，以及在能够核实时的指标名。指标名在 2026-11-26 对照上游文档或 [`../versions.yaml`](../versions.yaml) 里固定 tag 处的代码检查过；见[指标名称的来源](#指标名称的来源)。它们没有对照运行中的部署检查过。
- **TODO** 表示没有能核实的指标名。这里没有任何一个指标名是编造的。
- **Trace** 表示这个值是从 Jaeger 里的 span 读出来的，不是从指标读的。标了 "(source)" 的 span 名或属性名，是在固定 tag 处的上游代码或文档里读到的；标了 "(probe)" 的，是在 2026-11-27 的本地验证里在 Jaeger 中见到的（[`../docs/compatibility.md`](../docs/compatibility.md) N 节），那次验证里没有模型、没有 EPP，也没有 vLLM。在结果算数的 Cloud 各 profile 里，链路追踪始终开启。
- **Script** 表示这个值由实验脚本自己测量（客户端时间戳或评分），不是从某个组件读的。
- 从 Prometheus 直方图取得的 p50 和 p95 是按桶估算的。脚本记录了每个请求的计时时，分位数取自原始样本。

## 方法

- **重复次数（计划中的默认值）**：实验 1 把每种配置运行 5 次；实验 2 每种运行时创建 30 个沙箱；实验 3 把每种条件运行 N = 10 次。报告的是各次运行的中位数和离散程度，不是单次运行的结果。
- **预热**：测量之前，先加载模型，并向每个副本发送一遍不计时的工作负载；对沙箱，先在节点上预拉取镜像，并为每种运行时创建一个不计时的沙箱。预热的样本丢弃。
- **一次只变一个变量**：每项对比只改变被测的因素，受控变量保持不变。
- **记录**：每次运行都把原始数据保存在 `experiments/` 下按运行划分的目录里，同时记下本仓库的 commit（也就确定了 `versions.yaml`）、profile、被测的配置和时间戳。汇总从原始数据导出，绝不手工修改。目录结构和文件格式是 TODO。
- **如实报告**：失败和中止的运行都保留并计入。
- **工具**：负载生成器和评分脚本还没有选定（TODO）。

## 1. GPU 共享与推理路由

![实验 1 的设置：负载脚本、Agentgateway、llm-d EPP、两个 vLLM 副本，以及与它们共用一块按 HAMi 切分的 L40S 的图像模型，并标出三个变量](../docs/assets/diagrams/experiment-1.svg)

*实验设置，标出了变化的部分。计划中，尚未运行。（图中文字为英文。）*

**研究问题**。用 HAMi 把一块 GPU 分给两个 vLLM 副本，与一个不切分的副本相比，代价或收益是什么？多个 agent 共用这些副本时，llm-d EPP 的缓存感知路由是否比轮询有更好的时延？

**新工作负载带来的变化**。"agent" 就是并发的演示任务，GPU 上还多了**第三个租户**：图像编辑模型（如果语音转文字留在 GPU 上，还有它）。图像编辑在运行时会从副本那里拿走 GPU 算力，所以实验多了一个原来没有的问题：进行中的编辑会把规划调用拖慢多少。所有任务的规划调用共用同一个系统提示词和工具列表，所以几乎每个请求都有相同的前缀；与它当初设计时所围绕的多轮编码会话相比，缓存感知路由能区分的东西更少，路由假设 (b) 的效果可能更小，甚至没有。HAMi 配额是负责人 2026-11-27 的决定：每个副本 11 GiB，图像模型 18 GiB，语音 3 GiB。在 11 GiB 下，副本的 KV cache 在纸面上很小（0.4 到 1.4 GiB，总共几千个 token；`design.md` 第 6 节），所以在并发为 4 时，因 cache 已满而排队很可能出现，这本身就是一个结果。如果副本需要低于 8192 的上下文长度才能启动（`design.md`，R14），下文的 8192 就换成那个值，并随每次运行记录下来。

**链路追踪和网关的工具路径带来什么**。直方图说明请求花了多长时间；trace 说明一个请求的时间花在了哪里。对一次规划调用，网关围绕对副本的调用产生一个 span，围绕它对 EPP 的 callout 产生一个 span，EPP 为它的各个调度步骤产生 span，vLLM 为这个请求产生一个 span；在纸面上，三者连成每次模型调用一条 trace（`compatibility.md`，N32、N36 到 N38；EPP 的并入是推断）。这带来下面的指标表给不了的两样东西：

- 单个请求的路由时间，以及它花在哪个调度步骤上；
- 为单个请求选中的副本，前提是网关填了它为此准备的字段（N35），这就把 "请求分布" 从一个比例变成了每个请求的事实，可以逐个请求地比较缓存感知和轮询的运行。

图像模型那一侧仍然不透明：vLLM-Omni 不产生 span（N40），所以一次编辑是网关的一个 span。一个任务就是一条 trace：演示应用启动每个任务的 harness 运行时时带上该任务的 trace 上下文，网关接着它往下传（`compatibility.md`，P1、P2）。所以在任何并发下，都可以按 trace id 把一次规划调用归到它的任务上，这是本计划的第一版做不到的。这个代价要写进实验的描述里：每个任务一个 harness 运行时，在一次测量里每个约 1 s 的启动时间和 0.55 GiB（P5），它在 CPU 节点上，不在实验 1 的测量范围之内。Local 方案一次只运行一个任务（负责人的决定，2026-11-28），所以本计划里并发高于 1 的每一档都要在 Cloud 上运行。

**假设（未检验）**。(a) 并发为 1 时，两种配置的 TTFT 相近；并发为 4 时，两个副本的队列深度和 p95 TTFT 都低于一个副本。(b) 在多轮的 agent 会话下，缓存感知路由比轮询有更高的前缀缓存命中率和更低的 p95 TTFT。

**受控变量**。模型、权重和精度（Qwen3-4B，BF16）；上下文长度 8192；tensor parallelism 为 1；vLLM 版本和参数；GPU（1x L40S 48 GB）；提示词集、`max_tokens` 和采样参数；开启流式；只要开启切分，HAMi 配额就是每个副本 11 GiB，卡上同时有 18 GiB 的图像模型和 3 GiB 的语音。

**自变量**。并发：1、2、4 个并发任务，每种配置都做。图像编辑：开启（按设计的任务）或关闭（只有规划调用），用来把与图像模型共享 GPU 的代价，同在副本之间切分 GPU 的代价区分开。

**基线**。

| 对比 | 基线 | 处理组 |
| --- | --- | --- |
| GPU 共享 | 一个副本，不用 HAMi 切分 | 两个副本，用 HAMi 切分 |
| 路由（两个副本） | 轮询 | llm-d EPP 缓存感知路由 |

轮询怎么配置，以及单副本基线是保留 11 GiB 的显存限制还是拿到整块 GPU，是 TODO。

**指标**。

| 指标 | 定义 | 单位 | 来源 |
| --- | --- | --- | --- |
| TTFT (p50, p95) | 从请求到达到第一个输出 token 的时间 | s | vLLM `vllm:time_to_first_token_seconds`（直方图）；网关视角：Agentgateway `agentgateway_gen_ai_server_time_to_first_token` |
| Token 间时延 (p50, p95) | 相邻两个输出 token 之间的时间 | s | vLLM `vllm:inter_token_latency_seconds`（直方图）；EPP 视角：`llm_d_epp_request_streaming_itl_seconds` |
| 每秒输出 token 数，按副本 | 一个副本生成 token 的速率 | tokens/s | vLLM `vllm:generation_tokens`（计数器），按 Pod 求速率 |
| 每秒输出 token 数，合计 | 各副本速率之和 | tokens/s | 同上，对各 Pod 求和 |
| 端到端请求时延 (p50, p95) | 从请求到达到最后一个 token 的时间 | s | vLLM `vllm:e2e_request_latency_seconds`（直方图）；网关视角：Agentgateway `agentgateway_gen_ai_server_request_duration` |
| 前缀缓存命中率 | 前缀缓存命中数除以前缀缓存查询数，按副本 | ratio | vLLM `vllm:prefix_cache_hits` / `vllm:prefix_cache_queries`（计数器） |
| KV cache 使用率 | 在用的 KV cache 块所占的比例，按副本 | ratio | vLLM `vllm:kv_cache_usage_perc`（gauge） |
| 请求分布 | 每个副本所服务的请求占比 | ratio | llm-d EPP `llm_d_epp_scheduler_attempts_total`，按 endpoint；交叉核对：vLLM `vllm:request_success`，按 Pod |
| GPU 利用率 | 物理 GPU 的利用率 | percent (0-100) | HAMi `hami_host_gpu_utilization_ratio` |
| 每个副本的 GPU 显存与配额 | 一个副本的 vGPU 已用显存与其限制 | bytes | HAMi `hami_vgpu_memory_used_bytes` 和 `hami_vgpu_memory_limit_bytes` |
| 队列深度 | 等待中的请求数，按副本 | requests | vLLM `vllm:num_requests_waiting`（gauge）；EPP 视角：`llm_d_epp_per_endpoint_queue_size` |
| 错误率 | 失败的请求数除以全部请求数 | ratio | Script（客户端）；交叉核对：`llm_d_epp_request_error_total` / `llm_d_epp_request_total` |

| 图像编辑时延 (p50, p95) | 从编辑请求到达网关到图片返回的时间 | s | Script（客户端，在演示应用处）；网关视角：Agentgateway 对图像路由的 `agentgateway_gen_ai_server_request_duration`，前提是它对该路由有记录（未核实）；vLLM-Omni 的指标名是 TODO |
| 有编辑在运行时的 TTFT | 与某次图像编辑重叠的规划调用的 TTFT，对比不重叠的 | s | Script：把每个请求的 TTFT 与编辑的开始和结束时间戳关联起来 |
| 图像模型的 GPU 显存与配额 | 图像模型的 vGPU 已用显存与其限制 | bytes | HAMi 对该容器的 `hami_vgpu_memory_used_bytes` 和 `hami_vgpu_memory_limit_bytes` |
| 每个请求的路由时间 | 一次规划调用里，网关等待 EPP 应答的时间 | ms | Trace：网关为它对 EPP 的 callout 产生的 span（源码里有；它的名字没有观察到：TODO），以及其中 EPP 的 span `request`、`run_scheduler_profile`、`filter_endpoints`、`scoring`、`pick_endpoints`（source：llm-d 的 `tracing.md`） |
| 每个请求的副本 | 服务某次规划调用的副本 | name | Trace：网关 span 的属性 `inferencepool.selected_endpoint`（source；没有观察到）。交叉核对：vLLM span 的 resource，其属性名是 TODO |
| 每个请求的引擎时间 | 一次规划调用在 vLLM 内部的时间 | ms | Trace：vLLM 的 span `llm_request`（source）；它表示排队和解码时间的属性名是 TODO |

说明：

- 在 Local 方案里，这个实验只能对着 `llm-d-inference-sim` Pod 演练路由机制。它们的时延是配置出来的，tokenizer 是近似的，也没有 GPU，所以这张表里没有一个指标在那里算得上测量结果（[`../docs/compatibility.md`](../docs/compatibility.md)，K13 到 K15 行）。
- HAMi 的 vGPU 指标描述的是由 HAMi 管理的容器。在不切分的基线里它们是否存在，没有核实；宿主机级别的 `hami_host_gpu_memory_used_bytes` 是后备。
- 上游说明 `agentgateway_gen_ai_server_request_duration` 的单位是秒，但没有给出 `agentgateway_gen_ai_server_time_to_first_token` 的单位；使用之前要确认。
- 网关和 EPP 的视角包含路由时间，所以预期它们与 vLLM 的视角不同。这个差值的大小本身就值得关注。

## 2. 安全的 Agent 执行

![OpenSandbox 之下沙箱 Pod 可以使用的三种运行时：runc、gVisor 和 Kata Containers，以及沙箱的两条出站路径](../docs/assets/diagrams/sandbox-runtimes.svg)

*实验的三组就是中间的三种运行时；出站检查用的是底部的路径。（图中文字为英文。）*

**研究问题**。在按需创建的沙箱里运行 agent 生成的代码时，每种可选的沙箱运行时（runc、gVisor、Kata Containers）在启动时间和资源上的代价是多少？每种各提供哪些隔离特性？

沙箱之下的运行时是可选择的，按负责人 2026-11-27 的决定，默认是 gVisor，Kata 是可选项（[`../docs/sandbox-options.md`](../docs/sandbox-options.md)）。这个实验原本是 Kata 对 runc 的两方对比。现在是三方对比，而且正是它给这个默认值提供测量依据：选 gVisor 靠的是安装工作量和一次本地验证，不是云上目标环境的数字。它对硬件也有影响：负责人让 `cp-0` 保持裸金属（只有 Kata 那一组需要），直到这个实验跑完，之后再重新考虑。

**链路追踪和网关的工具路径带来什么**。agent 运行的命令现在作为工具调用经 Agentgateway 到达沙箱，所以网关能看到每一条：

- **每种运行时下工具调用的耗时**。网关为一次工具调用产生的 server span，持续时间与工具本身一样长，并带有工具名（`compatibility.md`，N34）。这是对 "工作负载减速" 和 "沙箱在任务中的占比" 的第二种独立读数，取自沙箱之外，对三种运行时都一样。
- **在真实路径上做出口检查**。隔离检查清单里的网络检查，可以按 agent 会采用的方式来做，即作为经网关的一次工具调用；这次尝试被网关的 egress 监听器以 `403` 拒绝，计入带 `listener="egress"` 和 `route="inference/sandbox-egress-deny"` 的 `agentgateway_requests_total`，并留下日志和 trace（P10、P11、P16）。在它后面，`NetworkPolicy` 仍然封闭一切不走代理的流量，而这一层仍然什么都不报告（N21、P14），所以检查清单两者都测。
- **谁可以调用什么**。检查清单新增一行：用 agent 的密钥只能列出并调用被允许的那个工具；生命周期相关的工具是隐藏的（N6）。

OpenSandbox 自己不给 trace 添加任何东西：它的 server、controller 和 `execd` 都不产生 trace（N41）。它的 OTLP 指标仍然没有被采集：Jaeger 只配置了接收 trace，所以下面关于接线的 TODO 仍然成立。

**假设（未检验）**。每个沙箱的启动时间和内存按 runc、gVisor、Kata 的顺序递增。runc 通不过内核边界检查。gVisor 通过内核边界检查，但通不过虚拟机边界检查。Kata 两项都通过。在系统调用很多的工作上，例如读写图像文件，gVisor 比另外两者都慢。

**新工作负载带来的变化**。每个任务有它自己的沙箱，任务开始时创建，结束时删除，在里面运行的第一件事是解码一张不可信的上传图片。因此启动时间落在观众要等的路径上，除了单独报告，还要作为任务的占比来报告。执行的命令是演示的 "normalise" 脚本，作用于一张固定的测试照片。演示是否保留一个预热好的沙箱池，是演示的设置；实验在关闭沙箱池的情况下测量冷启动。

**受控变量**。沙箱镜像（已预拉取）；沙箱的 CPU 和内存的 request 与 limit；节点；OpenSandbox 的版本和配置；执行的命令；计时创建期间没有其他沙箱在运行。

**自变量**。沙箱 Pod 的容器运行时：`runc`、`gvisor`、`kata`。

**基线**。runc（集群的默认运行时，没有隔离），对比 gVisor（本实验环境给沙箱用的默认值）和 Kata Containers（可选项）。三种配置都已存在：`make deploy SANDBOX_RUNTIME=<name>` 把 `components/opensandbox/runtime-<name>.yaml` 叠加到 OpenSandbox 的 values 上，而一个 OpenSandbox server 只套用一种运行时，所以实验在各组之间重新部署 server（或者像上游指南描述的那样，并排运行三个 server）。Kata 需要 KVM，所以它那一组只能在 Cloud 的裸金属节点上运行，或者在 Local 的 Lima 下运行；runc 和 gVisor 两组在哪里都能运行。

**指标**。

| 指标 | 定义 | 单位 | 来源 |
| --- | --- | --- | --- |
| 冷启动到就绪 (p50, p95) | 从调用创建 API 到沙箱就绪的时间 | ms | OpenSandbox lifecycle server 的 `opensandbox.sandbox.create.duration`（OTLP 直方图，由 SDK 上报）；交叉核对：Script |
| 冷启动到第一条命令 (p50, p95) | 从调用创建 API 到第一条命令执行完毕的时间 | ms | Script（客户端时间戳）；单看执行部分：OpenSandbox execd 的 `execd.execution.duration` |
| 每个沙箱的内存开销 | 运行时在工作负载之外使用的内存 | bytes | Kata：`kata_shim_pod_overhead_memory_in_bytes`（经 kata-monitor）。gVisor：指标名 TODO；后备：Script（节点上该沙箱的 `runsc` 和 `gvisor_sentry` 进程的常驻内存）。runc：kubelet cAdvisor 的 `container_memory_working_set_bytes` 给出的 Pod 总量，与同一工作负载对比 |
| 每个沙箱的 CPU 开销 | 运行时在工作负载之外使用的 CPU | percent | Kata：`kata_shim_pod_overhead_cpu`（经 kata-monitor）。gVisor：指标名 TODO。runc：kubelet cAdvisor 的 `container_cpu_usage_seconds_total`，与同一工作负载对比 |
| 销毁时间 (p50, p95) | 从调用删除 API 到沙箱 Pod 不再存在的时间 | ms | Script（删除调用的时间戳和 Kubernetes API watch）；组件的指标名 TODO |
| 残留资源 | 任务结束后剩下的沙箱 Pod | count | Kubernetes API（Script） |
| 工作负载减速 | 演示的 "normalise" 脚本处理固定测试照片的时间，除以它在 runc 下的时间 | ratio | Script（执行时间取自 OpenSandbox execd 的 `execd.execution.duration`，或取自客户端） |
| 沙箱在任务中的占比 | 从任务开始到沙箱就绪的时间，除以任务的总时间 | ratio | Script（演示应用各阶段的时间戳） |
| 工具调用耗时 (p50, p95) | 从网关收到一次 `command_run` 工具调用到返回结果的时间 | ms | Trace：网关的 server span `tools/call`，带属性 `gen_ai.tool.name` 和 `mcp.target`（probe）。调用量的交叉核对：Agentgateway 的 `agentgateway_mcp_requests_total`，按 `server` 和 `resource`（probe） |

说明：

- OpenSandbox 通过 OTLP 导出指标，而不是提供 Prometheus 抓取端点。要把它们送进 Prometheus，需要一个 OTLP receiver 或 collector；这部分接线是 TODO，由此产生的 Prometheus 指标名也是。
- Kata 的开销 gauge 是在 Go shim 的源码里核对的。设计现在用的是 Rust 运行时（`kata-qemu-runtime-rs`），在那里没有找到 `kata_shim_pod_overhead_*`；在这种配置下 `kata-monitor` 是否导出它们，未知（[`../docs/compatibility.md`](../docs/compatibility.md)，E11 行）。
- 在 arm64 上的一次本地验证里，有两个 `kata-qemu-runtime-rs` 沙箱在运行时抓取了 kata-monitor 4.4.0，没有发现任何 `kata_shim_pod_overhead_*` 序列（`compatibility.md`，K25 行）。这是开销必须用别的办法测量的第一条依据；它没有在云上目标环境检查过。
- 同一次验证里，在 Mac 的嵌套虚拟化之下，Kata 从 Pod 创建到 Ready 约 20 s，runc 不到 1 s（K9 行）。它被记录为一次可行性观察，不是这个实验的结果。
- 第二次验证在同一台 Mac 上的 OrbStack 虚拟机里进行：gVisor 和 runc 从 Pod 创建到 Ready 都是约 1 s，gVisor 下一次 OpenSandbox 创建调用约 2 s，每个沙箱的 gVisor 进程约 60 MiB（M4、M5 行）。这些是可行性观察，所在的虚拟机与上面 Kata 的数字不同，所以两者不构成对比。
- "工作负载减速" 是新增的：gVisor 的代价是按每次系统调用付的，而不是在启动时付的，所以只看启动时间会高估它。
- Kata 的开销 gauge 和 cAdvisor 的数字不是同一种测量。cAdvisor 是否把 Kata 虚拟机计算在内，没有核实，所以在报告任何开销数字之前，必须先验证对比方法。

**隔离检查清单**。隔离按每项检查、每种运行时报告通过或不通过，而不是报告成一个数字。每项检查都是脚本在沙箱里或对着集群运行的一条命令。

| 检查 | 通过条件 |
| --- | --- |
| 内核边界 | 在沙箱里看到的内核版本与宿主节点的不同。预期：runc 不通过；gVisor 通过（它报告自己的版本，验证里是 `4.19.0-gvisor`）；Kata 通过 |
| 虚拟机边界 | 沙箱作为某个 hypervisor 的客户机运行：节点上有它对应的 QEMU 进程，沙箱看不到宿主机的进程或设备树。预期：只有 Kata 通过。这正是 "自己的内核" 和 "自己的机器" 的区别 |
| 宿主机文件系统 | 在沙箱里没有任何宿主机路径被挂载或可读 |
| 宿主机设备 | 在沙箱里访问不到任何宿主机设备，包括 GPU |
| 网络出口策略 | 从沙箱发出三个请求，作为经网关的工具调用来运行：经代理到 `egress-check.invalid` 返回 200；经代理到其他任何主机返回 403，同时网关的出站拒绝计数器加一；绕过代理（`--noproxy`）访问一个地址，以退出码 7 失败。经 OpenSandbox server 的命令仍然可用。同一条 `NetworkPolicy` 和同一个监听器适用于全部三种运行时（在 gVisor 下见到过，P10 到 P15 行；在 Kata 和 runc 下是推断，P19） |
| 工具授权 | 用 agent 的密钥，网关上的 `tools/list` 只返回被允许的工具，对 OpenSandbox MCP server 的其他任何工具（创建、列出、杀掉沙箱）的调用都被拒绝。在一次用替身 server 的验证里见到过（N6 行）。与运行时无关；每次部署检查一次 |
| RuntimeClass | 沙箱 Pod 的 `runtimeClassName` 是被测那一组的（`kata-qemu-runtime-rs`、`gvisor`，runc 则没有） |
| 不可信输入留在里面 | 在沙箱里解码一张故意构造的畸形图片；失败被限制在沙箱里，演示应用的进程从不解析这个文件 |

确切的命令是 TODO。出口机制是把 Agentgateway 的 `egress` 监听器作为沙箱的 HTTP 代理，后面再加沙箱命名空间上的一条 `NetworkPolicy`；不使用 OpenSandbox 的按沙箱的 egress sidecar，因为它在 gVisor 下不工作。

## 3. 上下文连续性

![实验 3 的设置：会话 1 把这一轮存入 PowerContext，会话 2 从空白开始并取回它](../docs/assets/diagrams/experiment-3.svg)

*实验设置。计划中；PowerContext 尚未部署。（图中文字为英文。）*

**研究问题**。PowerContext 能否让 agent 在新会话里继续一个任务？它对 token 用量和完成所需的轮数有什么影响？

**新工作负载带来的变化**。任务是一次后续编辑。会话 1 是一个带完整指令的任务（"put everyone on the Moon"）。会话 2 是同一个观众会话里的一个任务，从空的对话开始，它的指令只是一个修饰语（"more dramatic"、"undo the last change"、"same, but at night"）；它要么从同一部手机提交，要么从加入该会话的第二台设备提交，后者就是 "会话交接" 的新形式。验收检查不再是一个能通过的程序，而是对 agent 工具调用的一条规则：编辑作用在会话的当前图片上，并且提示词带有之前的意图。固定的事实集变成一份固定的、有版本的会话脚本（计划：20 个），每个会话都有它预期的图片，以及后续提示词必须保留的词语。

**链路追踪和网关的工具路径带来什么**。验收规则是对 agent 工具调用的规则，而这些调用现在经过网关。每次调用都是一个带工具名的 span（`compatibility.md`，N34），所以 "会话 2 调用了哪些工具、按什么顺序" 可以从网关读出来，而不用从 harness 的会话记录里读，后者的格式仍是 TODO。span 带的是工具名，不带参数，所以检查提示词是否保留了要求的词语，仍然需要会话记录或演示应用自己的记录。按文档，网关为模型调用产生的 span 带有每个请求的 token 数（source：属性 `gen_ai.usage.input_tokens`；没有观察到），这样就能按任务给出 "每个任务的提示词 token 数"，而直方图只有在没有别的东西使用网关时才能给出。PowerContext 可以产生它自己的 trace（N42）；如果它在本实验环境里这样做（N43），它的 span 就能给写入和检索计时，而它的指标名仍是 TODO，还做不到这一点。它的 span 名没有查过，同样是 TODO。harness 不把 trace 上下文传给它（N44），所以那些 span 要按时间去找，而不是按 trace id。

**假设（未检验）**。有记忆时，交接任务的成功率更高，需要的轮数和提示词 token 都比全新会话少，代价是多出记忆写入和检索的时延。

**受控变量**。模型和推理配置；harness 的版本和配置；任务及其验收检查；固定的事实集；会话 1 记录的流程；采样参数；推理路径上没有其他负载。

**自变量**。记忆：是否启用 PowerContext。

**基线**。没有记忆的全新会话（禁用 PowerContext 插件），对比启用 PowerContext 时跟在会话 1 之后的会话 2。

**流程**。会话 1 运行脚本化会话里的第一个任务。会话 2 从空的对话开始，只收到后续指令；它需要从会话 1 得到的东西（哪张图片是当前的、要求过什么、用过哪条提示词）只能通过 PowerContext 获得。

**指标**。

| 指标 | 定义 | 单位 | 来源 |
| --- | --- | --- | --- |
| 召回命中率 | 会话 2 正确检索到的会话 1 的事实（当前图片 id、指令、提示词里的词语）数，除以脚本里的事实数 | ratio | Script（对照会话脚本给检索评分） |
| 交接任务成功率 | 会话 2 用保留了所需词语的提示词编辑当前图片的运行次数，除以 N 次运行 | ratio | Script（对记录下来的工具调用应用规则） |
| 每个任务的提示词 token 数 | 该任务所有模型请求的输入 token 之和 | tokens | Agentgateway 的 `agentgateway_gen_ai_client_token_usage`（直方图，`gen_ai_token_type` 标签）；按请求，Trace：网关 span 的属性 `gen_ai.usage.input_tokens`（source；没有观察到）；交叉核对：harness 的用量记录（格式 TODO） |
| 每个任务的总 token 数 | 该任务所有模型请求的输入加输出 token | tokens | 同上 |
| 完成所需的轮数 | 会话 2 里直到验收检查通过为止的模型轮数 | turns | harness 的会话记录（格式 TODO）；交叉核对，Trace：任务时间窗口内网关为模型调用产生的 span 数，只有并发为 1 时才精确 |
| 记忆写入时延 (p50, p95) | PowerContext 接受一次写入的时间 | ms | PowerContext 的指标名 TODO；Trace：PowerContext 的 span，名字 TODO；后备：Script |
| 记忆检索时延 (p50, p95) | PowerContext 应答一次检索的时间 | ms | PowerContext 的指标名 TODO；Trace：PowerContext 的 span，名字 TODO；后备：Script |

说明：

- PowerContext 的文档写了一个 Prometheus 的 `/metrics` 端点，但从它的文档里核实不了任何指标名，所以它们是 TODO。
- 要从 Agentgateway 的直方图里把一个任务的 token 单独分出来，要求运行期间没有别的东西使用网关，或者有一个按运行区分的标签；用哪一种是 TODO。
- 成功与否按 agent 的工具调用来判断，不看图片。编辑后的图片看起来是否 "更有戏剧性" 不评分；没有计划做图像质量的自动评判。
- 没有记忆时，基线无从知道哪张图片是当前的。从构造上它就预期会失败；有信息量的是代价这一面（token、轮数、时延），以及有记忆但后续指令仍然出错的那些情况。
- 召回只对照固定的事实集评分。评分规则（值完全匹配，还是判定等价）是 TODO，必须在第一次运行之前定下来。

## 指标名称的来源

2026-11-26 在 `versions.yaml` 里固定的 tag 处检查。此后 vLLM 固定的版本从 v0.34.0 改到了 v0.31.0；上面用到的每个 vLLM 指标名都在 v0.31.0 的 `vllm/v1/metrics/loggers.py` 里重新检查过，都存在。

| 组件 | 在哪里检查的名字 |
| --- | --- |
| vLLM | `vllm/v1/metrics/loggers.py`, `docs/usage/metrics.md` |
| llm-d | `docs/operations/observability/router-metrics.md` |
| HAMi | `cmd/vGPUmonitor/metrics.go`, `cmd/scheduler/metrics.go` |
| Kata Containers | `src/runtime/pkg/containerd-shim-v2/shim_metrics.go`, `docs/design/kata-2-0-metrics.md` |
| Agentgateway | `schema/metrics.md`, `crates/agentgateway/src/telemetry/metrics.rs` |
| OpenSandbox | `docs/guides/telemetry.md` |
| cAdvisor（在 kubelet 里） | `google/cadvisor` 里的 `docs/storage/prometheus.md`，默认分支，没有固定版本 |
| PowerContext | 没有核实 |
| DeepSeek Harness | 没有核实 |

span 名和属性名，2026-11-27 随链路追踪加入：

| 组件 | 在哪里检查的名字 |
| --- | --- |
| Agentgateway，span | v1.7.0 的 `crates/agentgateway/src/telemetry/log.rs` 和 `mcp/upstream/mod.rs`（`gen_ai.tool.name`、`mcp.target`、`mcp.method.name`、`inferencepool.selected_endpoint`、`gen_ai.usage.input_tokens`）；前三个、span 名 `tools/call`，以及指标 `agentgateway_mcp_requests_total` 及其标签，在本地验证里也见到过 |
| llm-d EPP，span | llm-d v1.0.0 里的 `docs/operations/observability/tracing.md`；llm-d-router v1.0.0 里的 `pkg/epp` |
| vLLM，span | v0.31.0 的 `vllm/tracing/` 和 `vllm/v1/engine/output_processor.py`（只有 span 名 `llm_request`；属性名这里没有列出） |
| vLLM-Omni、OpenSandbox、DeepSeek Harness | 在固定的版本下不产生 trace span（`compatibility.md`，N40、N41、N44） |
| PowerContext，span | 没有核实 |
