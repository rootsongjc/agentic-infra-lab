---
title: 路线图
source_hash: 8b9c055ce7049fb4
---

状态：下面的阶段都还没有在真实的基础设施上开始。现有的是设计、对已固定版本的纸面检查，以及对 Local 方案的一次性可行性验证（见下面两节）。在那之后，仅就 Local 方案而言：`make provision` 到 `make verify` 可以在一台 Mac 上拉起整套栈（[`local.md`](local.md)），演示应用的第一版可以端到端运行演示的第一幕和第三幕，图像由外部提供方编辑（[`apps/demo`](../apps/demo/README.md)）。舞台摄像头工具已在 2026-11-28 取消，会场照片从手机上传。各阶段按优先级排列，不按日期。

按负责人 2026-11-27 的决定，有两种部署方案：Cloud 和 Local（[`deployment-options.md`](deployment-options.md)）；有代表性的工作负载是现场照片编辑演示（[`demo.md`](demo.md)），它取代了早先的编码 agent 任务。同一天起，这个演示改为三幕，所有工具调用都经过 Agentgateway，增加了舞台摄像头和分布式链路追踪。下面的阶段除非另有说明，都指 Cloud 路径。

![路线图的各个阶段：已完成的部分、P0 各阶段、P1 和 P2](assets/diagrams/roadmap.svg)

*各阶段一览。实线：已完成，或在有标记处部分完成；虚线：尚未开始。（图中文字为英文。）*

## 已完成：设计与纸面兼容性检查

- 一份具体方案：[`design.md`](design.md)。
- 一份针对已固定版本的兼容性矩阵，每条论断都附有依据和状态：[`compatibility.md`](compatibility.md)。
- 每个组件的 values 文件、清单，以及各 profile 的安装步骤。
- `make virtual-test`：拉取已固定版本的 chart，渲染，按 Kubernetes 和 CRD 的 schema 校验，并检查镜像 tag，不需要集群。它在 pull request 上运行。

这不是验证。它只说明这些固定版本的制品存在、能渲染、符合 schema，并且 API 版本彼此一致。它说明不了 GPU、驱动、KVM、Kata、调度、运行时行为或性能；`compatibility.md` 里列出的未知项，只有下面的 P0 阶段才能给出答案。

## 已完成：两种方案和演示的设计；本地可行性验证

- [`deployment-options.md`](deployment-options.md) 和 [`demo.md`](demo.md)。
- `local` profile，由 `make virtual-test` 检查，包括镜像架构。
- 在负责人的 Mac Mini 上做的一次验证（2026-11-27），在一次性虚拟机里：嵌套 KVM、K3s 1.37、带两处覆盖配置的 Kata、OpenSandbox 的创建/执行/删除、Agentgateway 到原生模型服务、llm-d EPP 对接模拟器、内存数字。只跑了一次；虚拟机已删除。

这同样不是验证。它说明 Local 方案在那台机器上可行。它还为 Cloud 的三个未知项给出了初步证据（OpenSandbox 在 1.37 上、llm-d 在 Agentgateway v1.7.0 之后、Kata 的开销指标），但只在 arm64 上。

## 已完成：三幕演示的设计；第三次本地验证

- [`demo.md`](demo.md) 第二版：三幕、带时间的脚本、经 Agentgateway 的工具、两次安排好的拦截、trace、舞台摄像头和投票。
- Jaeger 已固定版本并加入每个 profile，`local` 里有开关；网关的 MCP 端点，带密钥和逐工具的策略；一个公开监听器，带演示的路由和限流。这些都由 `make virtual-test` 渲染，它为此多了两项检查和一个关闭追踪的变体。
- 在 Mac Mini 上做的第三次验证（2026-11-27），在一次性虚拟机里：应用了这些清单，尚不存在的代码用替身代替。经网关的工具调用、限流、以工具结果形式出现的出口拦截，以及 Jaeger 里网关的 trace，都看到了实际效果（`compatibility.md` N 节）。只跑了一次；虚拟机已删除。
- 负责人对可观测性方案 V1 的决定（2026-11-27），以及为它做的第四次验证：harness SDK 把每个任务的 trace上下文带过网关，以及 gVisor 沙箱的 HTTP 出口被网关的一个监听器拒绝，两者都看到了实际效果；Agent Substrate 和 kagent 装在了这套栈旁边（`compatibility.md` P 节）。egress 监听器在每个 profile 里都有；Substrate 在 `full` 里。

这不是验证：那次验证里没有模型、没有 harness、没有 EPP、没有 gVisor，也没有 PowerContext，演示需要的两段代码当时也还没有写。

## P0：后续步骤等待的决定

来自 `deployment-options.md` 第 10 节和 `demo.md` 第 8 节。沙箱方面的问题已经决定（默认 gVisor，保留 OpenSandbox，`cp-0` 暂时用裸金属）。阻塞工作的有：Local 方案的外部图像服务商；观众的手机如何访问演示；隐私条款。来自三幕演示的（`demo.md` 第 8 节，第 11 到 22 项），阻塞工作的有：链路追踪后端（设计里已定为 Jaeger）；出口拦截如何编排；Cloud 方案里的摄像头；两段代码的规模和位置。

## P0：Local 方案端到端

不需要云上花费，所以可以先做。在 Mac Mini 上安装 llama.cpp，创建一台带 K3s 和 gVisor 二进制的 OrbStack 虚拟机（只有选用 Kata 时才用 Lima），拉起 `local` profile，在 arm64 上构建 PowerContext 镜像（未试过），然后用一个演示应用的替身，手动让一个任务走完 `demo.md` 第 3 节里的每一跳。凡是模拟的东西，都继续标注为模拟。gVisor 作为默认运行时还有一个未决点，也最先在 Local 里解决：在 gVisor 沙箱里运行演示的两个沙箱脚本（解码并规范化上传的照片；给结果加标签并生成缩略图）（`compatibility.md`，M12）。

## P0：演示应用和摄像头工具

已完成一部分：应用已有第一版，能在 Local 方案里运行第一幕和第三幕（[`apps/demo`](../apps/demo/README.md)），没有 PowerContext，因此没有记忆；第二幕没有构建。摄像头工具已取消。下面是当初写下的计划：

两段新代码（`demo.md` 第 6 节）。先针对 Local 方案来写。摄像头工具较小，可以单独尝试：网关之后的一个 MCP 工具，运行在 Mac 上，取一帧并上传（`compatibility.md`，N9、N50、N51）。有了应用的镜像，也就有了 OpenSandbox MCP server 的镜像，harness 也就可以第一次对着网关的工具端点运行（N16）。它的第一个里程碑是单独的 agent 循环：DeepSeek Harness 通过固定版本（`0.2.2rc2`）的 SDK 启动，带上 PowerContext 插件，对一条指令给出预期的工具调用。这个插件在上游只针对 CLI `0.2.2-rc.1` 验收过，所以这是第一次尝试这个组合。这样就能在其上构建任何东西之前，先了结随这个决定记下的几条注意事项（SDK 版本与固定的 CLI 版本、插件在 SDK 下的表现、启动时间和内存、profile 自带的 shell 工具；`design.md` R18 到 R21）。

## P0：基础设施兼容性

证明底座能一起工作：Vultr 服务器、gVisor、Kubernetes 和 HAMi；选用 Kata 时，还有 KVM 和 Kata Containers。这个阶段决定用 K3s 还是退回 kubeadm（触发条件：`design.md` 里的 R1）。它需要负责人先决定 GPU 规格和区域。

**尽早检查：OpenSandbox 在 Kubernetes 1.37 上（缺口 G1）**。OpenSandbox 1.2.1 声明支持的最高版本是Kubernetes v1.34；负责人在 2026-11-27 决定留在 1.37 并做真实测试。K3s 在裸金属服务器上一起来就做这项检查；它不需要 GPU，所以不用等 GPU 规格的决定：

1. 用 `SANDBOX_RUNTIME=runc` 安装 OpenSandbox，然后创建一个沙箱，在里面运行一条命令，删除它，并确认 Pod 已经消失。这样可以把 Kubernetes 版本问题和沙箱运行时分开。
2. 用默认的 gVisor 重复一遍。这也是 gVisor 第一次在 x86_64 节点上运行，目前这一点只是推断（`compatibility.md`，M11）；同时也是第一次在沙箱 `NetworkPolicy` 下做出口测试。
3. Kata 装好后，用可选的 Kata 再重复一遍。

本地验证用 Kata 和 gVisor 在 arm64 上跑过这个流程，都通过了（`compatibility.md`，K10、M5）。这支持了上面的决定，但不等于这项检查：那不是 Vultr 服务器。它发现了两件事（没有任何步骤创建 `opensandbox` 命名空间；chart 无法接管预先创建的 `opensandbox-system`，K11），已在每个 profile 里用一个 `namespaces` 步骤和一个 chart 值修好；这个修复只做过纸面检查（F7）。

在第 1 步通过之前，OpenSandbox 在 1.37 上的状态一直是 Unknown（`compatibility.md`，A11）。如果失败，并且错误指向 Kubernetes API，可选的做法依次是：

- 换用更新的 OpenSandbox 版本，如果届时有提高了声明上限的版本；
- **`kubernetes-sigs/agent-sandbox`**，负责人在 2026-11-27 指定的第一后备：它不声明 Kubernetes 版本上限，在一次验证里跑在了 1.37 上，但执行路径要为它重做（`sandbox-options.md` 第 2 节）；
- 向上游报告这个失败，等待修复，或者自己带着补丁；
- 把 Kubernetes 降到 1.34。这会落在 llm-d 文档给出的范围（1.35 到 1.37）之外，因此需要负责人重新决定。

**尽早检查：`full` profile 的集群级设置，要在任何东西依赖它们之前做（风险 R33、R35、R36）**。kagent 依赖的 Agent Substrate 需要 K3s 启动时打开三个 Kubernetes feature gate，并且带来第二套沙箱系统；两者都只在本地验证里看到能工作，当时没有 HAMi、vLLM、llm-d 和 Kata，而且只有一个 arm64 节点（`compatibility.md`，P20、P26、P30）。在上面的基础检查之后，立刻在真实的两个节点上做：

1. 带着这些 feature gate 启动 K3s（`infra/k3s/README.md`），并给 `gpu-0` 打上污点（`nvidia.com/gpu=present:NoSchedule`）。在这个集群上重复基础检查：HAMi 的 device plugin 注册了 GPU，测试 Pod 拿到了配额，gVisor Pod 能启动，选用 Kata 时 Kata Pod 也能启动。如果某一项只在打开 gate 时失败，`full` 就去掉 kagent，它本来就是可选的；`minimal` 不受影响。
2. 推理路径起来之后：在同一个集群上部署一个 vLLM 副本和 llm-d EPP，清单里带上容忍度。
3. `make deploy-kagent PROFILE=full`。确认 `gpu-0` 上没有 `atelet` Pod，并且 GPU 仍然被上报。
4. 在一个 OpenSandbox 沙箱运行时，启动一个 kagent agent（一个 Substrate actor），再反过来做一遍：两套沙箱系统并存于 `cp-0`，在 x86_64 上。

在这项检查做完之前，feature gate 与 HAMi、vLLM、llm-d 和 Kata 的共存，以及两套沙箱系统在超出 "一个空闲 worker" 的情况下的表现，都保持 Unknown（P30、Q11）。

## P0：推理路径

HAMi + vLLM + llm-d + Agentgateway：一块切分的 GPU 上跑两个 vLLM 副本，由 Agentgateway 之后的 llm-d EPP 路由。加上演示之后，同一块 GPU 还要承载图像模型（vLLM-Omni）和语音转文字。切分方式已经决定（2 x 11、18 和 3 GiB），但没有实测。

**尽早检查：一个 LLM 副本能否在 11 GiB 内以 `--max-model-len=8192` 启动**？负责人在 2026-11-27 决定保留 8192 并做测试。HAMi 一注册好 GPU 就做这项检查，要在图像模型、语音或 llm-d 部署之前：

1. 原样部署 `components/vllm/manifests/vllm.yaml` 里的一个副本。
2. 通过的标准：Pod 变为 `Ready`，`hami_vgpu_memory_limit_bytes` 显示 11 GiB，启动日志报告的 KV cache 至少能容纳一个 8192 token 的上下文。记下日志报告的 KV cache 大小和已用显存；它们将替换 `design.md` 第 6 节里的纸面数字。
3. 失败的表现：vLLM 退出，提示 KV cache 装不下 `max_model_len`（或者报 CUDA 显存不足，那属于风险 R3）。这时，也只有在这时，才按顺序执行 `design.md` 风险 R14 里的步骤，一次一步，并记录每一处改动。
4. 在第二个副本运行时重复一遍，然后在图像模型和语音也上了这块卡之后再重复一遍。

之后要看的是：图像模型能否在它的 18 GiB 切片里运行。

## P0：Agent 执行路径

Harness + Agentgateway（MCP）+ OpenSandbox + 所选的沙箱运行时：agent 循环在按需创建的沙箱 Pod 里执行图像处理代码，并通过网关调用它的工具。从网关到沙箱的这一半用 runc 验证过；用 gVisor，并且以 harness 作为客户端，还没有跑过。（此前是：MacBook 上的 harness 为编码任务执行代码。）

## P0：上下文运行时

PowerContext + seekdb + harness 插件：记忆和会话交接，现在的形式是从上一张图片继续的后续指令。

## P0：演示本身

对着时钟彩排三幕（`demo.md` 第 9 节和第 12 节）：每个主题的舞台任务、后续指令、摄像头及其后备方案、用真实手机做的点击、出口演练及其对照、舞台任务的 trace、故障应对阶梯的每一步；然后录下一次完整的运行。在 Cloud 方案里，先做经隧道的摄像头工具（N11），以及点击压力下的公开入口（风险 R29）。

## P1：可观测性与实验

链路追踪在这里和指标汇合：EPP 和 vLLM 的 span 在网关的 span 之外还能提供什么，要到 Cloud 集群上才第一次看得到（`compatibility.md`，N37）。

实验 2 的影响不止于它自己的结果：在它跑完之前，`cp-0` 保持裸金属，因为它的 Kata 一组需要 KVM。**之后要重新考虑 `cp-0` 是否需要裸金属**（负责人 2026-11-27 的决定）；默认的 gVisor 不需要。

Prometheus、Grafana 仪表盘，以及 [`../experiments/`](../experiments/) 里的三个实验。

## P1：自动化与可复现性

为每个 profile 端到端实现各个 `make` 目标（`provision` 到 `destroy`），所有版本都取自 `versions.yaml`。

## P2：kagent / 平台

加入 kagent，作为可选的 agent 控制面（`full` profile）。

kagent 1.0.1 依赖 Agent Substrate。按负责人 2026-11-27 的决定，`full` profile 会安装它，但只是作为 kagent 的依赖（[`design.md`](design.md) 第 3.10a 节）。这个阶段在云上目标环境要做的事：

- 先做 "P0：基础设施兼容性" 里的那项尽早检查：真实节点上的 feature gate 和污点，以及两套沙箱系统并存。
- `make deploy-kagent PROFILE=full`：用 `kagent install` 和本仓库的 values 安装 Substrate（kagent 的 fork，v1.0.0）和 kagent。已写好，并在本地跑过一次（`compatibility.md`，Q5）；没有在云上目标环境跑过。
- 经网关在 Qwen3-4B 上运行一个 kagent agent（P29、H4）。

已在本地安装过两次，一次用 kagent 的默认值，一次用本仓库的 values；没有运行过 agent（`compatibility.md`，P23、Q5）。
