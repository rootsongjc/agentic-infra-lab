---
title: components/kata
source_hash: a8ce6651015fed7e
---

[Kata Containers](https://github.com/kata-containers/kata-containers) 是沙箱 Pod 的可选运行时（`SANDBOX_RUNTIME=kata`）；默认是 gVisor（负责人的决定，2026-11-27）。每个沙箱是一个带自己内核的 QEMU 客户机。其他所有 Pod 都用集群的默认运行时。Kata 需要节点上有 KVM：在 Cloud 里是裸金属服务器，在 Local 里是带嵌套虚拟化的 Lima 虚拟机。

保留它是为了实验 2，即隔离性的对比，也是为了想要虚拟机级别沙箱的人。其他运行时是 gVisor（[`../gvisor/`](../gvisor/)）和普通的 runc；对比见 [`../../docs/sandbox-options.md`](../../docs/sandbox-options.md)。

状态：纸面上的配置。`values.yaml`（chart `kata-deploy` 4.4.0，RuntimeClass `kata-qemu-runtime-rs`）。它由 `make virtual-test` 渲染并做 schema 检查，**未在真实硬件上验证**；在 Mac 上一台一次性的 Lima 虚拟机里安装过一次（用了 `profiles/local/kata-values.yaml` 里的覆盖项）。见 [`../../docs/design.md`](../../docs/design.md)。
