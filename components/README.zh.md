---
title: components
source_hash: 2a6a6996df0522f0
---

每个集群内组件一个目录。每个目录里只放该组件的 Helm values 或清单，别的都不放，用的都是官方 chart 和官方集成方式。

| 目录 | 层 | 项目 |
| --- | --- | --- |
| [agentgateway/](agentgateway/) | AI 与 Agent 网关 | Agentgateway |
| [powercontext/](powercontext/) | 上下文运行时、数据库 | PowerContext、seekdb |
| [opensandbox/](opensandbox/) | 沙箱管理 | OpenSandbox |
| [gvisor/](gvisor/) | 沙箱运行时（默认） | gVisor |
| [kata/](kata/) | 沙箱运行时（可选） | Kata Containers |
| [llm-d/](llm-d/) | 推理编排 | llm-d |
| [vllm/](vllm/) | 推理引擎 | vLLM（小模型，以及用于语音的 Whisper） |
| [vllm-omni/](vllm-omni/) | 推理引擎（图像输出） | vLLM-Omni |
| [hami/](hami/) | GPU 管理 | HAMi |
| [kagent/](kagent/) | Agent 控制面（可选） | kagent |
| [agent-substrate/](agent-substrate/) | 不属于演示路径：kagent 的依赖（仅 `full`） | Agent Substrate（kagent 的 fork） |
| [monitoring/](monitoring/) | 指标 | Prometheus、Grafana |
| [jaeger/](jaeger/) | 链路追踪 | Jaeger |
| [demo/](demo/) | - | 不是组件：演示应用的 Gateway 路由、限流和 NetworkPolicy，以及部署它的清单（第一版，只在 `local` profile 里） |
| [namespaces/](namespaces/) | - | 不是组件：每个 profile 最先创建的命名空间 |

状态：纸面上的配置。每个组件都有一份 values 文件或清单，由 `make virtual-test` 渲染并做 schema 检查。这些都**未在真实硬件上验证**；什么都没有部署。
