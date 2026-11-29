---
title: components/kagent
source_hash: 78b40040f2b7130e
---

[kagent](https://github.com/kagent-dev/kagent) 是 Agent 控制面。它是可选模块，只在 `full` profile 里部署，不在 harness 的必经路径上。

**kagent 1.0.1 依赖 Agent Substrate**，并与它共用一个 PostgreSQL；`full` profile 两者都安装（[`../agent-substrate/`](../agent-substrate/)；负责人的决定，2026-11-27）。

状态：纸面上的配置。`values.yaml`（chart `kagent-crds` 和 `kagent` 1.0.1；P2，仅 `full` profile）：本实验环境的模型 provider，以及 `kagent install --dry-run` 导出的 Substrate 设置。[`install-config.yaml`](install-config.yaml) 是 kagent CLI 的配置：`make deploy-kagent PROFILE=full`（`hack/deploy-kagent.sh`）用它安装 Agent Substrate 和 kagent。这个脚本用这些 values 对着一个一次性的本地 K3s 运行过一次：网关之后的 Qwen3-4B 的 `ModelConfig` 被接受；没有运行过任何 agent，它后面也没有网关或模型（`docs/compatibility.md`，Q5、P29）。它由 `make virtual-test` 渲染并做 schema 检查，**未在真实硬件上验证**。见 [`../../docs/design.md`](../../docs/design.md) 第 3.10 和 3.10a 节。
