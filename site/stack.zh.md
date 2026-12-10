---
source_hash: dda4a96b01fe2ab6
title: 技术栈
description: >-
  了解 K3s、Agentgateway、llama.cpp、DeepSeek Harness 和 OpenSandbox 在本地实验环境中如何协作。
---

# 技术栈

![Apple 芯片 Mac 上的本地部署架构。模型运行在 macOS 上，演示服务运行在 OrbStack 的 K3s 集群内。](../docs/assets/diagrams/local-deployment-zh.svg)

| 层 | 运行位置 | 在演示中的职责 |
| --- | --- | --- |
| **llama.cpp 和 Qwen3-4B** | macOS | 运行语言模型，由模型决定调用哪些工具。 |
| **K3s** | Mac 上的 OrbStack | 运行演示应用、网关、沙箱服务和 checkout 工作负载。 |
| **Agentgateway** | K3s | 提供浏览器入口，路由模型和 MCP 调用，并实施限流及沙箱代理规则。 |
| **DeepSeek Harness** | K3s 中的演示应用 | 运行 Agent，提供当前工作流可调用的工具。 |
| **OpenSandbox 和 gVisor** | K3s | 在用完即销毁的沙箱里处理照片、校验发布证据。 |
| **Prometheus 和 Grafana** | K3s | 采集和展示指标。发布演示有独立的仪表盘。 |
| **Jaeger** | 启用 `TRACING=on` 的 K3s | 接收网关和应用发出的 span。 |

图像后端是照片应用的一部分。默认生成带标记的本地占位图，配置凭证后即可调用图像编辑服务。

两个演示的调用路径见[工作原理](how-it-works.md)。
