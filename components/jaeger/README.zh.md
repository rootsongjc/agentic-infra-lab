---
title: components/jaeger
source_hash: 37245da21521a8c7
---

[Jaeger](https://github.com/jaegertracing/jaeger) 是链路追踪层，2026-11-27 随三幕演示加入，负责人当天确认。一个 Pod 通过 OTLP 接收 trace span，把它们存在内存里，并提供查询 API 和 Jaeger 界面。不部署 OpenTelemetry Collector：Jaeger v2 本身就是按 Collector 构建的，可以直接接收 OTLP。

| 文件 | 是什么 |
| --- | --- |
| [`values.yaml`](values.yaml) | Chart `jaeger` 4.20.1（Jaeger v2.23.0）：接收 OTLP，按 trace 条数设上限的内存存储，查询 API |
| [`manifests/tracing-wiring.yaml`](manifests/tracing-wiring.yaml) | 在别处开启链路追踪的东西：Agentgateway 的链路追踪策略，以及一个环境变量 ConfigMap，PowerContext 在它存在时读取 |
| [`grafana-datasource-values.yaml`](grafana-datasource-values.yaml) | 开启链路追踪时叠加在监控 chart 上：把 Jaeger 作为 Grafana 的数据源 |

llm-d EPP 在 [`../llm-d/values.yaml`](../llm-d/values.yaml) 里开启，vLLM 用 [`../vllm/manifests/`](../vllm/manifests/) 里的一个参数开启；两者只存在于 Cloud 的各 profile 里，那里链路追踪始终开启。在 `local` profile 里，链路追踪**默认关闭**（负责人的决定，2026-11-27）；`TRACING=on` 会安装一个更小的 Jaeger（[`../../profiles/local/jaeger-values.yaml`](../../profiles/local/jaeger-values.yaml)）和网关策略。

哪些组件产生 trace，哪些不产生，以及一个请求怎样成为一条 trace：见 [`../../docs/demo.md`](../../docs/demo.md) 第 10 节。为什么选 Jaeger 而不是 Grafana Tempo：见同一节。

状态：纸面上的配置。它由 `make virtual-test` 渲染并做 schema 检查：每个 profile 都按开启链路追踪检查，`local` 还按关闭（它的默认值）检查。带这些 values 的 chart 和网关策略在一台一次性的本地虚拟机里应用过一次，Agentgateway 的 span 到达了，Jaeger 用了 30 到 48 Mi（`docs/compatibility.md` N 节）。**未在真实硬件上验证**；EPP 和 vLLM 的 span 还没有见到过。
