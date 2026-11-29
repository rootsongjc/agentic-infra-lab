---
title: components/vllm
source_hash: b2b9c501c11e2f9a
---

[vLLM](https://github.com/vllm-project/vllm) 是推理引擎：单块 GPU 上同一个开放模型的两个小副本。

模型计划（计划中，没有测量过）：Qwen3-4B，BF16，2 个副本，上下文长度 8192，tensor parallelism 为 1，Hermes 工具调用解析器，在 1x L40S 48 GB 上每个副本 11 GiB 的 HAMi 配额（负责人 2026-11-27 的决定；在纸面上，这对 8192 token 的上下文很紧，见 `docs/design.md` 的风险 R14）。

同一个镜像也为照片演示提供语音转文字：`manifests/whisper.yaml`，Whisper large-v3-turbo，占 3 GiB 的切片。

`external-api` profile 不使用它。

状态：纸面上的配置。`manifests/vllm.yaml`（镜像 `vllm/vllm-openai:v0.31.0`，两个副本）和 `manifests/whisper.yaml`。它由 `make virtual-test` 渲染并做 schema 检查，**未在真实硬件上验证**；什么都没有部署。见 [`../../docs/design.md`](../../docs/design.md)。
