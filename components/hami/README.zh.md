---
title: components/hami
source_hash: d8927cb4c6e16815
---

[HAMi](https://github.com/Project-HAMi/HAMi) 是 GPU 管理层。它把唯一的一块 GPU 切成四份（负责人 2026-11-27 的决定，纸面预算）：两个 vLLM 副本各 11 GiB，图像编辑模型 18 GiB，语音转文字 3 GiB，共 43 GiB。

`external-api` profile 不使用它。

状态：纸面上的配置。`values.yaml`（chart `hami` 2.11.0）。它由 `make virtual-test` 渲染并做 schema 检查，**未在真实硬件上验证**；什么都没有部署。见 [`../../docs/design.md`](../../docs/design.md)。
