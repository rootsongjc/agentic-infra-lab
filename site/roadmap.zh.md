---
source_hash: 743ee7558913e4f0
title: 未来计划
description: >-
  查看 Agentic Infra Lab 计划尝试的云端部署和替代组件，了解哪些方案仍待验证。
---

# 未来计划

首版交付范围是 Apple 芯片 Mac 上的本地部署和两个演示。以下方向留待后续验证。

| 方向 | 待验证内容 |
| --- | --- |
| **云上部署** | 在 GPU 基础设施上搭建拟议的 K3s 环境，跑通完整调用链。 |
| **推理与 GPU 共享** | 验证 vLLM 和 vLLM-Omni 的自托管推理、llm-d 路由和 HAMi 分配。目前 llm-d 实验使用模拟后端。 |
| **沙箱与 Agent 平台** | 评估 Kata Containers、其他沙箱管理器，以及 kagent 和 Agent Substrate 的独立平台集成。 |
| **持久化上下文** | 构建和部署 PowerContext 及其存储，验证 Agent 能否跨任务读取上下文。 |
| **可观测性与负载** | 在实际部署中比较替代方案的链路追踪、GPU 指标和并发负载。 |

云上部署目前有方案设计和离线配置检查。
