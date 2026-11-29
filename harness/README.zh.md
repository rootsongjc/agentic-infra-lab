---
title: harness
source_hash: fbf2323b4408e7a0
---

agent harness 的配置。

- [deepseek/](deepseek/)：DeepSeek Harness。

按负责人 2026-11-27 的决定，harness 是照片编辑演示的 agent 循环，通过它的 SDK 嵌入，运行在集群里，位于演示应用的 Pod 之内。最初的设计是把它作为开发者 MacBook 上的终端程序；那个位置已被取代。见 [`../docs/demo.md`](../docs/demo.md) 第 2 节。它的工具经 Agentgateway 的 MCP 端点访问（那里的第 3 节）。

状态：计划中；这里还没有配置。嵌入它的演示应用已有第一版（[`../apps/demo`](../apps/demo/README.md)），harness 的 profile patch 由应用自己生成。
