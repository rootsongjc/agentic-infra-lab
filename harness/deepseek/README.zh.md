---
source_hash: e055fd3c5dfd9e3b
title: DeepSeek Harness
---

# DeepSeek Harness

两个演示都在集群中使用固定版本的 DeepSeek Harness Python SDK。SDK 将自带的运行时作为子进程启动。[agent.py](../../apps/demo/ail_demo/agent.py) 为当前任务生成 profile，让模型和 MCP 走 Agentgateway，传递任务的追踪上下文，同时禁用内置工具。

照片 worker 通常会提前启动下一个运行时。发布控制台在诊断开始时启动运行时，使用专属指令和只读 MCP 入口。详见[实现设计](../../docs/design.md)。
