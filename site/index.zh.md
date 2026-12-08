---
title: Agentic Infra Lab
source_hash: 4fa76dac74a5131f
---

Agentic Infra Lab 是一套 AI agent 基础设施的参考实现，规模很小：模型、网关、运行代码的沙箱、记忆、指标和链路追踪都有。它不造新的基础设施产品，只是把现有的开源项目组合起来，每一层用一个项目，跑在一个 Kubernetes 集群里，思路和 "Kubernetes The Hard Way" 一样。它是实验环境，不是平台：小到可以从头读到尾，可以反复创建和销毁。

![逐层的技术栈：每一层由哪个项目承担，Cloud 方案和 Local 方案各是什么](../docs/assets/diagrams/overview-zh.svg)

*逐层的技术栈。实线框是今天已经在一台 Mac 上运行的部分，虚线框是计划中或可选的部分，尚未部署。点击任意一张图可以放大。*

## 两种运行方式

| | Local | Cloud |
| --- | --- | --- |
| 用途 | 不花云上费用，先把整套栈跑起来 | 参考部署 |
| 硬件 | 一台 Mac Mini（Apple M4，16 GB），没有 NVIDIA GPU | 两台 Vultr 服务器，一块 L40S 48 GB GPU |
| 小模型 | Qwen3-4B，由 llama.cpp 在 Mac 上直接运行 | 两个 vLLM 副本，通过 HAMi 共享 GPU |
| 图像编辑 | 外部 API | 同一块 GPU 上自托管的开放权重模型 |
| 状态 | **今天可以运行** | **已设计，尚未部署** |

<!-- source: README.md "a Mac Mini (Apple M4, 16 GB), no NVIDIA GPU" -->
<!-- source: README.md "two Vultr servers and one 48 GB L40S" -->

## 今天能跑的部分

下面这些都在 Local 方案里，在一台 Mac 上：

- **每一步一条命令**：五个 `make` 目标负责创建整套栈、逐层检查、再把它删掉。
- **真实的 agent**：DeepSeek Harness 用 Qwen3-4B 做规划，工具调用由模型自己发起。任务不是写死的脚本。
- **所有调用都过同一个网关**：agent 的每一次模型调用和工具调用都经过 Agentgateway。
- **代码在沙箱里运行**：OpenSandbox 为每个任务创建一个 gVisor 沙箱。沙箱只有一条出路，就是网关，而网关会拒绝它。
- **指标和链路追踪**：Prometheus 和 Grafana 已经运行。打开链路追踪后，一个任务在 Jaeger 里就是一条 trace。
- **现场演示的两幕**：一张现场照片交给外部图像模型编辑，大约 20 秒后出现在大屏上（八个任务耗时 17.5 到 21 秒，在一台空闲的 Mac 上用合成测试图片测得）。
- **离线检查**：`make virtual-test` 不需要集群，按固定的版本渲染并校验每一个 chart 和清单。

<!-- source: README.md "A stage job took 17.5 to 21 s (eight jobs, median 18.4 s; 2026-11-29, an idle Mac, a synthetic test picture)" -->

## 计划中、还没有做的部分

- **Cloud 方案**：还没有任何东西在 GPU 或云服务器上跑过。vLLM、基于 HAMi 的 GPU 共享和自托管的图像模型目前只是通过了离线检查的清单。
- **真实的推理路由**：llm-d 在 Local 里是运行的，但它后面是两个模拟器，不是模型副本。
- **记忆**：PowerContext 和 seekdb 还没有部署，所以 agent 在任务之间什么也不记得。
- **演示的第二幕**：观众上传自己的照片。
- **三个实验**（GPU 共享、安全执行、上下文连续性）和这个项目自己的 Grafana 仪表盘。

## 接下来看什么

| 如果你想 | 请看 |
| --- | --- |
| 知道每个项目负责什么 | [技术栈](stack.md) |
| 弄清现场演示展示了什么 | [演示](demo.md) |
| 在自己的 Mac 上跑一遍 | [动手试一试](try-it.md) |
| 跟着一个请求走完整套栈 | [工作原理](how-it-works.md) |
| 了解下一步做什么 | [路线图](roadmap.md) |
| 快速找到答案 | [常见问题](faq.md) |
