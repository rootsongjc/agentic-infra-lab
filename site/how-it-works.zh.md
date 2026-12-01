---
title: 工作原理
source_hash: f121097306c1d539
---

三件事，按一个任务遇到它们的顺序讲：请求路径、沙箱和它的出口、trace。

## 请求路径

![Cloud 设计的请求路径：手机、网关的三个监听器、演示应用与 harness、推理、执行、上下文，以及路径之外的组件](../docs/assets/diagrams/architecture-zh.svg)

*Cloud 方案设计中的请求路径，尚未部署。在 Local 里，网关直接访问 Mac 上的 llama.cpp，没有 vLLM 和 HAMi。*

网关只有一个，就是 Agentgateway，它有三个监听器：

- **公开监听器**：演示应用的页面从这里访问。按设计观众的手机也走这里，已实现的演示里只有主持人的页面。限流就设在这里。
- **内部监听器**：agent 的模型调用和工具调用都走这里。工具集中在一个 MCP 端点 `/mcp` 上，需要密钥，每个工具有一条规则。这个监听器不对外公开。
- **出口监听器**：沙箱的 HTTP 代理，下一节讲。

演示应用把每个任务交给 agent 循环，也就是 DeepSeek Harness。之后有三条路径：

- **推理**：harness，网关，模型。在 Local 里，模型是 llama.cpp 上的 Qwen3-4B。在 Cloud 的设计里，网关先问 llm-d 该由哪个 vLLM 副本回答，这些副本通过 HAMi 共享一块 GPU。
- **执行**：harness，网关，OpenSandbox，沙箱 Pod。
- **上下文**：harness，PowerContext，seekdb。这条路径不经过网关，目前也还没有部署。

## 沙箱和它的出口

![agent 的工具调用经 Agentgateway 和 OpenSandbox 到达沙箱 Pod；Pod 可以使用的三种运行时：runc、gVisor 和 Kata Containers；以及离开沙箱的两条路](../docs/assets/diagrams/sandbox-runtimes.svg)

*从 agent 的工具调用到沙箱 Pod，三种运行时，以及两条出路。图中的标注是英文。*

OpenSandbox 为每个任务创建一个 Pod。Pod 下面用哪种运行时，是一个可选的设置：

| 运行时 | 隔离方式 | 需要什么 |
| --- | --- | --- |
| gVisor（默认） | 每个沙箱一个用户态内核。隔离强，但不是虚拟机 | 没有特别要求，在 OrbStack 里和任何节点上都能跑 |
| Kata Containers（可选） | 每个沙箱一台虚拟机，有自己的内核 | KVM：裸金属，或者 Mac 上的 Lima 虚拟机 |
| runc | namespace 和 cgroup，共用节点的内核。用作对比的基线 | 无 |

三种运行时下，出口都一样：

- 沙箱拿到的 HTTP 代理就是网关的出口监听器。除非有一条路由写明了目的主机，否则网关返回 403。演示里一个目的地都没有放行。每次拒绝都有状态码、计数器、日志和 span，所以能展示出来。
- 不走代理的流量，全部由 Kubernetes 的 `NetworkPolicy` 拒绝。这一部分没有任何痕迹：不产生事件，也没有计数器。

这套做法是在一台 Apple 芯片的 Mac 上，从 gVisor 沙箱里试过的。Kata 和 runc 下没有试过，x86_64 上也没有试过。

<!-- source: docs/demo.md "Not probed: under Kata or runc, on x86_64" -->

## trace

![一个任务的 trace 包含什么：任务、沙箱、带有模型调用和工具调用的 agent 运行、图像编辑，以及一次被拒绝的出站请求](../docs/assets/diagrams/one-trace.svg)

*一个任务的 trace 里有什么，没有什么。图中的标注是英文。*

Jaeger 只有一个 Pod。它直接接收 span，不经过 collector，数据存在内存里。在 Local 里默认关闭，加上 `TRACING=on` 才会安装。

一个任务就是一条 trace：

1. 每个任务有一个 trace id。演示应用用它发送自己的 span：任务本身、各个阶段、图像编辑。
2. agent 带着同一个 trace id 运行。harness 在每次模型调用和工具调用里都带上它。
3. 网关为每一次调用生成一个 span，归到同一条 trace 里。

trace 里看不到的部分：沙箱内部、图像模型内部，以及 harness 自己的每一轮。这三者都不产生 span。在 Cloud 的设计里，模型那一段还会有来自 llm-d 和 vLLM 的 span。这是计划，还没有跑过。

下一步：[已经完成的和接下来要做的](roadmap.md)。
