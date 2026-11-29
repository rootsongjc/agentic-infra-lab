---
title: components/gvisor
source_hash: c03119434d2f9f33
---

[gVisor](https://github.com/google/gvisor) 是每个 profile 里沙箱 Pod 的默认运行时（负责人的决定，2026-11-27），也是三种可选运行时之一。每个沙箱都有一个用户态内核来应答它的系统调用，所以工作负载不直接调用节点的内核。它不需要 KVM，也不需要嵌套虚拟化，所以在 Mac 的 OrbStack 里也能运行。

这个决定背后的对比见 [`../../docs/sandbox-options.md`](../../docs/sandbox-options.md)。Kata 仍然作为可选项保留（[`../kata/`](../kata/)）。

## 节点上要放什么

gVisor 没有 Helm chart。在 bootstrap 阶段，在每个运行沙箱 Pod 的节点上：

1. 下载节点架构对应的发布包（URL 和版本在 `versions.yaml` 的 `components.gvisor` 里），校验它的 `.sha512`，然后解包。
2. 把 `runsc`、`containerd-shim-runsc-v1` **以及 `gvisor-bin` 目录**安装到 K3s 的 PATH 上的同一个目录里（验证时用的是 `/usr/local/bin`）。没有 `gvisor-bin`，Pod 会以 `sidecar "gvisor_sentry" not usable` 失败。
3. 把 [`node/containerd-runsc.toml`](node/containerd-runsc.toml) 复制到 `/var/lib/rancher/k3s/agent/etc/containerd/config-v3.toml.d/gvisor.toml`，要在 K3s 启动之前做，或者做完之后重启 K3s。
4. 给节点打标签 `agentic-infra-lab/gvisor=true`。

然后由 profile 的 `gvisor` 步骤应用 [`manifests/runtimeclass.yaml`](manifests/runtimeclass.yaml)。

在 gVisor 下，OpenSandbox 按沙箱的 egress sidecar 不工作；出站流量经过 Agentgateway 的 egress 监听器，其余一切由 [`../opensandbox/manifests/sandbox-network-policy.yaml`](../opensandbox/manifests/sandbox-network-policy.yaml) 封闭。

状态：上面的步骤手动做过一次，在 arm64 上，在一台带 K3s v1.37.2 的一次性 OrbStack 虚拟机里（2026-11-27；`docs/compatibility.md`，M3 到 M8 行）。目前还没有东西把它们自动化。`RuntimeClass` 由 `make virtual-test` 渲染并做 schema 检查，但它看不到节点上是否有 `runsc`。**未在云上目标环境验证**，演示自己的代码也还没有在它之下运行过。
