---
title: infra/k3s
source_hash: 987db7c0e4461a1c
---

两台服务器的 Kubernetes bootstrap：关闭 Traefik 的 K3s，单副本控制面。由 `make bootstrap` 使用。

如果 Kata Containers 或 HAMi 在 K3s 的 containerd 上有问题，回退方案是 kubeadm。

**`full` profile 需要三个 Kubernetes feature gate**，为的是 kagent 依赖的 Agent Substrate：`ClusterTrustBundle`、`ClusterTrustBundleProjection` 和 `PodCertificateRequest`，外加 API `certificates.k8s.io/v1beta1`。在 K3s server 上：`--kube-apiserver-arg=feature-gates=<the three>=true`、`--kube-apiserver-arg=runtime-config=certificates.k8s.io/v1beta1=true`、`--kube-controller-manager-arg=feature-gates=...`、`--kubelet-arg=feature-gates=...`；在每个 agent 上是 `--kubelet-arg`。这样启动的 K3s v1.37.2 在一次本地验证里运行过网关、Jaeger、gVisor 和 OpenSandbox（`docs/compatibility.md`，P20）。其他 profile 不需要它们。

状态：计划中。还没有安装脚本或配置。打算使用的 K3s 参数和节点标签见 [`../../docs/design.md`](../../docs/design.md)。

**在 `full` profile 里，GPU 节点在 bootstrap 时加污点**，`kubectl taint node gpu-0 nvidia.com/gpu=present:NoSchedule`，这样 Agent Substrate 的节点代理（它的 chart 没有节点选择器）永远不会在那里运行（负责人的决定，2026-11-28）。GPU 工作负载容忍这个污点。
