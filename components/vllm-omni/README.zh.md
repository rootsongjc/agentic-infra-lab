---
title: components/vllm-omni
source_hash: fd0389d1fc06e0ad
---

[vLLM-Omni](https://github.com/vllm-project/vllm-omni) 提供输出不是文本的模型的服务。在这里，它为 Cloud 方案里照片演示的图像编辑模型提供服务：FLUX.2 [klein] 4B（Apache-2.0），在 Agentgateway 之后应答 `/v1/images/edits`，占用 L40S 上 18 GiB 的 HAMi 切片（负责人 2026-11-27 的决定，纸面预算）。

它被当作推理引擎层的一部分，与 vLLM 并列。对 "一层一个项目" 这样理解是否可以接受，仍要由负责人决定（[`../../docs/deployment-options.md`](../../docs/deployment-options.md) 第 10 节）。

用于 `minimal` 和 `full`。`external-api` 里没有；在 `local` 里，图像编辑是外部 API。

状态：纸面上的配置。`manifests/flux2-klein.yaml`（镜像 `vllm/vllm-omni:v0.30.0`，即 llm-d v1.0.0 的 omni-serving recipe 所带的 tag）由 `make virtual-test` 渲染并做 schema 检查，**未在真实硬件上验证**。没有任何来源覆盖的是：这个模型在这个 server 上、在 HAMi 配额之下的情况（[`../../docs/compatibility.md`](../../docs/compatibility.md)，L9、L14 行）。
