---
source_hash: 37bbc05f0bc88f80
title: 首页
description: >-
  在一台 Apple 芯片 Mac 上用 K3s、Agentgateway、llama.cpp 和 OpenSandbox 运行两条 Agent 工作流。
---

# Agentic Infra Lab

在一台 Apple 芯片 Mac 上运行两条 Agent 工作流。OrbStack 内运行单节点 K3s，macOS 上的 llama.cpp 运行 Qwen3-4B。Agentgateway 路由模型和工具调用，OpenSandbox 用 gVisor 运行短时任务。

![Apple 芯片 Mac 上的本地部署架构。模型运行在 macOS 上，演示服务运行在 OrbStack 的 K3s 集群内。](../docs/assets/diagrams/local-deployment-zh.svg)

| 演示 | 可以看到什么 |
| --- | --- |
| [**照片编辑**](demo.md#照片编辑) | 提交一张照片，观察 Agent 调用工具，对比原图和结果。也可在同一页面运行网关限流和沙箱出站检查。 |
| [**Kubernetes 发布故障排查**](demo.md#kubernetes-发布故障排查) | 诊断演示 Deployment 的就绪故障，查看 Agent 的证据，确认范围明确的修复，然后检查流量能否到达 Service。 |

标准安装会部署照片演示。发布故障演示复用同一套本地环境，通过单独的命令安装。两个演示都从目录页进入。

[查看两个演示](demo.md) · [安装实验环境](try-it.md) · [查看技术栈](stack.md)
