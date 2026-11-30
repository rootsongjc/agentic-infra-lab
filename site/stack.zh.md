---
title: 技术栈
source_hash: c5ea739164c1df27
---

一层只用一个项目。每一层都由一个现有的开源项目承担，按固定的版本用它的官方 chart 或发行包安装，层与层之间走标准协议。这个项目不写适配器，自己写的代码只有一个很小的演示应用。

![各部分运行在哪里：Local 是一台 Mac Mini，上面有 llama.cpp 和 OrbStack 虚拟机里的一个 K3s 节点；Cloud 是同一 VPC 中的两台 Vultr 服务器](../docs/assets/diagrams/topology-public-zh.svg)

*每个项目运行在哪里。左边是 Local，今天可以运行；右边是 Cloud，只是设计，尚未部署。*

## 逐层说明

| 层 | 项目 | 在这里做什么 | 现状 |
| --- | --- | --- | --- |
| Agent harness | [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) | agent 循环：用模型做规划，调用工具。它通过 SDK 嵌在演示应用的 Pod 里运行 | 已运行 |
| AI 与 agent 网关 | [Agentgateway](https://github.com/agentgateway/agentgateway) | 唯一的网关：模型流量、agent 的工具调用（MCP）、带限流的公开入口，以及沙箱的出口 | 已运行 |
| 沙箱管理 | [OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) | 为每个任务创建一个沙箱，并在里面执行命令 | 已运行 |
| 沙箱运行时 | 默认 [gVisor](https://github.com/google/gvisor)，可选 [Kata Containers](https://github.com/kata-containers/kata-containers) | 把沙箱 Pod 和节点内核隔开。gVisor 给每个沙箱一个用户态内核，Kata 给每个沙箱一台虚拟机 | gVisor 已运行。Kata 需要 KVM，在 Local 里没有自动化 |
| 推理路由 | [llm-d](https://github.com/llm-d/llm-d) | 它的 endpoint picker 决定由哪个模型副本处理请求 | 已运行，后面是两个模拟器 |
| 推理引擎 | Cloud 用 [vLLM](https://github.com/vllm-project/vllm)，Local 用 [llama.cpp](https://github.com/ggml-org/llama.cpp) | 提供小模型 Qwen3-4B | llama.cpp 已运行，vLLM 在计划中 |
| 图像编辑 | Cloud 用 vLLM-Omni 上的 FLUX.2 [klein] 4B，Local 用外部 API | 演示里编辑照片 | 外部 API 已运行，自托管模型在计划中 |
| GPU 管理 | [HAMi](https://github.com/Project-HAMi/HAMi)，CNCF 孵化项目 | 按配额把一块 GPU 分给两个模型副本、图像模型和语音转文字 | 计划中，只在 Cloud |
| 上下文与数据库 | [PowerContext](https://github.com/oceanbase/powercontext) 和 [seekdb](https://github.com/oceanbase/seekdb) | agent 的记忆和会话上下文 | 未部署 |
| 编排 | [K3s](https://github.com/k3s-io/k3s) | 一个 Kubernetes 集群：Local 一个节点，Cloud 两个节点 | 已运行，一个节点 |
| 指标 | [Prometheus](https://github.com/prometheus/prometheus) 和 [Grafana](https://github.com/grafana/grafana) | 抓取并展示各组件的指标 | 已运行。项目自己的仪表盘还没有写 |
| 链路追踪 | [Jaeger](https://github.com/jaegertracing/jaeger) | 一个 Pod，直接接收 span，存在内存里 | 打开后运行（`TRACING=on`） |
| Agent 控制面 | [kagent](https://github.com/kagent-dev/kagent)，连同 [Agent Substrate](https://github.com/agent-substrate/substrate) | 可选，不在演示路径上，其他部分都不依赖它 | 未部署 |
| 机器 | Cloud 用 [Vultr](https://www.vultr.com/)，Local 用 Mac Mini 加 [OrbStack](https://orbstack.dev) | 服务器 | Local 已运行 |

## "后面是模拟器" 是什么意思

Mac 没有 NVIDIA GPU，所以 Local 跑不了两个 vLLM 副本，也谈不上共享 GPU。为了仍然用到 llm-d，Local 把它的 endpoint picker 放在两个模拟的模型服务前面。路由决策是真的，token 和延迟不是，在那里测到的任何数字都不算推理结果。在 Local 里回答 agent 的是真模型：llama.cpp 上的 Qwen3-4B，同样经过这个网关。

## 特意不做的部分

Istio、Redis、Kafka、独立的向量数据库、Argo CD、KEDA、分布式存储、日志平台、身份提供方（IdP）和 OpenTelemetry Collector 都不在范围内。控制面只有一个副本，不做高可用。它是一个实验环境。

## 各层的成熟度

下面几层（Kubernetes、gVisor、Kata Containers、vLLM）已经成熟。上面几层（DeepSeek Harness、PowerContext）变化很快，以后改动会比下面几层多。

图中的项目名称和 logo 是各自所有者的商标，只用来指代这些项目。本项目与它们没有隶属关系，也没有得到它们的背书。

下一步：[一个请求怎样走过这些层](how-it-works.md)。
