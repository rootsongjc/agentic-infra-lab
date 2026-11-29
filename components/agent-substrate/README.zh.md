---
title: components/agent-substrate
source_hash: 949cd87d18868f11
---

[Agent Substrate](https://github.com/agent-substrate/substrate) 是一个运行沙箱化 agent 工作负载的运行时。它出现在 `full` profile 里只有一个原因：kagent 1.0.1 依赖它（负责人的决定，2026-11-27）。**它不是演示路径上的一层**。在每个 profile 里，演示的沙箱都由 OpenSandbox 管理，演示的任何部分都不碰 Substrate。它是什么、为什么演示没有选它：见 [`../../docs/observability-options.md`](../../docs/observability-options.md)。

## 固定的是什么

kagent 的 fork，[`kagent-dev/substrate`](https://github.com/kagent-dev/substrate)，版本 `v1.0.0`：来自 `oci://ghcr.io/kagent-dev/substrate/helm/` 的四个 Helm chart。这就是 kagent 1.0.1 安装并声明为依赖的东西。上游在 `v1.0.1`，不发布 chart，用一个要从检出目录用 Go 构建的工具安装；kagent 1.0.1 能否在它上面运行未知。**负责人在 2026-11-28 决定用 fork**（[`../../docs/design.md`](../../docs/design.md) 第 10 节）。

| 步骤 | Chart | 命名空间 | Values |
| --- | --- | --- | --- |
| `substrate-crds` | `substrate-crds` 1.0.0 | `ate-system` | [`values.yaml`](values.yaml)（CLI 会传入它；这个 chart 一项都不用） |
| `substrate-podcert` | `substrate-podcert` 1.0.0 | `podcertificate-controller-system` | [`podcert-values.yaml`](podcert-values.yaml) |
| `substrate-atelet` | `substrate-atelet` 1.0.0（节点代理，一个 DaemonSet） | `ate-system` | [`values.yaml`](values.yaml)，然后是 [`atelet-values.yaml`](atelet-values.yaml) |
| `substrate` | `substrate` 1.0.0 | `ate-system` | [`values.yaml`](values.yaml) |

这些 values 是 `kagent install --dry-run`（kagent CLI 1.0.1）写出的内容，外加一段配置：把 Substrate 的 trace 发到本实验环境的 Jaeger，并关闭它自己的指标和日志导出。

## chart 不做的事

- **Kubernetes feature gate**。`ClusterTrustBundle`、`ClusterTrustBundleProjection`、`PodCertificateRequest` 和 API `certificates.k8s.io/v1beta1`，要在 API server、controller manager 和每个 kubelet 上开启，在 K3s 启动时设置（[`../../infra/k3s/`](../../infra/k3s/)）。
- **证书颁发机构**，只创建一次；它们一年后过期，没有任何东西负责续期。
- **PostgreSQL**。一个实例，与 kagent 共用，登录账号、角色和 schema 各自分开：就是 `kagent install` 部署在命名空间 `kagent` 里的开发数据库（`postgres:18-alpine`）。上游说它不用于生产。
- **Secret**：连接串和对象存储的凭据。对象存储本身，即 RustFS，由 `substrate` chart 自带。

除了 feature gate，这四件事 `kagent install` 都会做。所以 `full` profile 用它来安装 Substrate 和 kagent：

```sh
make deploy-kagent PROFILE=full     # runs hack/deploy-kagent.sh against the current kubeconfig context
```

脚本检查 feature gate 和 GPU 节点的污点，应用命名空间，把 kagent CLI 1.0.1 下载到 `.out/bin`（校验和固定在 `versions.yaml` 里），然后运行 `kagent install --config components/kagent/install-config.yaml`，它把上面的 values 文件交给 CLI。virtual test 把 CLI 按它自己的 `--dry-run` 将要应用的内容，与 profile 的步骤渲染出的内容做比较（检查项 `kagent-install`）。`kagent install` 对每个 Helm release 等待五分钟；如果镜像下载得慢，它会失败，再运行一次即可。

## 节点代理运行在哪里

**只在控制节点上，绝不在 GPU 节点上**（负责人的决定，2026-11-28）。chart `substrate-atelet` 没有 `nodeSelector`，没有 `affinity`，也没有对应的 value；它的 toleration 是写死的。所以控制手段是 GPU 节点上的一个污点，在 `full` profile 的 bootstrap 阶段设置：

```sh
kubectl taint node gpu-0 nvidia.com/gpu=present:NoSchedule
```

节点代理不容忍这个污点。属于 GPU 节点的工作负载则容忍它：vLLM、Whisper 和图像模型的清单都带有这个 toleration，HAMi 的 device plugin 按 chart 默认值就有。virtual test 从渲染出的清单检查这两方面（检查项 `gpu-node`）；如果某个带标签 `gpu=on` 的节点没有这个污点，部署脚本拒绝运行，并在事后检查没有节点代理的 Pod 落在这样的节点上。

## 代价

内存请求：Substrate 1536 Mi；加上 kagent、数据库和一个 worker Pod 共 2304 Mi。验证中空闲时使用：约 360 Mi 和 550 Mi。不用 GPU。

状态：由 `make virtual-test` 渲染并做 schema 检查。`hack/deploy-kagent.sh` 用这些 values 文件运行过一次，对象是 arm64 上 OrbStack 虚拟机里一个一次性的单节点 K3s（2026-11-28；`docs/compatibility.md` Q 节）：所有 Pod 都运行起来，带本实验环境 provider 的 `ModelConfig` 被接受，Substrate 的 trace 到达了本实验环境的 Jaeger，节点上有污点时节点代理没有被调度上去。在那之前，用默认值的 `kagent install` 曾在本实验环境的网关、gVisor 和 OpenSandbox 旁边运行过（P20 到 P27）。没有运行过任何 agent，Substrate 与 HAMi、vLLM 或 GPU 节点并存的情况一无所知（P29、P30、Q11）。**未在真实硬件上验证**。
