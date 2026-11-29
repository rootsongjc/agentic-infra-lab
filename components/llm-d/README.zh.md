---
title: components/llm-d
source_hash: 389ebf47db73d94d
---

[llm-d](https://github.com/llm-d/llm-d) 是推理编排层。只用它的 endpoint picker（EPP）和基本路由；Agentgateway 调用 EPP 来选择一个 vLLM 副本。

状态：纸面上的配置。`values.yaml`（chart `llm-d-router-gateway` v1.0.0）。它由 `make virtual-test` 渲染并做 schema 检查，**未在真实硬件上验证**；什么都没有部署。见 [`../../docs/design.md`](../../docs/design.md)。
