---
title: 设计
source_hash: bcc90c42a31c8fdf
---

状态：**纸面上的计划**。这里描述的内容都没有部署，其中任何部分都没有在 GPU 上、在 KVM 下或在真实集群里运行过。已固定的版本对照上游来源检查过，也用离线渲染（`make virtual-test`）检查过；每一条版本结论背后的依据，以及仍然未知的事项，见 [`compatibility.md`](compatibility.md)。本文陈述上游项目的某个事实时，方括号里的行 ID（例如 [B3]）指向那条依据。

下面引用的所有 values 和清单都在本仓库里，并且都标注为*未在真实硬件上验证*。

> **负责人 2026-11-27 的决定之后的范围（第 10 节）**。本文是 **Cloud** 方案的设计。第二种方案，即负责人 Mac Mini 上的 **Local**，在 [`deployment-options.md`](deployment-options.md) 里，新演示给 Cloud GPU 预算带来的变化也在那里。演示本身现在是一个现场照片编辑 Web 应用，见 [`demo.md`](demo.md)；它**取代**了本文原先围绕的那个从终端驱动的编码 agent 任务。描述 MacBook 上 harness 的部分（第 3.11 节和第 5 节，第 4 节里的 `demo` 步骤）作为早先设计的记录保留下来，被取代的地方都有标注。负责人决定 harness 通过 SDK 运行在集群里（第 10 节）之后，第 3.11 节先讲新的位置；第 5 节的请求路径仍然从 MacBook 出发，等演示应用存在之后再重画。
>
> **演示的第二版（负责人 2026-11-27 的决定，第 10 节）**。演示现在是一场三幕的演示；**agent 的所有工具调用都经过 Agentgateway**，长期未决的 "MCP 路径" 就此了结；整套栈多了一个组件，即**分布式链路追踪（Jaeger）**，Local 方案可以把它关掉。本文包含与 Cloud 部署有关的部分：Jaeger（3.4a）、Gateway 的第二个监听器及其 MCP 端点（3.5、3.5a）、安装步骤（4）、执行路径和 trace（5）。演示本身在 [`demo.md`](demo.md) 里。凡是旧段落说 MCP 直接到 OpenSandbox 的地方，都标注为已被取代。
>
> **沙箱运行时是可插拔的选择，默认是 gVisor**（负责人 2026-11-27 的决定，第 10 节）。Kata Containers 是可选项（`SANDBOX_RUNTIME=kata`）。因此，沙箱 Pod 是 `cp-0` 上的 gVisor 容器；选了 Kata 时，它们是那里的 QEMU 客户机。对比见 [`sandbox-options.md`](sandbox-options.md)；运行时在第 3.2 节。

## 1. 拓扑

同一区域的两台 Vultr 服务器，由一个 Vultr VPC 连接，组成一个 K3s 集群。

| | `cp-0` | `gpu-0` |
| --- | --- | --- |
| Vultr 产品 | Bare Metal | Cloud GPU（直通了一块 GPU 的虚拟机） |
| 候选规格 | `vbm-6c-32gb`: Xeon E-2286G, 6 cores / 12 threads, 32 GB RAM, 2x 960 GB SSD | `vcg-l40s-16c-180g-48vram`: 16 vCPU, 180 GB RAM, 1200 GB disk, 1x NVIDIA L40S 48 GB |
| 决定它的约束 | 裸金属，这样才能为可选的 Kata 提供 KVM [E1, E2]；Vultr 虚拟机是否提供嵌套虚拟化未知 [E3]。默认运行时 gVisor 不需要它 [M11]。**按负责人的决定，在实验 2 跑完之前保留裸金属；之后重新考虑**（第 10 节） | 正好一块 L40S 48 GB，模型计划和实验 1 就是针对这块 GPU 写的 |
| K3s 角色 | server（控制面、数据存储）兼 worker | agent（worker） |
| 带 GPU | 否 | **是** |
| 运行沙箱 Pod（默认 gVisor，选了 Kata 则用 Kata） | **是** | 否 |
| 由清单固定在这个节点上 | PowerContext（节点标签；只有这个节点上有它在本地构建的镜像）。沙箱 Pod，已计入上一行（RuntimeClass）。演示应用，在部署了它的地方（节点标签；目前只有 `local` profile） | 两个 vLLM 副本、图像模型、语音转文字（节点选择器 `gpu=on`）、HAMi device plugin |
| 不固定 | 监控、Agentgateway、llm-d EPP、Jaeger、OpenSandbox 控制面、kagent（full）：它们的 values 和清单里没有节点约束。`minimal`：任一节点。`full`：在这里，因为 `gpu-0` 带污点 | 在 `minimal` 里它们也可能落在这里。在 `full` 里，污点 `nvidia.com/gpu=present:NoSchedule` 把所有不容忍它的 Pod 挡在外面（3.10a） |
| 节点标签 | `agentic-infra-lab/node=cp-0`、`agentic-infra-lab/gvisor=true`；选用 Kata 时还有 `agentic-infra-lab/kata=true` | `agentic-infra-lab/node=gpu-0`、`gpu=on`（HAMi device plugin 的默认选择器 [D10]） |
| Profile | 全部三个 | `minimal`、`full` |

为什么这样分：

- **沙箱不上 GPU 节点**。不管用哪种运行时，agent 生成的代码都不在持有 GPU 的节点上运行。
- **选了 Kata 时，它去有 KVM 的地方**。GPU 实例是虚拟机；Kata 需要宿主机上有 VT-x/SVM [E1]。这是 `cp-0` 现在用裸金属的唯一理由：默认的 gVisor 在普通虚拟机上就能运行。负责人在实验 2 对比完各运行时之前保留裸金属，之后重新考虑（普通实例会更便宜）。
- **控制面放在更便宜、寿命更长的节点上**。GPU 实例是贵的那部分，可以销毁重建而不丢集群状态。这样 `external-api` profile 只需要 `cp-0`。
- **不用 VKE**，因为它不能接入裸金属 worker（与架构文档相同，没有变化）。

没有节点约束的 Pod（Agentgateway、llm-d EPP、监控、Jaeger、OpenSandbox 控制面、kagent）在 `minimal` 里可能落在任一节点上；在 `full` 里 `gpu-0` 带污点，它们留在 `cp-0`。计划里没有任何东西依赖它们落在哪里。确实依赖节点的 Pod 都做了固定：vLLM、图像模型和语音固定到 `gpu=on`，沙箱通过所选运行时的 RuntimeClass 固定，PowerContext 固定到 `cp-0`，只有这个节点上有它在本地构建的镜像。

### 规格、价格和供应情况：待确认

2026-11-26 匿名读取自 Vultr 公开 API。价格和供应情况会变，也可能因账号而异；**在针对它编写 `make provision` 之前，这些都要由负责人确认**。

| 规格 | 标价 | 2026-11-26 的供应情况 |
| --- | --- | --- |
| `vcg-l40s-16c-180g-48vram` (1x L40S 48 GB) | 1.671 USD/h, 1122.91 USD/month | **没有任何区域列出** [J2] |
| `vcg-a40-24c-120g-48vram` (1x A40 48 GB)，可能的替代 | 1.712 USD/h, 1250 USD/month | `lax`, `lhr` |
| `vcg-a100-12c-120g-80vram` (1x A100 80 GB)，可能的替代 | 2.397 USD/h, 1750 USD/month | `ewr` |
| `vbm-6c-32gb`（裸金属） | 0.253 USD/h, 185 USD/month | 17 个区域，包括 `lhr`、`ewr` |
| `vbm-4c-32gb`（裸金属，E3-1270，4 cores / 8 threads），更便宜的选择 | 0.164 USD/h, 120 USD/month | `ams`, `lax`, `sgp`, `sjc` |

L40S 规格在哪里都没有列出，这是第一个待定事项（第 9 节）。换一块 GPU 会改变实验 1 的一个受控变量。

### 网络

- 两台服务器都接入同一个 VPC；Vultr 的文档说明两种产品都支持 VPC [J3]。两者之间的连通性足以支撑 K3s，这一点是推断 [J4]。
- K3s 用 VPC 网卡承载节点流量（`--node-ip`、`--flannel-iface`）；flannel VXLAN（UDP 8472）和 kubelet（TCP 10250）都留在 VPC 上。
- 集群里的任何东西都不对外发布：没有 LoadBalancer，没有 ingress，没有 NodePort。K3s 的 ServiceLB 和 Traefik 都关闭，Gateway 的 Service 是 `ClusterIP` [B13]。照片编辑演示需要给观众手机一个公开的 HTTPS 入口；怎么提供是 [`demo.md`](demo.md) 第 4 节里的一个待定事项。在做出决定之前，这句话仍然成立。要发布什么已经定了：Gateway 的 `public` 监听器（端口 8080），别的都不发布。模型路由和 MCP 端点在另一个监听器上，留在内部 [N23]。
- MacBook 访问 `cp-0` 上的 Kubernetes API，TCP 6443。**假设**：有一个 Vultr 防火墙组，只允许负责人的地址访问 6443 和 22。未确认。

## 2. 节点软件基线

计划中。确切的内核和驱动包版本在第一次 bootstrap 时记录。

| 项目 | `cp-0` | `gpu-0` | 来源 |
| --- | --- | --- | --- |
| 操作系统 | Ubuntu 24.04 LTS x64 (Vultr OS id 2284) | 相同 | Vultr 公开 API |
| 内核 | Ubuntu 24.04 自带内核，已加载 `kvm_intel`，存在 `/dev/kvm` | Ubuntu 24.04 自带内核 | 待记录；Kata 对宿主机的要求只有 KVM [E7] |
| cgroup | v2（统一层级），Ubuntu 24.04 的默认值 | 相同 | 待在节点上确认：`stat -fc %T /sys/fs/cgroup` 输出 `cgroup2fs` |
| Kubernetes | K3s `v1.37.2+k3s1` = Kubernetes v1.37.2 | 相同 | [A1] |
| 容器运行时 | containerd `v2.3.7-k3s1`、runc `v1.4.2`，都内置在 K3s 里 | 相同 | [A1] |
| NVIDIA 驱动 | 无 | r580 分支或更新（至少 580.65.06），装在宿主机上 | vLLM 镜像自带 CUDA 13.0.3 [C9]，它需要 580 以上的驱动 [C10] |
| NVIDIA Container Toolkit | 无 | `v1.20.2`，装在宿主机上 | 已固定；HAMi 没有说明版本 [D5] |
| Kata Containers（仅在选用 `SANDBOX_RUNTIME=kata` 时） | `4.4.0`，由 `kata-deploy` 安装 | 不安装 | [E4] |
| gVisor（默认的沙箱运行时） | `release-20261123.1`：宿主机上的 `runsc`、containerd shim 和 `gvisor-bin`，外加一个 containerd drop-in | 不安装 | [M3]；在这些 x86_64 节点上是推断 [M11] |

驱动和 toolkit 装在宿主机上，而不是由 NVIDIA GPU Operator 安装：一个 GPU 节点不值得再加一个 operator，而且 HAMi 的文档写了由宿主机管理的做法 [D1]。

重要的 K3s server 参数：`--disable=traefik`、`--disable=servicelb`、`--disable=gateway-api-crd`（K3s 自带 Gateway API v1.6.3 的 CRD [B6]；我们自己安装同一个上游版本，这样 K3s 和 kubeadm 两条路径完全一致）、VPC 上的 `--node-ip` 和 `--flannel-iface`、给公网地址的 `--tls-san`。

**仅 `full` profile：三个 Kubernetes feature gate**，因为 kagent 依赖的 Agent Substrate 用它们签发 Pod 证书（3.10a）[O5, P20]：`--kube-apiserver-arg=feature-gates=ClusterTrustBundle=true,ClusterTrustBundleProjection=true,PodCertificateRequest=true`、`--kube-apiserver-arg=runtime-config=certificates.k8s.io/v1beta1=true`，同一个 `feature-gates` 值还要作为 server 上的 `--kube-controller-manager-arg` 和每个节点上的 `--kubelet-arg`。它们在安装 K3s 时设置，所以为 `minimal` 建的集群要变成 `full`，必须带上它们重装或重启。它们改变的是所有组件共用的 API server。在本地验证里，网关、Jaeger、gVisor 和 OpenSandbox 都在带这些参数启动的 K3s 上运行过 [P20]；HAMi、vLLM 和 llm-d 没有 [P30]。

### RuntimeClass

| RuntimeClass | 由谁创建 | Handler | 谁使用 | 节点 |
| --- | --- | --- | --- | --- |
| （无：默认） | - | runc | 其余所有 | 两台 |
| `nvidia` | K3s (`manifests/runtimes.yaml`) [D2] | `nvidia`，安装了 `nvidia-container-runtime` 时由 K3s 注册 | vLLM Pod、HAMi device plugin | `gpu-0` |
| `kata-qemu-runtime-rs` | `kata-deploy` chart | `kata-qemu-runtime-rs`（QEMU，Rust 运行时） | OpenSandbox 的沙箱 Pod，选用 `SANDBOX_RUNTIME=kata` 时 | `cp-0` |
| `gvisor` | [`components/gvisor/manifests/runtimeclass.yaml`](../components/gvisor/manifests/runtimeclass.yaml) | `runsc`，由 bootstrap 时放置的 containerd drop-in 注册 | OpenSandbox 的沙箱 Pod（默认） | 带标签 `agentic-infra-lab/gvisor=true` 的节点（`cp-0`） |

`kata-qemu-runtime-rs` 从 Kata 4.0 起是 chart 的默认值，也是上游 CI 在 K3s 上运行的 shim；Go 运行时的 `kata-qemu` 已被上游弃用 [E4]。渲染出的 RuntimeClass 带有 250m CPU / 320Mi 内存的 Pod overhead，以及一个节点选择器，选择的是 `kata-deploy` 给它装过的节点打上的标签。

## 3. 组件

每一项都适用的说明：点名的 values 文件或清单是 `minimal` profile 的完整配置；"安装后验证" 是计划中的 `make verify` 检查，不是已经运行过的东西。

### 3.1 Gateway API 和 Inference Extension 的 CRD

| | |
| --- | --- |
| 安装 | 官方清单，`kubectl apply --server-side` |
| 版本 | Gateway API `v1.6.3` `standard-install.yaml`；Inference Extension `v1.6.2` `v1-manifests.yaml`（`InferencePool`，`inference.networking.k8s.io/v1`） |
| 为什么是这些 | Agentgateway 1.7.x 支持 Gateway API 1.4 到 1.6 [B4]；llm-d v1.0.0、它的 router 和 Agentgateway v1.7.0 都使用 Inference Extension v1.6.2 [B1, B2, B3] |
| 谁需要 | Agentgateway、llm-d |
| Profile | Gateway API：全部。Inference Extension：`minimal`、`full` |
| 安装后验证 | `kubectl api-resources --api-group=gateway.networking.k8s.io` 和 `--api-group=inference.networking.k8s.io` 列出 `gateways`、`httproutes`、`inferencepools` |

### 3.2 沙箱运行时：gVisor、Kata Containers 或 runc

沙箱 Pod 用哪种容器运行时，是每次部署的选择，有一个默认值：

| `SANDBOX_RUNTIME` | 沙箱是什么 | 节点上需要什么 | 它增加的步骤 | 状态 |
| --- | --- | --- | --- | --- |
| `gvisor` | 用户态内核之后的一个容器 | gVisor 的二进制和一个 containerd drop-in；不需要 KVM | `gvisor`（一个 `RuntimeClass`） | **每个 profile 的默认值**（负责人，2026-11-27）。在一台 Mac 的 OrbStack 里验证过一次，arm64 [M3 to M8]；在 x86_64 的云节点上只是推断 [M11] |
| `kata` | 带自己内核的 QEMU 客户机 | KVM，所以需要裸金属（Cloud）或嵌套虚拟化（Local，Lima） | `kata`（chart）、kata-monitor 抓取 | **可选**。为实验 2 和虚拟机级别的沙箱保留。在一台 Mac 的 Lima 下验证过一次 [K6 to K10] |
| `runc` | 节点内核上的普通容器 | 无 | 无 | 实验 2 的基线；不用于演示 |

每个 profile 在 `sandbox_runtimes` 里列出这三种，默认值排第一；`make <target> SANDBOX_RUNTIME=<name>` 选择另一种。OpenSandbox 从 `components/opensandbox/runtime-{kata,gvisor,runc}.yaml` 之一得知这个选择，这个文件叠加在它的共享 values 之上。virtual test 对每个 profile 都渲染全部三种 [M20]。

#### gVisor（默认）

| | |
| --- | --- |
| 安装 | 没有 chart。准备节点时：下载节点架构对应的发布包 `release-20261123.1` 并解包，让 `runsc`、`containerd-shim-runsc-v1` 和 `gvisor-bin` 目录一起位于 K3s 的 PATH 上；把 [`components/gvisor/node/containerd-runsc.toml`](../components/gvisor/node/containerd-runsc.toml) 作为 K3s 的 containerd drop-in；节点标签 `agentic-infra-lab/gvisor=true`。然后由 `gvisor` 步骤应用 `RuntimeClass` [M3, M9] |
| 镜像 | 无 |
| 依赖 | K3s 的 containerd 2.x drop-in 目录。不需要 KVM，没有 CRD |
| 限制和未决点 | OpenSandbox 的 egress sidecar 在它之下不工作，所以改用 `NetworkPolicy` 封闭出口 [M6, M7]；并非每个系统调用都已实现，**演示的图像代码还没有在它之下运行过** [M12]；沙箱刚创建就发送的命令可能失败，必须重试 [M8]；没有在 x86_64 上运行过任何东西 [M11]。风险 R22 到 R25 |
| 资源 | 每个沙箱约 60 MiB 的运行时进程，观察过一次 [M4] |
| 安装后验证 | `kubectl get runtimeclass gvisor`；用这个 RuntimeClass 的测试 Pod 报告内核版本为 `4.19.0-gvisor` |

#### Kata Containers（可选）

| | |
| --- | --- |
| 安装 | Helm chart `kata-deploy` `4.4.0`，`oci://ghcr.io/kata-containers/kata-deploy-charts/kata-deploy`，app version `4.4.0` |
| 镜像 | `quay.io/kata-containers/kata-deploy:4.4.0`、`quay.io/kata-containers/kata-monitor:4.4.0`、`ghcr.io/kata-containers/k8s-job-dispatcher:0.3.0`、`quay.io/kata-containers/kubectl:latest`（chart 里的浮动 tag；bootstrap 时解析成 digest） |
| 命名空间 | `kube-system` |
| Values | [`components/kata/values.yaml`](../components/kata/values.yaml)：`k8sDistribution: k3s`；节点选择器 `agentic-infra-lab/kata=true`；只有 `qemu-runtime-rs` 这一个 shim；`monitor.enabled: true` |
| 依赖 | `cp-0` 上的 KVM；containerd 2.3 或更新 [A5]。没有 CRD |
| 资源 | `kata-monitor`：200m CPU / 300Mi。每个沙箱 Pod 再加上 RuntimeClass 的 overhead：250m CPU / 320Mi |
| 安装后验证 | `kubectl get runtimeclass kata-qemu-runtime-rs`；在 `cp-0` 上用这个 RuntimeClass 的测试 Pod 报告的内核版本与宿主机不同（`uname -r`） |

### 3.3 HAMi

| | |
| --- | --- |
| 安装 | Helm chart `hami` `2.11.0`，repo `https://project-hami.github.io/HAMi/`，app version `2.11.0` |
| 镜像 | `docker.io/projecthami/hami:v2.11.0`, `registry.k8s.io/kube-scheduler:v1.37.2`, `registry.k8s.io/ingress-nginx/kube-webhook-certgen:v1.6.9@sha256:01038e7d...` |
| 命名空间 | `kube-system` |
| Values | [`components/hami/values.yaml`](../components/hami/values.yaml)：`devices.nvidia.runtimeClassName: nvidia`；`deviceListStrategy: envvar`；`nvidiaDriverRoot: /`，并关闭 toolkit 就绪检查（驱动和 toolkit 由宿主机管理）；device plugin 的 Service 用 `ClusterIP`，不用默认的 NodePort 31992；kube-scheduler 的 tag 固定为 `v1.37.2` |
| 依赖 | `gpu-0` 上的 NVIDIA 驱动和 Container Toolkit；节点标签 `gpu=on`；K3s 提供的 RuntimeClass `nvidia`。没有 CRD |
| 资源 | chart 没有设置 |
| 安装后验证 | 节点 `gpu-0` 通告 `nvidia.com/gpu`（默认 `deviceSplitCount` 下是 10）；一个请求 `nvidia.com/gpu: 1`、`nvidia.com/gpumem: 2048` 的测试 Pod 运行 `nvidia-smi`，看到总共 2048 MiB |

### 3.4 监控

| | |
| --- | --- |
| 安装 | Helm chart `kube-prometheus-stack` `93.11.1`，repo `https://prometheus-community.github.io/helm-charts`，release 名 `monitoring` |
| App 版本 | Prometheus Operator `v0.95.2`, Prometheus `v3.16.0-distroless`, Grafana `13.3.2` (grafana chart 14.6.1), kube-state-metrics `v2.20.0`, node-exporter `v1.13.1` [I1] |
| 命名空间 | `monitoring` |
| Values | [`components/monitoring/values.yaml`](../components/monitoring/values.yaml)：关闭 etcd、controller-manager、scheduler 和 kube-proxy 的抓取任务（K3s [A15]）；关闭 Alertmanager；保留期 24h / 8 GB；monitor 选择器对所有命名空间开放；`local-path` 上的 10 Gi 卷；Grafana 管理员密码来自部署时创建的 Secret |
| CRD | 带来 Prometheus Operator 的 CRD（`monitoring.coreos.com/v1`）。**必须先于** Agentgateway、llm-d、vLLM 和 PowerContext 安装，它们会创建 `ServiceMonitor`/`PodMonitor` 对象 |
| 额外清单 | [`components/monitoring/manifests/scrape-bootstrap-components.yaml`](../components/monitoring/manifests/scrape-bootstrap-components.yaml)：HAMi 和 kata-monitor 的 monitor，这两者在这些 CRD 存在之前就已安装 |
| 资源 | Prometheus 250m / 1Gi (limit 3Gi); Grafana 100m / 256Mi (limit 512Mi) |
| 开启链路追踪时 | 叠加 [`components/jaeger/grafana-datasource-values.yaml`](../components/jaeger/grafana-datasource-values.yaml)：Grafana 得到 Jaeger 这个数据源（内置，不需要插件） |
| 安装后验证 | 每个预期的 target 在 Prometheus 里都是 `up`（`/api/v1/targets`） |

### 3.4a 链路追踪：Jaeger

新组件，按负责人 2026-11-27 的决定加入（第 10 节）。为什么选 Jaeger 而不是 Grafana Tempo，为什么不用 OpenTelemetry Collector：见 [`demo.md`](demo.md) 第 10 节。

| | |
| --- | --- |
| 安装 | Helm chart `jaeger` `4.20.1`，repo `https://jaegertracing.github.io/helm-charts`，release 名 `jaeger`，app version `2.23.0` [N25, N26] |
| 镜像 | `jaegertracing/jaeger:2.23.0`，collector、存储和查询共用一个镜像 |
| 命名空间 | `tracing` |
| Values | [`components/jaeger/values.yaml`](../components/jaeger/values.yaml)：Jaeger 自带的 all-in-one 配置，裁剪到只剩 OTLP 接收（gRPC 4317、HTTP 4318）、上限 20000 条 trace 的内存存储、查询 API 和界面（16686）。什么都不持久化：重启会丢掉所有 trace |
| 接线 | [`components/jaeger/manifests/tracing-wiring.yaml`](../components/jaeger/manifests/tracing-wiring.yaml)：一个 `AgentgatewayPolicy`，让 Gateway 的代理把 span 导出到 Jaeger，并对每个请求采样，只有演示第三幕的 tap 路由按 2% 采样 [N33]；还有一个环境变量 ConfigMap，PowerContext 在它存在时读取。llm-d EPP 在它的 chart values 里开启，vLLM 用清单里的一个参数开启（3.6、3.6b、3.7） |
| 谁产生 trace | Agentgateway、llm-d EPP、vLLM、PowerContext。vLLM-Omni、OpenSandbox 和 DeepSeek Harness **不产生** [N40, N41, N44]；所以一个请求是几条 trace（第 5 节，风险 R26） |
| 依赖 | namespaces 步骤；策略需要 Agentgateway 的 CRD 和 Gateway。自己没有 CRD，没有存储 |
| Profile | 全部。在 `minimal`、`full` 和 `external-api` 里始终开启；**在 `local` 里默认关闭**，用 `TRACING=on` 加上（负责人的决定，第 10 节） |
| 资源 | 100m / 256Mi (limit 1Gi)：这是假设。在一次本地验证里，用 `local` 的 overlay，它用了 30 到 48 Mi [N27] |
| 安装后验证 | 端口 16686 上的 `GET /api/v3/services` 列出 `agentgateway`；经过 Gateway 的一个请求表现为一条 trace [N28] |

### 3.5 Agentgateway

| | |
| --- | --- |
| 安装 | Helm chart `agentgateway-crds` `v1.7.0`，然后是 `agentgateway` `v1.7.0`，`oci://cr.agentgateway.dev/charts/...`，app version `v1.7.0` |
| 镜像 | `cr.agentgateway.dev/controller:v1.7.0`（控制面）、`cr.agentgateway.dev/agentgateway:v1.7.0`（代理，由控制器为每个 Gateway 创建） |
| 命名空间 | `agentgateway-system`（控制器）；Gateway 和它的代理在 `inference` 里 |
| Values | [`components/agentgateway/values.yaml`](../components/agentgateway/values.yaml)：`inferenceExtension.enabled: true`（默认是 `false`）[B9]；关闭 Istio RBAC；开启监控 |
| 清单 | [`components/agentgateway/manifests/gateway.yaml`](../components/agentgateway/manifests/gateway.yaml)：`Gateway` `inference-gateway`，class 为 `agentgateway`，以及把它的 Service 设为 `ClusterIP` 的 `AgentgatewayParameters` [B13]。从演示的第二版起有两个 HTTP 监听器：端口 80 上的 `default`，承载模型流量和 MCP 端点，接受它自己命名空间里的路由；端口 8080 上的 `public`，给演示应用用，只接受 `demo` 命名空间里的路由 [N23] |
| 依赖 | Gateway API CRD v1.6.3；Inference Extension CRD v1.6.2（用于 `InferencePool` 后端）；Prometheus Operator 的 CRD（用于它的 monitor） |
| 它带来的 CRD | `agentgateway.dev/v1alpha1`: `AgentgatewayBackend`, `AgentgatewayModel`, `AgentgatewayParameters`, `AgentgatewayPolicy` |
| 资源 | 控制器 100m / 128Mi（chart 默认值）。代理：chart 默认值，这里没有设置 |
| 安装后验证 | `kubectl get gatewayclass agentgateway` 为 `Accepted`；`kubectl get gateway inference-gateway -n inference` 为 `Programmed` |

### 3.5a Agentgateway 作为 MCP 网关，以及演示的公开路由

按负责人 2026-11-27 的决定（第 10 节），agent 的每一次工具调用都经过 Agentgateway。理由、工具和限制：见 [`demo.md`](demo.md) 第 3 节。

| | |
| --- | --- |
| 安装 | 两份普通清单，在 Gateway 之后：步骤 `mcp` 和 `demo-entry` |
| MCP 端点 | [`components/agentgateway/manifests/mcp.yaml`](../components/agentgateway/manifests/mcp.yaml)：`AgentgatewayBackend` `tools`，带两个走 Streamable HTTP 的 MCP target（`sandbox`、`image`），`failureMode: FailOpen`。设计里原有第三个 target `camera`，已在 2026-11-30 删除（第 10 节）；`default` 监听器上给 `/mcp` 的 `HTTPRoute` `tools` [N1 to N3] |
| 认证 | `AgentgatewayPolicy` `tools-authn`：Agentgateway 的 API key 检查，对照部署时创建的 Secret `mcp-api-keys`。没有身份提供方 [N4] |
| 授权 | `AgentgatewayPolicy` `tools-authz`：每个工具一条 CEL 规则。密钥角色 `agent` 可以调用 `command_run` 和 `edit_image`（在 2026-11-30 之前还有摄像头工具的 `capture_frame`）；密钥角色 `operator` 可以调用 `command_run`。这些 server 提供的其他所有工具都被隐藏并拒绝 [N5, N6] |
| 网络 | `NetworkPolicy` `opensandbox-mcp-from-gateway`：OpenSandbox MCP server 只接受来自 Gateway 代理 Pod 的连接。MCP 路径不改动沙箱的 `NetworkPolicy` [N14]；后者后来多了一个开口，用于沙箱出口（3.5b） |
| 公开路由 | [`components/demo/manifests/demo-entry.yaml`](../components/demo/manifests/demo-entry.yaml)，命名空间 `demo`：`public` 监听器上给演示应用的若干 `HTTPRoute`；本地限流，`/api/tap` 每秒 20 个请求，`POST /api/jobs` 每分钟 30 个 [N17, N18]；一个 `NetworkPolicy`，允许 Gateway 的代理 Pod 和 Prometheus 访问应用 |
| 还没有的 | 在 `local` profile 之外，是两个 MCP server；在 `local` 里，两个都从 2026-11-28 起由演示应用的镜像部署。OpenSandbox MCP server 没有上游镜像 [N7]，从演示应用的镜像运行；`image` target 就是演示应用。摄像头工具原本是台上一台机器上的第三个 server [N11]，已在 2026-11-28 取消，它的 target 已在 2026-11-30 删除。其他 profile 把这些 Service 声明为 `unbuilt`，这样 virtual test 才接受这些引用 |
| 验证过的 | 当时的 MCP 清单（local profile 自己的那一份，带 camera target）和公开路由在 K3s v1.37.2 上应用过一次，缺失的 server 用替身代替 [N6, N8, N9, N18] |
| 安装后验证 | 用 `agent` 密钥在 `/mcp` 上调用 `tools/list` 返回两个工具：`sandbox_command_run` 和 `image_edit_image`（这是清单还声明着 `camera` target 时在 `local` profile 里看到的，那个 target 没有后端，被跳过；删除之后在 2026-11-30 又看到一次；virtual test 的 `mcp-tools` 在纸面上检查同一件事），不带密钥时 Gateway 回答 401；`public` 监听器上的 `/v1/models` 回答 404 |

### 3.5b Agentgateway 作为沙箱的出口代理

按负责人 2026-11-27 的决定（第 10 节；[`observability-options.md`](observability-options.md) 的变体 V1），沙箱的 HTTP 出站流量经过 Agentgateway，这样被拒绝的请求就是网关做出的决定。行为和演示安排：见 [`demo.md`](demo.md) 第 10 节 (b)。

| | |
| --- | --- |
| 安装 | 一份普通清单，步骤 `sandbox-egress`，在 `mcp` 之后：[`components/agentgateway/manifests/sandbox-egress.yaml`](../components/agentgateway/manifests/sandbox-egress.yaml)。监听器本身在每个 profile 的 Gateway 清单里 |
| 监听器 | `egress`，端口 3128，HTTP，在 Gateway `inference-gateway` 上；只接受它自己命名空间里的路由 |
| 路由 | `sandbox-egress-deny`：没有主机名，没有后端，由网关回答 `403`（一条 `directResponse` 策略）。`sandbox-egress-check`：主机 `egress-check.invalid`，回答 `200`，用于彩排和 `make verify`。没有任何路由转发流量：演示的沙箱不需要任何目的地。要放行一个目的地，就再加一条写明其主机名的 `HTTPRoute` [P10] |
| HTTPS | 策略 `sandbox-egress-connect`：`frontend.connect.mode: Route`，这样 `CONNECT` 请求会碰到同一条兜底路由，得到 `403`，而不是网关默认的 `405` [P12]。API 只接受把这条策略挂在 Gateway 或端口上，不能挂在单个监听器上 [P13]，所以它对另外两个监听器也生效，在那里 `CONNECT` 现在得到 `404` |
| 沙箱怎么用它 | 演示应用给它创建的每个沙箱设置 `http_proxy` 和 `https_proxy`，指向 Service 的 cluster IP 和端口 3128（沙箱没有 DNS） |
| 强制执行 | [`sandbox-network-policy.yaml`](../components/opensandbox/manifests/sandbox-network-policy.yaml)：沙箱 Pod 只能连接 Gateway 代理 Pod 的 TCP 3128，别的都不行。没有它，代理可以被绕过 [P15] |
| 它展示什么 | 状态码 `403`；`agentgateway_requests_total{listener="egress",route="inference/sandbox-egress-deny",status="403",reason="DirectResponse"}`；一行日志和一个 span，带有被请求的主机 [P11, P16] |
| 它不做什么 | 按身份区分沙箱（它看到的是地址）；放行 HTTPS 目的地；看到不走代理的流量 |
| Virtual test | 检查项 `sandbox-egress`：策略恰好只把监听器的端口开放给 Gateway 的 Pod；监听器有一条兜底路由，以 4xx 拒绝；任何转发路由都写明主机名 |
| 验证过的 | 按提交的内容，从 OpenSandbox 创建的 gVisor 沙箱里验证，K3s v1.37.2，arm64 [P10 to P16] |
| 安装后验证 | 在沙箱里：`http://egress-check.invalid/` 返回 200；其他任何 URL 返回 403；带 `--noproxy '*'` 的请求失败 |

### 3.6 vLLM

| | |
| --- | --- |
| 安装 | 本仓库里的普通清单，仿照 llm-d v1.0.0 的 model-server recipe（相同的标签、端口、探针和工具调用参数）[C5] |
| 镜像 | `docker.io/vllm/vllm-openai:v0.31.0` [C1] |
| 命名空间 | `inference` |
| 清单 | [`components/vllm/manifests/vllm.yaml`](../components/vllm/manifests/vllm.yaml)：Deployment `qwen3-4b-decode`，2 个副本，`strategy: Recreate`，`runtimeClassName: nvidia`，节点选择器 `gpu=on`，外加一个 `PodMonitor` |
| 模型 | `Qwen/Qwen3-4B`，revision `1cfa9a7208912126459214e8b04321603b3df60c`，按发布的 BF16；不设访问限制，所以不需要 Hugging Face token。权重（约 8 GB）缓存在 `gpu-0` 上的一个 hostPath 里，两个副本共用 |
| 参数 | `--max-model-len=8192`, `--tensor-parallel-size=1`, `--gpu-memory-utilization=0.90`, `--enable-auto-tool-choice`, `--tool-call-parser=hermes`, `--reasoning-parser=qwen3` [C4, C5]；`--otlp-traces-endpoint` 指向 Jaeger，用于链路追踪 [N38] |
| 依赖 | HAMi（资源）、RuntimeClass `nvidia`、Prometheus Operator 的 CRD |
| 资源 | 每个副本：请求 4 CPU / 16Gi，内存 limit 24Gi，`nvidia.com/gpu: 1`，`nvidia.com/gpumem: 11264`（MiB，即 11 GiB）[D8] |
| 安装后验证 | 两个 Pod 都 `Ready`；每个 Pod 上的 `GET /v1/models` 都列出 `Qwen/Qwen3-4B`；`hami_vgpu_memory_limit_bytes` 显示每个都是 11 GiB |

### 3.6a 图像编辑模型（vLLM-Omni）

| | |
| --- | --- |
| 安装 | 本仓库里的普通清单，仿照 llm-d v1.0.0 用于图生图的 omni-serving recipe（相同的命令和参数）[L4] |
| 镜像 | `docker.io/vllm/vllm-omni:v0.30.0`，即那份 recipe 所带的 tag [L4, L12] |
| 命名空间 | `inference` |
| 清单 | [`components/vllm-omni/manifests/flux2-klein.yaml`](../components/vllm-omni/manifests/flux2-klein.yaml)：Deployment `flux2-klein-edit`，1 个副本，`strategy: Recreate`，`runtimeClassName: nvidia`，节点选择器 `gpu=on`；Service；`HTTPRoute` `image-edit`（精确路径 `/v1/images/edits`，优先于 llm-d 路由的兜底规则）；`PodMonitor` |
| 模型 | `black-forest-labs/FLUX.2-klein-4B`，Apache-2.0，不设访问限制，revision `e7b7dc27f91deacad38e78976d1f2b499d76a294`，通过预先拉取到节点缓存来固定（约 15 GiB）[L5, L6, L7] |
| 路由 | 只有一个副本，所以它不用 `InferencePool`，也不用 EPP |
| 依赖 | HAMi、RuntimeClass `nvidia`、Gateway、Prometheus Operator 的 CRD、`vllm` ServiceAccount |
| 资源 | 请求 3 CPU / 24Gi，内存 limit 40Gi，`nvidia.com/gpu: 1`，`nvidia.com/gpumem: 18432`（18 GiB） |
| 安装后验证 | Pod `Ready`；经 Gateway 编辑一张测试图片能返回图片；`hami_vgpu_memory_limit_bytes` 显示 18 GiB |

没有测试过的组合：上游的 recipe 是在一整块 H100 上提供 Qwen-Image-Edit；这个模型、HAMi 的切片和 L40S 放在一起，没有任何来源覆盖 [L9, L14]。

### 3.6b 语音转文字（vLLM 上的 Whisper）

| | |
| --- | --- |
| 安装 | 本仓库里的普通清单 |
| 镜像 | `docker.io/vllm/vllm-openai:v0.31.0`，与 LLM 副本是同一个镜像 |
| 命名空间 | `inference` |
| 清单 | [`components/vllm/manifests/whisper.yaml`](../components/vllm/manifests/whisper.yaml)：Deployment `whisper-turbo`，1 个副本；Service；`HTTPRoute` `speech`（精确路径 `/v1/audio/transcriptions`）；`PodMonitor`。链路追踪参数与 LLM 副本相同 [N38] |
| 模型 | `openai/whisper-large-v3-turbo`，MIT，revision `41f01f3fe87f28c78e2fbf8b568835947dd65ed9` [L3, L13] |
| 资源 | 请求 1 CPU / 4Gi，内存 limit 8Gi，`nvidia.com/gpu: 1`，`nvidia.com/gpumem: 3072`（3 GiB） |
| 安装后验证 | Pod `Ready`；经 Gateway 转写一段测试音频能返回文本 |

未知：`vllm-openai` 镜像是否带有 Whisper 需要的音频依赖 [L28]，以及它在 3 GiB 之内的内存表现 [L23]。

### 3.7 llm-d

| | |
| --- | --- |
| 安装 | Helm chart `llm-d-router-gateway` `v1.0.0`，`oci://ghcr.io/llm-d/charts/llm-d-router-gateway`，release `qwen3-4b`。这是 llm-d 的 "with Kubernetes Gateway API" 模式；只用 EPP 和基本路由 |
| 镜像 | `ghcr.io/llm-d/llm-d-router-endpoint-picker:v1.0.0` |
| 命名空间 | `inference` |
| Values | [`components/llm-d/values.yaml`](../components/llm-d/values.yaml)：`provider.name: agentgateway` [B12]；`httpRoute.create: true`，指向 `inference-gateway`；`InferencePool` 选择带标签 `llm-d.ai/guide: ail-minimal` 的 Pod，端口 8000；optimized-baseline 插件集（感知前缀缓存）；EPP 的资源从上游的 4 CPU / 8Gi 调小；开启 `router.tracing`，导出到 Jaeger，对每个带着已采样父 span 到达的请求采样 [N36] |
| 创建 | `InferencePool` `qwen3-4b` (`inference.networking.k8s.io/v1`)、`HTTPRoute` `qwen3-4b` (`gateway.networking.k8s.io/v1`)、EPP 的 Deployment 和 Service、`ServiceMonitor` [B7, B8] |
| 依赖 | 两组 CRD；3.5 里的 Gateway；Prometheus Operator 的 CRD |
| 资源 | EPP 500m / 1Gi (limit 2Gi)：按实验环境规模做的假设 |
| 安装后验证 | `HTTPRoute` 为 `Accepted` 且 `ResolvedRefs`；经 Gateway 的一次 chat completion 返回 200；`llm_d_epp_scheduler_attempts_total` 增长 |

### 3.8 OpenSandbox

| | |
| --- | --- |
| 安装 | Helm umbrella chart `opensandbox` `1.2.1`，取自仓库的 tag `release-1.2.1`（`manifests/charts/opensandbox`）；上游没有把它发布到 chart 仓库 [F3] |
| 镜像 | `docker.io/opensandbox/{server,controller,execd,egress,image-committer}:release-1.2.1`，用上游 release BOM 里的名字覆盖 chart 默认的阿里云镜像地址 [F1] |
| 命名空间 | `opensandbox-system`（server、controller）；`opensandbox`（沙箱 Pod） |
| Values | [`components/opensandbox/values.yaml`](../components/opensandbox/values.yaml)：API key 来自部署时创建的 Secret；`[secure_runtime] type = "kata"`、`k8s_runtime_class = "kata-qemu-runtime-rs"`，所以每个沙箱 Pod 都是 Kata Pod [E8, E9]；[`runtime-kata.yaml`](../components/opensandbox/runtime-kata.yaml)、`runtime-gvisor.yaml`、`runtime-runc.yaml` 之一带有所选沙箱运行时的 server 配置（第 3.2 节）；关闭 ingress gateway、node agent 和 fast-sandbox；chart 不创建 `opensandbox-system`（由 `namespaces` 步骤创建）[K11] |
| 它带来的 CRD | `sandbox.opensandbox.io/v1alpha1`（以及 `sandbox.fast.io` 的 CRD，没有用到） |
| 依赖 | 所选沙箱运行时的 RuntimeClass（`runc` 不需要）；`namespaces` 步骤创建的命名空间 `opensandbox-system` 和 `opensandbox` |
| 网络 | [`sandbox-network-policy.yaml`](../components/opensandbox/manifests/sandbox-network-policy.yaml)：不管用哪种运行时，沙箱 Pod 只接受来自 `opensandbox-system` 的连接，只能连接 Gateway 的 `egress` 监听器（3.5b）。没有 DNS。由 K3s 内置的 NetworkPolicy 控制器强制执行；在验证中见到它配合 gVisor 工作 [M7, P14, P15]。此前是：完全没有出口 |
| MCP server | `opensandbox-mcp==1.2.1`，作为 `opensandbox-system` 里的一个 Deployment，使用 Streamable HTTP，位于 Agentgateway 之后（3.5a）。只在 `local` profile 里，从演示应用的镜像运行：上游没有为它发布镜像 [N7]。此前是：MacBook 上 harness 旁边的一个 stdio 进程 |
| SDK | `opensandbox==1.2.1`，演示应用用它创建、填充和删除沙箱 [F1] |
| 资源 | Server 250m / 512Mi (limit 1 CPU / 2Gi)，从 chart 的 1 CPU / 4Gi 调小；controller 10m / 64Mi（chart 默认值） |
| 安装后验证 | server 上的 `GET /health`；创建一个沙箱，在里面运行 `uname -r`，再删除它；该 Pod 带有 `runtimeClassName: kata-qemu-runtime-rs`，并运行在 `cp-0` 上 |

Kubernetes 1.37 超出了 OpenSandbox 1.2.1 声明的范围（最高 v1.34）[A11]。chart 针对 1.37 可以渲染并通过校验，但这说明不了控制器在运行时的表现。这就是缺口 G1。负责人已决定留在 1.37，并在真实集群上测试（第 10 节）；在那之前它仍然未知，并且是一个回退触发条件（第 8 节）。

### 3.9 PowerContext 和 seekdb

| | |
| --- | --- |
| 安装 | 本仓库里的普通清单。上游的 Helm chart（0.1.0）只支持外部 OceanBase，并说明它不支持嵌入式 seekdb [G3] |
| 镜像 | `powercontext-server:1.6.0-seekdb`，**没有发布在任何地方**：bootstrap 时在 `cp-0` 上，用 tag `powercontext-v1.6.0` 的 `docker/Dockerfile` 加上 `seekdb` extra 构建，然后导入 K3s 的 containerd（`imagePullPolicy: Never`）[G5] |
| 数据库 | 嵌入在 PowerContext 进程里的 seekdb（`pylibseekdb` 1.4.1.post2 [G1, G2]）；数据放在 `local-path` 上的 10 Gi 卷里。没有单独的数据库 Pod |
| 命名空间 | `powercontext` |
| 清单 | [`components/powercontext/manifests/powercontext.yaml`](../components/powercontext/manifests/powercontext.yaml)：单副本的 StatefulSet（嵌入式 seekdb 是单进程的 [G4]），节点选择器 `agentic-infra-lab/node=cp-0`（镜像在那里），`DATABASE_KIND=seekdb`，访问模式 `enforced`，bearer token 来自部署时创建的 Secret，Service 在 8000 端口，带 bearer 认证的 `ServiceMonitor` [G12]；环境变量来自可选的 ConfigMap `tracing-env`，只有开启链路追踪时它才存在 [N42, N43] |
| 依赖 | Prometheus Operator 的 CRD；`local-path` 存储（K3s 默认） |
| MacBook 一侧 | PowerContext 的 DeepSeek Harness 插件，从同一个 tag 的检出目录安装（`powercontext setup dsh --source ...`），因为它不在 npm 上 [G9] |
| 资源 | 500m / 2Gi (limit 6Gi)：这是假设；seekdb 在这种模式下的内存用量未知 |
| 安装后验证 | `GET /health/ready` 返回 ready；写入一条记忆再读回来；在 harness 会话里运行 `/pc doctor` |

未决：PowerContext 用哪个生成模型和嵌入模型 [G13]，以及自行构建镜像是否可以接受（第 9 节）。

### 3.10 kagent（仅 `full` profile）

| | |
| --- | --- |
| 安装 | Helm chart `kagent-crds` `1.0.1`，然后是 `kagent` `1.0.1`，`oci://ghcr.io/kagent-dev/kagent/helm/...`，两者之间安装 Agent Substrate（3.10a） |
| 镜像 | `ghcr.io/kagent-dev/kagent/controller:1.0.1`、`ghcr.io/kagent-dev/kagent/ui:1.0.1`、`ghcr.io/kagent-dev/kagent/tools:0.3.0`；它的 worker pool 用 `ghcr.io/kagent-dev/substrate/ateworker-gvisor:v1.0.0` |
| 命名空间 | `kagent`，带标签 `ate.dev/api-access=true`，这样 Substrate 才接受它的 API 调用 [P22] |
| Values | [`components/kagent/values.yaml`](../components/kagent/values.yaml)：默认 provider 为 `OpenAI`，指向集群内的网关（`openAI.baseUrl`），模型 `Qwen/Qwen3-4B` [H1, H2]；以及 `kagent install` 写入的 Substrate 设置（API 端点、router URL、客户端证书、一个 worker pool、默认的 Harness）[P22] |
| 对模型 provider 的要求 | 一个 OpenAI 兼容的端点和一个 API key Secret（占位值；vLLM 不检查它） |
| 依赖 | **Agent Substrate v1.0.0** [O12]（3.10a）；**PostgreSQL** [H3]，与 Substrate 共用一个实例（3.10a）；推理路径 |
| 资源 | chart 默认值。加上它的数据库和一个 worker Pod：内存请求 768 Mi，验证中空闲时使用 191 Mi [P25] |
| 验证过的 | `kagent install`（CLI 1.0.1）用它自己的默认值，装在本实验环境的网关、Jaeger 和 OpenSandbox 旁边：controller、UI、tools、数据库和一个 worker Pod 都是 `Running`；创建了三个默认 Harness [P23]。**没有运行过：任何 agent、本实验环境的 provider values、模型路径** [P29] |
| 安装后验证 | Controller 和 UI `Ready`；默认的 `ModelConfig` 被接受；worker pool 报告就绪 |

### 3.10a Agent Substrate（仅 `full` profile，作为 kagent 的依赖）

按负责人 2026-11-27 的决定（第 10 节）：kagent 1.0.1 依赖 Agent Substrate，所以 `full` profile 安装它。**它在那里只是为了 kagent。在每个 profile 里，演示路径上的沙箱管理器仍然是 OpenSandbox**，演示的任何部分都不碰 Substrate。Substrate 是什么：见 [`observability-options.md`](observability-options.md) 第 2 节。

| | |
| --- | --- |
| 哪个 Substrate | **`kagent-dev/substrate` v1.0.0**，kagent 对 `agent-substrate/substrate` 的 fork（**负责人 2026-11-28 决定**）。kagent 1.0.1 安装的就是它：它声明 "Kagent requires Substrate v1.0.0"，它的安装器从这个 fork 拉取四个 `1.0.0` 的 chart [O12, P21]。就已查看的范围而言，它与上游的区别是：上游在 v1.0.1，不发布 Helm chart，用 `ate-setup` 安装，这是一个要从检出目录用 Go 构建的工具 [O7]；fork 在 `ghcr.io/kagent-dev/substrate` 下发布 chart 和镜像。两者的源码没有比较过。kagent 1.0.1 能否在上游 v1.0.1 上工作未知 [P31] |
| 安装 | 来自 `oci://ghcr.io/kagent-dev/substrate/helm/` 的四个 Helm chart，顺序与 `kagent install` 所用的一致：`substrate-crds`、`substrate-podcert`（命名空间 `podcertificate-controller-system`）、`substrate-atelet`（节点代理，一个 DaemonSet）、`substrate`；都是 `1.0.0`；命名空间 `ate-system` [P21]。profile 里的步骤同名 |
| 没有 chart 做、由谁来做的事 | 创建证书颁发机构、带登录账号和 schema 的 PostgreSQL 实例，以及各个 Secret（连接串、对象存储凭据）。**这些由 `kagent install` 来做**，然后它安装六个 Helm release。因此 `full` profile 用已发布的 `kagent` CLI 安装 Substrate 和 kagent：[`hack/deploy-kagent.sh`](../hack/deploy-kagent.sh)（`make deploy-kagent PROFILE=full`），配置是 [`components/kagent/install-config.yaml`](../components/kagent/install-config.yaml)，它把本仓库的 values 文件交给 CLI。CLI 按固定的版本和校验和下载到 `.out/bin`；不做任何系统级安装。脚本先检查 feature gate 和 GPU 节点的污点。对着一个一次性的本地 K3s 运行过一次 [Q5]；**从未在云上目标环境运行** |
| Values | [`components/agent-substrate/`](../components/agent-substrate/)：`kagent install --dry-run` 为它的各个 release 写出的内容，外加把 trace 发到本实验环境的 Jaeger，并关闭 Substrate 自己的指标和日志导出。virtual test 保证它们与 CLI 将要应用的内容一致 [Q8]；在一次验证里应用过一次，trace 到达了 [Q5, Q7] |
| Kubernetes 前提 | Feature gate `ClusterTrustBundle`、`ClusterTrustBundleProjection`、`PodCertificateRequest` 和 API `certificates.k8s.io/v1beta1`，在 API server、controller manager 和 kubelet 上（第 2 节）[O5, P20] |
| PostgreSQL | **两者共用一个实例**，在命名空间 `kagent` 里：`kagent install` 部署的开发数据库（`postgres:18-alpine`，请求 256 Mi，500 Mi 的卷）。kagent 和 Substrate 在其中使用各自的登录账号、角色和 schema（`kagent`、`substrate`），并用 Pod 证书认证。**这是 kagent 的开发数据库：上游说它 "is not intended for production"** [P24]，本实验环境也就把它当开发数据库用，服务于一个可选模块。它是本实验环境唯一的 PostgreSQL；别的东西都不用它 |
| 对象存储 | RustFS，由 `substrate` chart 自带（请求 256 Mi，1 Gi 的卷），用于 actor 快照 [P21] |
| 沙箱运行时 | Substrate 的 worker Pod 用它自己镜像里的 gVisor。它不用节点上的 `runsc`，也不用 `gvisor` 这个 `RuntimeClass`，这两者仍然归 OpenSandbox [P26] |
| 它自己的网关 | 另外两个 Agentgateway v1.7.0 代理（router 和 egress），在 `ate-system` 里按配置文件独立运行，不归本实验环境的控制器管，也不在演示路径上 [O11, P23] |
| 资源 | 内存请求：Substrate 1536 Mi，加上 kagent、它的数据库和一个 worker Pod 共 2304 Mi。空闲时使用：约 360 Mi 和 550 Mi。不用 GPU。在 `cp-0`（32 GB）上 [P25] |
| 验证过的 | 在带这些 feature gate 的 K3s v1.37.2 上，arm64，装在本实验环境的网关、Jaeger、gVisor 和 OpenSandbox 旁边：所有 Pod 都是 `Running`；OpenSandbox 的一个 gVisor 沙箱继续工作，它的出站流量仍然经过本实验环境的网关 [P23, P26] |
| 安装后验证 | 每个节点上的 `atelet` 就绪；API server 和 router 就绪；kagent 的 worker pool 就绪 |

**安装它会动到什么，直说**（那个决定要求把冲突报告出来，而不是绕过去）：

| | 发现 | 状态 |
| --- | --- | --- |
| Feature gate | 集群范围，在 K3s 启动时设置，三个 gate 和一个 beta API，默认都是关闭的。没有见到它与网关、Jaeger、gVisor 和 OpenSandbox 冲突。没有和 HAMi、vLLM、llm-d 或 Kata 一起运行过 | 前四项 Verified by local probe [P20]；其余 Unknown [P30] |
| 一个节点上有两套沙箱系统 | 没有见到冲突：命名空间不同，在用的 CRD group 不同，Substrate 也不用 `gvisor` 这个 `RuntimeClass`。两者同时运行过 gVisor 工作负载 | Verified by local probe，一个沙箱和一个空闲的 worker [P26] |
| GPU 节点上的节点代理 | **负责人 2026-11-28 决定：只在控制节点上，绝不在 GPU 节点上**。chart `substrate-atelet` 1.0.0 对此不提供任何控制手段：它的 DaemonSet 没有 `nodeSelector` 或 `affinity`，也没有对应的 value，toleration 写死在模板里 [Q1]。所以控制放在节点上：在 `full` 里，`gpu-0` 带有污点 `nvidia.com/gpu=present:NoSchedule`，在 bootstrap 时设置；节点代理不容忍它，不会被调度到那里；属于 `gpu-0` 的工作负载（两个 LLM 副本、图像模型、语音、HAMi 的 device plugin）容忍它 [Q2 to Q4]。virtual test 从渲染出的清单检查这两半，部署脚本在有 GPU 节点缺少这个污点时拒绝安装。两者都检查不了的是：真实节点上是否有这个污点 | 在一个节点上 Verified by local probe [Q3]；Verified by dry-run [Q4]；在两节点的云上集群、带 HAMi 时 Unknown [Q11] |
| 共有的一个 CRD group | OpenSandbox 的 chart 安装了它不用的 `sandbox.fast.io` CRD（3.8）。Substrate 的 CRD 在 `ate.dev` 里。在渲染出的 chart 里没有发现重叠 | Verified by dry-run [P28] |
| 第二套链路追踪和指标栈 | 避免了：values 把 trace 发到本实验环境的 Jaeger，并关闭其他信号。上游自己的安装器在本地模式下会安装它自己的 Collector、Jaeger 和 Prometheus；fork 的 chart 不会 | values 部分 Verified by dry-run [P28]；验证中一次上游安装把 trace 发到了本实验环境的 Jaeger [P27] |
| "一层一个项目" | 对演示路径来说没有破坏。但 `full` profile 现在有两个管理沙箱的项目，其中一个只是因为 kagent 带来了它。README 里这样写明了 | - |
| 这个污点还带来什么 | 在 `full` 里，每个没有对应 toleration 的 Pod 都不会上 `gpu-0`：Agentgateway、EPP、监控（它的 node exporter 除外，它容忍一切污点）、kagent、Substrate。在 `minimal` 里它们可能落在任一节点上（第 1 节）。`cp-0` 有足够的空间；EPP 与副本之间隔一跳网络，这和调度器碰巧把它放在那里时是一样的 | - |
| 两次安装之间的残留 | 在验证里，先做的一次上游安装在执行它自己的删除命令之后，留下了一个集群范围的 `ValidatingAdmissionPolicy`，fork 的 chart 随后拒绝安装，直到把它删除。只有在两者之间切换时才是问题 | Verified by local probe [P27] |

### 3.11 DeepSeek Harness（在集群里，通过 SDK）

负责人 2026-11-27 决定（第 10 节）：harness 是演示的 agent 循环，通过它的 SDK 嵌入，运行在集群里。细节和注意事项：见 [`demo.md`](demo.md) 第 2 节。

| | |
| --- | --- |
| 安装 | Python 包 `deepseek-harness-sdk==0.2.2rc2`，是演示应用的一个依赖。它会拉取 `deepseek-harness-runtime-bin==0.2.2rc2`，后者带有 Linux x64 和 arm64 的 `dsh` 运行时 [L30]。没有 chart，也没有自己的镜像 |
| 在哪里运行 | 作为演示应用的子进程，在该应用的 Pod 里（目前只在 `local` profile 里）。SDK 以它的 SDK profile 启动 `dsh`，通过 stdio 上的 JSON-RPC 与它通信 [L16]。**每个任务一个运行时进程**，启动时带一份生成的 profile patch，任务结束时关闭，因为每个任务就是这样拿到自己的 trace 上下文的 [P3]。在验证里，启动约 1 s，运行时占 0.55 GiB [P5] |
| 模型 | Agentgateway，`http://inference-gateway.inference.svc.cluster.local/v1`，OpenAI 兼容 [G10] |
| 工具 | 一个 MCP server：Agentgateway 的 `/mcp` 端点，请求头里带一个静态密钥 [N15]。它后面有三个工具：舞台摄像头、沙箱、图像编辑（3.5a）。已实现的是两个：摄像头工具已在 2026-11-28 取消，它的 target 已在 2026-11-30 从清单里删除。此前是：直接访问两个 MCP server。意图是：它自己不带 shell 或文件工具；SDK 的 minimal profile 包含本地执行，能否去掉未知 [L33] |
| 链路追踪 | harness 不产生 span [N44]。演示应用给每个任务的运行时一个静态的 `traceparent` 请求头，用于模型 provider 和 MCP server；网关随后把该任务的模型调用和工具调用放进该任务的 trace [P1, P2] |
| 记忆 | PowerContext 插件，安装在 Pod 卷上的 harness home 里 [G9] |
| 重要的设置 | 关闭向 DeepSeek 上传会话日志 [L25]；harness home 不与其他任何东西共用 |
| 安装后验证 | 运行时能启动；一条指令产生预期的两次工具调用；同一会话里的后续指令从 PowerContext 得到上下文 |

**版本**。按负责人 2026-11-27 的决定（第 10 节），这一层固定为请求路径上实际用到的东西：SDK `0.2.2rc2` 及其运行时。此前固定的是 CLI `0.2.2-rc.1`，选它是因为 PowerContext 插件是针对它验收的 [G8]；那个版本没有对应的 SDK。因此，固定的运行时**不是**插件验收时所针对的版本。在运行之前，这一点保持 Unknown [L17]，它是风险 R19；其他注意事项是 R18、R20 和 R21。

早先的设计，作为演示改变之前的计划记录保留下来：harness 运行在开发者的 MacBook 上，而不是集群里。`@deepseek-ai/dsh@0.2.2-rc.1`（需要 Node 24.9 或更新），配置一个协议为 `openai-completions` 的自定义模型 API，其 base URL 是 port-forward 出来的网关 [G10]；配置走 stdio 的 OpenSandbox MCP server [F4]；以及 PowerContext 插件 [G8]。

## 4. 安装顺序

![安装步骤 1 到 26，按 make 目标分组：provision、bootstrap、deploy，然后是 verify、demo、benchmark 和 destroy](assets/diagrams/install-order.svg)

*步骤按下表的顺序排列，按 `make` 目标分组。精确的依赖关系在后面的图里。（图中文字为英文。）*

箭头表示 "必须先存在"。这个顺序由 virtual test 强制保证：如果某个步骤渲染出的自定义资源，其 CRD 要到后面的步骤才安装，这个步骤就失败；使用了此前没有任何步骤创建的命名空间的步骤也会失败。

**命名空间最先创建，任何步骤都不依赖 `helm --create-namespace`**。一份清单（[`components/namespaces/manifests/namespaces.yaml`](../components/namespaces/manifests/namespaces.yaml)）创建 `monitoring`、`agentgateway-system`、`inference`、`opensandbox-system`、`opensandbox` 和 `powercontext`；`full` 再加上 `kagent`。有两个原因，都是在本地验证里发现的 [K11]：

- 不在本仓库里的 Secret（Grafana 管理员、OpenSandbox API key、PowerContext token、provider 密钥）在部署时创建，*早于*读取它们的 chart，所以它们的命名空间必须已经存在。
- OpenSandbox 在 `opensandbox` 里创建沙箱 Pod，而没有任何 chart 创建这个命名空间。它的 chart 还会自己创建 `opensandbox-system`，并且不能接管已有的同名命名空间，所以把 `base.fastSandbox.namespaces.createSystem` 设为 `false`。

这份计划的早先版本两者都没有；`inference` 和 `powercontext` 里手写的清单也会被应用到尚不存在的命名空间里。

```mermaid
flowchart TD
  subgraph provision
    TF[Vultr VPC, firewall, cp-0, gpu-0]
  end
  subgraph bootstrap
    NODE[Node prep: KVM check on cp-0; NVIDIA driver + toolkit on gpu-0]
    K3S[K3s server on cp-0, agent on gpu-0, node labels]
    NS[Namespaces]
    GWAPI[Gateway API CRDs v1.6.3]
    GAIE[Inference Extension CRDs v1.6.2]
    KATA[Sandbox runtime: the gVisor RuntimeClass by default; kata-deploy 4.4.0 for the opt-in; nothing for runc]
    HAMI[HAMi 2.11.0]
  end
  subgraph deploy
    MON[kube-prometheus-stack 93.11.1]
    SCRAPE[Monitors for HAMi and kata-monitor]
    AGWCRD[agentgateway-crds v1.7.0]
    AGW[agentgateway v1.7.0]
    GW[Gateway inference-gateway, two listeners]
    JG[Jaeger 2.23.0]
    TRW[Tracing wiring: gateway policy, PowerContext ConfigMap]
    MCP[MCP endpoint: backend, route, key and tool policies]
    DEMO[Demo routes and rate limits]
    VLLM[vLLM x2]
    IMG[Image model: vLLM-Omni, FLUX.2 klein]
    STT[Speech: Whisper on vLLM]
    LLMD[llm-d router: EPP, InferencePool, HTTPRoute]
    NETPOL[Sandbox NetworkPolicy]
    OSB[OpenSandbox 1.2.1]
    PC[PowerContext + embedded seekdb]
    SUB[Agent Substrate 1.0.0: crds, podcert, atelet, substrate]
    KAGENT[kagent-crds, kagent 1.0.1]
  end
  TF --> NODE --> K3S
  K3S --> NS
  K3S --> GWAPI & GAIE & KATA & HAMI
  NS --> MON --> SCRAPE
  NS --> AGWCRD & GW & VLLM & OSB & PC & KAGENT
  KATA --> SCRAPE
  HAMI --> SCRAPE
  GWAPI --> AGWCRD --> AGW
  GAIE --> AGW
  MON --> AGW --> GW
  NS --> JG
  GW --> TRW
  JG --> TRW
  GW --> MCP & DEMO
  TRW -.ConfigMap.-> PC
  JG -.OTLP endpoint.-> VLLM & STT & LLMD
  HAMI --> VLLM & IMG & STT
  GW --> IMG & STT
  VLLM -.ServiceAccount.-> IMG & STT
  MON --> VLLM
  GW --> LLMD
  GAIE --> LLMD
  MON --> LLMD
  VLLM -.pods selected by InferencePool.-> LLMD
  KATA --> OSB
  NS --> NETPOL --> OSB
  MON --> PC
  LLMD --> KAGENT
  NS --> SUB --> KAGENT
  JG -.OTLP endpoint.-> SUB
  GW --> EGR[sandbox-egress]
  EGR -.proxy port.-> NETPOL
```

### 步骤、Makefile target 和 profile

步骤 ID 就是 `profiles/<profile>/profile.yaml` 里的那些。

| # | 步骤 | `make` target | `external-api` | `minimal` | `full` |
| --- | --- | --- | --- | --- | --- |
| 1 | Terraform：VPC、防火墙组、`cp-0` | `provision` | 是 | 是 | 是 |
| 2 | Terraform：`gpu-0` | `provision` | 否 | 是 | 是 |
| 3 | 准备 `cp-0` 节点（gVisor 二进制和 containerd drop-in；只有选用 `kata` 时才检查 KVM） | `bootstrap` | 是 | 是 | 是 |
| 4 | 准备 `gpu-0` 节点（驱动、toolkit） | `bootstrap` | 否 | 是 | 是，并在 `gpu-0` 上加污点 `nvidia.com/gpu=present:NoSchedule`（3.10a） |
| 5 | K3s server、agent、节点标签、把 kubeconfig 取到 MacBook | `bootstrap` | 只有 server | 是 | 是，带第 2 节的三个 feature gate |
| 6 | `namespaces`：profile 用到的每个命名空间（`full` 再加 `kagent`、`ate-system` 和 `podcertificate-controller-system`） | `bootstrap` | 是 | 是 | 是 |
| 7 | `gateway-api-crds` | `bootstrap` | 是 | 是 | 是 |
| 8 | `inference-extension-crds` | `bootstrap` | 否 | 是 | 是 |
| 9 | `gvisor`（默认：它的 `RuntimeClass`）；或者用 `SANDBOX_RUNTIME=kata` 时是 `kata`；`runc` 不需要任何步骤 | `bootstrap` | 是 | 是 | 是 |
| 10 | `hami` | `bootstrap` | 否 | 是 | 是 |
| 11 | `monitoring` | `deploy` | 是 | 是 | 是 |
| 12 | `scrape-bootstrap` | `deploy` | 默认没有；选用 `kata` 时是 kata-monitor | HAMi；只有选用 `kata` 时才有 kata-monitor | 同 `minimal` |
| 13 | `agentgateway-crds`, `agentgateway` | `deploy` | 是，关闭 Inference Extension 支持 | 是 | 是 |
| 14 | `gateway` | `deploy` | Gateway，外加给外部 provider 的一个 `AgentgatewayModel` | 是 | 是 |
| 14a | `tracing`（Jaeger）、`tracing-wiring` | `deploy` | 是 | 是 | 是 |
| 14b | `mcp`（Gateway 的 MCP 端点）、`sandbox-egress`（egress 监听器的路由）、`demo-entry`（公开路由、限流）、`demo-limits`（演示应用的队列限额） | `deploy` | 是 | 是 | 是 |
| 15 | `vllm` | `deploy` | 否 | 是 | 是 |
| 16 | `image-model`（vLLM-Omni 上的 FLUX.2 [klein] 4B） | `deploy` | 否 | 是 | 是 |
| 17 | `speech`（vLLM 上的 Whisper） | `deploy` | 否 | 是 | 是 |
| 18 | `llm-d` | `deploy` | 否 | 是 | 是 |
| 19 | `sandbox-network-policy` | `deploy` | 是 | 是 | 是 |
| 20 | `opensandbox` | `deploy` | 是 | 是 | 是 |
| 21 | `powercontext`（构建并导入镜像，然后应用清单） | `deploy` | 是 | 是 | 是 |
| 22 | `kagent-crds`、`substrate-crds`、`substrate-podcert`、`substrate-atelet`、`substrate`、`kagent`（3.10a）：运行一次 `kagent install`，它还会创建证书颁发机构、共用的 PostgreSQL 和各个 Secret | `deploy` (`deploy-kagent`) | 否 | 否 | 是 |
| 23 | 各层的健康检查（第 3 节里的 "安装后验证"） | `verify` | 是 | 是 | 是 |
| 24 | 演示。此前是：五步的编码 agent 任务，已被现场照片编辑演示取代（[`demo.md`](demo.md)） | `demo` | 是 | 是 | 是 |
| 25 | 实验 | `benchmark` | 只有 2 和 3（没有 GPU） | 全部三个，按该 profile 的范围 | 全部三个 |
| 26 | `terraform destroy` | `destroy` | 是 | 是 | 是 |

`make virtual-test` 独立于这条链：它不需要服务器，在纸面上检查这三个 profile 从 `namespaces` 到 `kagent` 的步骤，以及 `local` profile 的对应步骤（[`deployment-options.md`](deployment-options.md) 第 8 节）。

步骤 22 是 `deploy` 里唯一已经写好的步骤：`make deploy-kagent PROFILE=full` 运行 [`hack/deploy-kagent.sh`](../hack/deploy-kagent.sh)，它用 `kagent install` 安装那六个 release。virtual test 用同样的 values 渲染同样的六个 chart，并与 CLI 自己的 dry-run 结果比较（第 7 节第 13 项）。

只在 `local` profile 里（步骤 `demo-app`）：演示应用，它也提供 OpenSandbox MCP server 运行所用的镜像。不在任何 profile 里：摄像头工具，它原本要运行在集群之外，已在 2026-11-28 取消（Gateway 这一侧为它准备的配置已在 2026-11-30 删除）。步骤 `mcp` 和 `demo-entry` 已经带有 Gateway 这一侧的配置。图像编辑模型和语音转文字是随 2026-11-27 的 GPU 预算决定加入 `minimal` 和 `full` 的（第 6 节）；Jaeger、MCP 端点和公开路由是同一天随演示的第二版加入的。

## 5. 请求路径

> 下面的推理、执行和上下文路径都从 MacBook 上的 harness 出发。这个起点属于早先那个从终端驱动的演示，已被取代：在照片编辑演示里，请求从手机发起，经公开入口到达集群，集群内部的各跳见 [`demo.md`](demo.md) 第 3 节。第一跳之后的一切（网关、EPP、vLLM、OpenSandbox、Kata、PowerContext、抓取）都没有变。port-forward 仍然是操作者自己访问的路径。

"pf" 指从 MacBook 发起的 `kubectl port-forward`。**port-forward 仍然是假设**，架构文档里已有记录：负责人没有确认它，也没有测试过，尤其是长时间的流式响应和多个并发 agent 的情况。本地端口只是示例。

### 推理

```text
DeepSeek Harness (MacBook)
  -> http://localhost:8080/v1            HTTP, OpenAI-compatible; pf to svc/inference-gateway.inference:80
  -> Agentgateway proxy pod              HTTP :80 (Gateway listener)
       -> llm-d EPP                      gRPC ext-proc, svc/qwen3-4b-epp.inference:9002: "which replica?"
  -> vLLM replica chosen by the EPP      HTTP, pod IP :8000
  -> GPU slice                           HAMi quota, 11 GiB per replica
```

Gateway 按一条 `HTTPRoute` 路由，其后端是 `InferencePool`；这个 pool 把 EPP 指定为它的 endpoint picker（端口 9002），并选择端口 8000 上的 vLLM Pod。EPP 读取每个副本在端口 8000 上的 `/metrics` 来给它们打分 [C3]。

图像编辑和转写请求从同一个 Gateway 进入，直接到各自唯一的 Pod：`POST /v1/images/edits` 到 `svc/flux2-klein-edit:8000`（18 GiB 切片），`POST /v1/audio/transcriptions` 到 `svc/whisper-turbo:8000`（3 GiB 切片），各由一条精确路径的 `HTTPRoute` 路由，不经过 EPP。

**这是设计；对图像编辑来说，它还没有实现。** 今天唯一真正运行图像编辑的地方是 Local 方案里的演示应用，在那里应用自己通过 HTTPS 调用外部服务商，密钥放在应用自己的 Secret 里（Azure，后备是阿里云百炼；`apps/demo/ail_demo/imaging/`）。这次调用不经过网关：没有网关的 span、指标或策略作用于它，应用改为发出自己的 span。Local profile 确实在网关上声明了一条 `image-edit` 模型路由，配一个占位 Secret，应用里也为它写了一个 `gateway` 后端；但没有任何东西调用这条路由，那个后端也从未运行过。经过网关的路径仍是记录在案的设计（负责人 2026-11-29 的决定，第 10 节：一次有意的、暂时的偏离）；改回去需要做什么，见 [`../apps/demo/README.md`](../apps/demo/README.md) 的“密钥放在哪里”。

在 `external-api` 里，路径止于 Agentgateway，它用 Secret 里的密钥，通过 HTTPS 调用外部 provider。

### 执行

**从负责人 2026-11-27 的决定起，执行路径是下面这一条**；再往下的那条是早先的设计，作为记录保留。

```text
DeepSeek Harness (demo application's pod)
  -> http://inference-gateway.inference.svc.cluster.local/mcp
                                         MCP over Streamable HTTP + API key (role "agent")
  -> Agentgateway proxy pod              authenticates the key, authorises the tool, emits a span
  -> opensandbox-mcp.opensandbox-system:8000
                                         MCP over Streamable HTTP; admits the proxy pods only
  -> OpenSandbox lifecycle server        HTTP + API key; proxies the command to the sandbox
  -> sandbox pod on cp-0                 runtimeClassName gvisor

and out of the sandbox, the only way there is:

sandbox pod (http_proxy, https_proxy = the gateway Service's address, port 3128)
  -> Agentgateway proxy pod, listener `egress`
                                         answers 403 itself for every host that no route names
                                         (the demo: every host); counts, logs and traces it
anything else from the sandbox           rejected by the NetworkPolicy
```

另外两个工具走同样的前两跳，然后去演示应用（`edit_image`），或者出去到台上的摄像头工具（`capture_frame`）。创建和删除沙箱不是工具调用：演示应用通过 OpenSandbox SDK 直接向 lifecycle server 发起。

早先的设计，已被取代：

```text
DeepSeek Harness (MacBook)
  -> opensandbox-mcp (MacBook)           MCP over stdio
  -> http://localhost:8090               HTTP + API key; pf to svc/opensandbox-server.opensandbox-system:80
  -> OpenSandbox lifecycle server        creates a BatchSandbox (sandbox.opensandbox.io/v1alpha1)
  -> OpenSandbox controller              creates the pod in namespace opensandbox
  -> sandbox pod on cp-0                 runtimeClassName gvisor: a container behind a user-space kernel
                                         (with SANDBOX_RUNTIME=kata: kata-qemu-runtime-rs, a QEMU guest under KVM)
```

命令和文件操作走同一条路，经过 lifecycle server 的代理（`--use-server-proxy`），因为只有那个 Service 做了 port-forward。上游已经把经 server 代理的数据路径置于维护模式，并推荐使用它的 ingress gateway [F6]；`execd` 在 Pod 里监听哪个端口没有查过。在那个早先的设计里，MCP 流量不经过 Agentgateway；现在经过（见上文和 3.5a）。

### 上下文

```text
DeepSeek Harness (MacBook), PowerContext plugin
  -> http://localhost:8000               HTTP + bearer token; pf to svc/powercontext.powercontext:8000
  -> PowerContext                        single process
  -> seekdb                              in-process library; files under /data/seekdb on the pod's volume
```

PowerContext 和 seekdb 之间没有网络跳转。

### Kubernetes API

```text
kubectl (MacBook) -> https://<cp-0 public address>:6443   TLS, client certificate from the K3s kubeconfig
```

### 指标抓取

所有抓取都由命名空间 `monitoring` 里的 Prometheus Pod 发起。

| Target | 端点 | 如何发现 |
| --- | --- | --- |
| vLLM 副本 | pod `:8000/metrics` | `components/vllm/manifests/vllm.yaml` 里的 `PodMonitor` |
| 图像模型、语音 | pod `:8000/metrics` | 各自清单里的 `PodMonitor`。vLLM-Omni 为扩散模型导出哪些指标没有核实过 |
| llm-d EPP | `svc/qwen3-4b-epp:9090/metrics` | llm-d chart 里的 `ServiceMonitor` |
| Agentgateway 控制器 | `svc/agentgateway.agentgateway-system:9092/metrics` | Agentgateway chart 里的 `ServiceMonitor` |
| Agentgateway 代理 | 代理 Pod 的指标端口（按 chart 注释是 15020） | Agentgateway chart 里的 `PodMonitor` |
| HAMi scheduler | `svc/hami-scheduler.kube-system:31993`，到容器的 9395 | `scrape-bootstrap-components.yaml` 里的 `ServiceMonitor` |
| HAMi device plugin（vGPU monitor） | `svc/hami-device-plugin-monitor.kube-system:31992`，到容器的 9394 | 同上 |
| kata-monitor | `cp-0` 上的 pod `:8090/metrics` | 同一文件里的 `PodMonitor` |
| PowerContext | `svc/powercontext:8000/metrics`，bearer token | PowerContext 清单里的 `ServiceMonitor` |
| kubelet 和 cAdvisor、node-exporter、kube-state-metrics | chart 默认值 | `kube-prometheus-stack` |
| OpenSandbox | **不抓取**：它只导出 OTLP，目前没有计划部署 collector [I4]。Jaeger 只接收 trace | - |
| Jaeger | 本计划里不抓取；它在端口 8888 上暴露自己的指标 | - |

Agentgateway 代理每 5 s 抓取一次，而不是 chart 的 15 s，因为演示的限流计数器要读它 [N19]。

Grafana 通过 port-forward 到它的 `ClusterIP` Service 来访问。

### Trace

span 是推送的，不是拉取的，通过 OTLP 发到 `jaeger.tracing.svc.cluster.local`：Agentgateway 代理、llm-d EPP 和 vLLM Pod 用 4317 上的 gRPC；PowerContext 用 4318 上的 HTTP。

| 跳 | span 来自 | 是否与前一跳在同一条 trace 里 |
| --- | --- | --- |
| 手机到演示应用 | Agentgateway（server span，`public` 监听器） | trace 从这里开始 |
| 演示应用到语音或图像模型 | Agentgateway；语音有 vLLM 的；vLLM-Omni 没有 [N40] | 是，前提是应用把上下文传下去。应用的第一版直接调用图像提供方，不经过网关，并为此发出自己的 span |
| harness 到模型 | Agentgateway、EPP、vLLM | **是**。演示应用启动每个任务的 harness 运行时时，把该任务的 `traceparent` 作为静态请求头；网关接着它往下传 [P1, P2]。在模型调用内部，三者连在一起（EPP 是推断 [N37]） |
| harness 到工具 | Agentgateway（`tools/call`，带工具名和耗时 [N34]） | **是**，方式相同 [P1]。OpenSandbox 没有 span [N41] |
| 沙箱到外部 | Agentgateway（server span，`egress` 监听器，状态码 403） | 当命令发出的请求带有上下文时是，脚本化的演练就是这样做的 [P16]；否则是一条单独的 trace |
| harness 到 PowerContext | PowerContext，如果它做链路追踪 [N43] | 否：没有发现插件会把上下文传下去 |

所以，观众的一个请求就是一条 trace，harness 的各轮平铺在演示应用的一个 span 之下（[`demo.md`](demo.md) 第 10 节）。代价是每个任务一个 harness 运行时（风险 R26）。在负责人 2026-11-27 的决定之前，每一轮模型调用和每一次工具调用都是一条单独的 trace，按时间对齐。

## 6. GPU 显存预算

![L40S 按 HAMi 配额切分：两个 11 GiB 的副本、图像模型 18 GiB、语音 3 GiB；以及一个副本在它的 11 GiB 里装了什么](assets/diagrams/gpu-budget.svg)

*显卡的切分和一个副本的内部，按比例绘制。纸面预算。（图中文字为英文。）*

**这是纸面预算，不是测量结果**。下面没有一个数字是在 GPU 上观察到的。这个划分由负责人在 2026-11-27 决定（第 10 节），取代了早先的计划：两个副本各 20 GiB，卡上其余部分不分配；理由和备选方案见 [`deployment-options.md`](deployment-options.md) 第 7 节。

### 配额

一块 L40S，标称 48 GB。NVML 报告的可用量还没有读过；如果 "48 GB" 是十进制，约为 44.7 GiB，如果是二进制，就是 48 GiB。

| 租户 | Pod 数 | HAMi 配额（`nvidia.com/gpumem`） | 清单 |
| --- | --- | --- | --- |
| 小模型，vLLM 上的 Qwen3-4B | 2 | 各 11 GiB（11264 MiB） | [`vllm.yaml`](../components/vllm/manifests/vllm.yaml) |
| 图像编辑，vLLM-Omni 上的 FLUX.2 [klein] 4B | 1 | 18 GiB（18432 MiB） | [`flux2-klein.yaml`](../components/vllm-omni/manifests/flux2-klein.yaml) |
| 语音转文字，vLLM 上的 Whisper large-v3-turbo | 1 | 3 GiB（3072 MiB） | [`whisper.yaml`](../components/vllm/manifests/whisper.yaml) |
| **合计** | 4 | **43 GiB**（44032 MiB） | [L10] |

- 如果卡有 44.7 GiB，还剩约 1.7 GiB 没有分配；如果是 48，则剩 5 GiB。如果 NVML 报告的可用量少于 43 GiB，最后一个 Pod 调度不上。
- 没有设置 `nvidia.com/gpucores` 限制：四个 Pod 自由共享计算时间。HAMi 在这里限制的是显存，不是吞吐。进行中的图像编辑会拖慢 LLM 副本，拖慢多少没有人测过；现在由实验 1 来测。

### 一个 LLM 副本在它的 11 GiB 里需要什么

| 项目 | 大小 | 依据 |
| --- | --- | --- |
| 权重，BF16 | 约 7.5 GiB | Hugging Face 上三个 safetensors 文件之和：8,044,982,000 字节 |
| 每个 token 的 KV cache | 147,456 字节 | 2（K 和 V）x 36 层 x 8 个 KV head x 128 head dim x 2 字节，来自模型的 `config.json` |
| 一个完整的 8192 token 上下文的 KV cache | 约 1.13 GiB | 8192 x 147,456 字节 |
| CUDA 上下文、计算图、激活值 | 未知；假设 1 到 2 GiB | 没有测量 |
| vLLM 在 `--gpu-memory-utilization=0.90` 下按多少来规划 | 9.9 GiB | 0.90 x 11 GiB |
| **剩下的 KV cache** | **约 0.4 到 1.4 GiB** | 9.9 - 7.5 - (1 到 2)；介于一个完整上下文的三分之一和一个多一点之间 [L27] |

**这很紧，而且比 20 GiB 的计划紧得多**。有两个后果：

- **副本可能启动不了**。vLLM 在启动时检查 KV cache 至少能容纳一个 `--max-model-len` 个 token 的请求，容纳不了就退出 [L26]。一个 8192 token 的上下文需要 1.13 GiB；上面的纸面范围正好跨在它两侧。负责人的决定是保留 8192，在真实硬件上见分晓（第 10 节）；如果失败，风险 R14 给出了依次调整的顺序。
- **容量按 token 算，不按上下文算**。如果能启动，一个副本在它所有运行中的请求之间，总共能容纳约 2,900 到 10,000 个 token 的 KV cache。演示的规划调用很短（带上工具定义是几百到约 1,500 个 token；本地验证里那次是 275），所以放得下好几个；早先计划里的 "一个副本上 2 到 4 个 agent，每个都有完整的 8192 token 上下文" 则放不下。

`deployment-options.md` 的早先版本给这个配额写的是 "约 2.4 GiB 的 KV cache，两个完整上下文"。那个数字漏掉了为 CUDA 上下文和激活值假设的 1 到 2 GiB，而 vLLM 在确定 cache 大小之前会先减去这部分。上表是更正后的算术。

### 图像模型和语音需要什么

- **图像模型，18 GiB**。如果全部留在 GPU 上，权重是 14.9 GiB [L7]。一次 1024 x 1024 编辑的工作显存未知 [L8]，vLLM-Omni 也没有查到与 `--gpu-memory-utilization` 等价的参数；它到底能不能在 HAMi 配额下运行，未知 [L9]。
- **语音，3 GiB**。权重是 1.51 GiB [L13]；vLLM 在 3 GiB 之内如何为 encoder-decoder 模型安排显存，未知 [L23]。

### vLLM 的预分配与 HAMi 的限制如何相遇

vLLM 不按需分配 KV cache。启动时，它从自己能看到的 GPU 显存里拿走固定的一份，加载权重之后剩下多少，就全部给 KV cache。这一份由 **`--gpu-memory-utilization`** 设定：这是每个实例的比例，v0.31.0 里默认是 0.92 [C12]。清单里设的是 `0.90`。

这个比例是相对于*进程看到的*显存而言的。在 HAMi 下，容器内的库（HAMi-core）拦截报告和分配设备显存的 CUDA 和 NVML 调用 [D6]，所以预期进程看到的是一块 11 GiB 的设备：

- 预期情况：vLLM 看到 11 GiB，按 0.90 x 11 = 9.9 GiB 来规划，加载 7.5 GiB 的权重，再把扣除自身开销后剩下的部分，大约 0.4 到 1.4 GiB，预分配为 KV cache。配额内还有 1.1 GiB 空着，留给 vLLM 没有计入的分配。
- 失败时的特征：如果 vLLM 看到的是整块卡，0.90 就意味着约 43 GiB。HAMi 拒绝超过 11 GiB 的分配，所以副本会在启动时构建 KV cache 的阶段，因 CUDA out-of-memory 错误而失败。HAMi-core 的拦截对这个镜像里的 CUDA 13.0 库是否有效，未知 [D7]。
- 第二个控制手段：`--kv-cache-memory-bytes` 显式设定 KV cache 的大小，并让 vLLM 忽略 `--gpu-memory-utilization`。如果这个比例在 HAMi 下表现不对，就设置它（例如 1.5 GiB），这样分配就不再取决于进程以为的设备大小。

vLLM v0.34.0 改变了这个默认机制（它通过 CUDA 虚拟内存预留，按测得的空闲显存来确定 cache 大小）。这是版本固定在 v0.31.0 的两个原因之一；见 [`compatibility.md`](compatibility.md)。

## 7. virtual test 覆盖什么

`make virtual-test`（脚本：[`hack/virtual_test.py`](../hack/virtual_test.py)）不需要集群，也不需要凭据。对每个 profile（Cloud 一侧的三个 profile 和 `local`），它：

1. 按固定的版本获取每个固定的 chart 和官方 CRD 清单；
2. 对照 Kubernetes v1.37.2 检查每个 chart 和子 chart 的 `kubeVersion` 约束；
3. 用 `helm template` 和本仓库里的 values 文件渲染每个 chart；
4. 用严格模式的 kubeconform 校验所有渲染出的和手写的清单，对照 Kubernetes v1.37.2 的 schema；对自定义资源，则对照从同一 profile 中更早步骤安装的 CRD 里提取的 schema（缺少 CRD 就是失败，绝不忽略；`CustomResourceDefinition` 对象本身只做结构检查，因为这个 kind 没有公开发布的 schema）；
5. 检查每个自定义资源使用的 group、version 和 kind 都由某个已安装的 CRD 提供，并且在安装顺序上排在那个 CRD 之后；同样检查步骤用到的每个命名空间（它的 release 命名空间、每个资源的命名空间，以及步骤声明为只在运行时使用的命名空间）都由更早的步骤创建，并且没有 chart 渲染出更早步骤已创建的命名空间；
6. 检查文档写明的 Kubernetes 范围，并读取固定 tag 处上游的 `go.mod` 文件和指南，确认各组件在 API 版本上一致；
7. 匿名检查引用到的每个镜像 tag 在它的 registry 里存在；
8. 对声明了平台的 profile（`local`：`linux/arm64`），检查它用到的每个镜像都为该平台发布；
9. 检查每个 Gateway API 引用都能在该 profile 渲染出的内容里解析：路由的 Gateway、监听器和后端，策略的目标，集群内的 MCP target。日后由自有代码创建的 Service，只有在 profile 步骤声明了它时才通过；
10. 从两个方向检查链路追踪：开启时，清单点名的每个 OTLP 端点都是渲染出的 Jaeger 的某个 Service 和端口；关闭时（`local` profile 的默认情况），tracing 命名空间里不渲染任何东西，也没有清单点名那里的端点 [N47]；
11. 检查沙箱出口除了经过网关之外都是封闭的：沙箱的 `NetworkPolicy` 恰好只把 Gateway 监听器 `egress` 的端口开放给该 Gateway 的 Pod，监听器有一条以 4xx 拒绝的兜底路由，其上任何做转发的路由都写明主机名 [P18]；
12. 检查渲染出的 ConfigMap `demo-limits` 里，演示应用同时运行的任务数与 profile 声明的一致：`local` 里是 1 [Q9]；
13. 对 `full`：检查每个选择 GPU 节点的工作负载都容忍它的污点，而 Agent Substrate 的节点代理既不容忍它，也不选择该节点 [Q4]；并用仓库里的配置运行 kagent CLI 的 `install --dry-run`，检查它将要应用的 release、chart、版本、命名空间、顺序和合并后的 values，就是 profile 的步骤所渲染的那些 [Q8]。

它**不能**证明：GPU 被检测到；驱动和 toolkit 能配合 HAMi 工作；`runsc` 已安装且 gVisor Pod 能启动；KVM 可用；Kata 客户机能启动；HAMi 能调度或限制任何东西；任何控制器在运行时行为正确；请求能流通；策略被强制执行；节点带有污点；`kagent install` 能成功；span 被发出或并入某条 trace；以及任何性能数字。没有用本地的 kind 或 k3d 集群做服务端 dry-run：准备这些内容的机器上没有运行 Docker，而且这样的集群也不会为 GPU、Kata 或 KVM 增加任何依据。

## 8. 风险和回退触发条件

| # | 风险 | 触发条件 | 回退 |
| --- | --- | --- | --- |
| R1 | HAMi 或 Kata 在 K3s 内置的 containerd 上不工作 [D3, E5] | 按文档配置后，HAMi device plugin 没有注册 `nvidia.com/gpu`，或者 `kata-qemu-runtime-rs` Pod 启动不了，而且原因是 K3s 的 containerd 布局 | kubeadm 加 Kubernetes v1.37.3 和独立的 containerd 2.3 或更新。从 `namespaces` 步骤起的一切都不变 |
| R2 | OpenSandbox 1.2.1 在 Kubernetes 1.37 上行为异常（缺口 G1，按决定接受，第 10 节）[A11] | 沙箱没有被创建或清理，错误指向 Kubernetes API | 更新的、提高了上限的 OpenSandbox 版本，如果届时有的话。**第一回退方案，由负责人在 2026-11-27 指定：`kubernetes-sigs/agent-sandbox`**，它不声明上限，在一次验证里在 1.37 上运行过 [M14, M15]，代价是重做执行路径（[`sandbox-options.md`](sandbox-options.md) 第 2 节）。把 Kubernetes 降到 1.34 会离开 llm-d 文档写明的范围 [A7]，需要负责人做新的决定 |
| R3 | vLLM 无法在它的 HAMi 配额内启动，因为限制没有被看到或没有生效 [D7] | 启动时 CUDA out-of-memory，或者 HAMi 指标显示限制没有生效 | `--kv-cache-memory-bytes`；然后改为一个副本；再然后报告 HAMi 的 GPU 共享与这个 vLLM 镜像不兼容 |
| R4 | L40S 规格无法部署 [J2] | Vultr 拒绝订单，或者没有任何区域列出 | A40 48 GB 或 A100 80 GB 规格；会改变实验 1 的受控变量；由负责人决定 |
| R5 | llm-d EPP 和 Agentgateway v1.7.0 不能互操作 [B11] | Gateway 不咨询 EPP，或者 `InferencePool` 状态报错 | Agentgateway v1.5.0，即 llm-d v1.0.0 发布说明里点名的版本；文档写明的 Kubernetes 和 Gateway API 范围相同 |
| R6 | 嵌入式 seekdb 在 PowerContext 容器里跑不起来 [G6] | 设置 `DATABASE_KIND=seekdb` 后 server 不就绪 | 在同一份清单里改用 PowerContext 默认的 SQLite 后端；或者用上游 chart 接外部 OceanBase |
| R7 | port-forward 撑不住流式响应或并发 | 流被切断；2 到 4 个 agent 时出错 | 用 Vultr 防火墙限制为只允许负责人地址访问的 NodePort、SSH 隧道或 WireGuard 链路。由负责人决定 |
| R8 | （仅选用 Kata 时）`kata-qemu-runtime-rs` 这个 class 不适合 OpenSandbox [E9, E10] | 沙箱 Pod 以 Rust 运行时特有的方式失败 | 同时启用 Go 的 `qemu` shim，并让 OpenSandbox 指向 `kata-qemu` |
| R9 | 路由参数没有校准 | - | 前缀缓存过滤器的默认吞吐常数是上游针对 H100 上的 Qwen3-32B 校准的；llm-d 自带校准工具。影响实验 1 的路由对比，不影响正确性 |
| R18 | SDK 运行时 `0.2.2rc2` 的行为与 tag `dsh-v0.2.2-rc.2` 处的文档不符，或者不是从那个 tag 构建的 [L31, L34] | 该 tag 处文档里写的配置项、profile 或 MCP 设置在运行时里不起作用 | 找到运行时真正的源码版本，读那里的文档；更新的 SDK 版本需要新的依据，固定的版本才能动 |
| R19 | **PowerContext 插件不能配合固定的 harness 版本工作**。上游只针对 CLI `0.2.2-rc.1` 验收过它，并说不要推断它支持其他版本；固定的是 SDK `0.2.2rc2`，它的 minimal profile 还省掉了 base profile 的一些部分 [G8, L17]。做版本决定时已知情并接受 | 插件装不上或加载不了；没有记忆被写入或准备好 | 演示应用通过 PowerContext 的 HTTP API 读写各轮记录 [L19]；harness 则不带插件运行 |
| R20 | harness 运行时启动太慢，或者对演示应用的 Pod 来说太大，或者不能同时承载多个会话 [L32] | 第一次响应要等很多秒；内存随会话数增长；超出 Local 的预算 | 随应用一起启动它；限制并发会话数；只有必要时才每个会话一个运行时。如果怎么都放不下：回退方案 B（kagent）或 C（应用里写一个循环），见 `demo.md` 第 2 节，需要负责人做新的决定 |
| R21 | harness 自带的 shell 工具在 SDK profile 里关不掉，于是模型指挥的命令可能在演示应用的 Pod 里运行 [L33] | 去掉本地执行的 profile patch 被拒绝或被忽略 | 把运行时放在一个没有凭据、没有出口的单独容器里运行；或者用回退方案 C，那里的循环从构造上就只有演示的工具 |
| R10 | 上层项目变化很快 | DeepSeek Harness 或 PowerContext 发布新版本 | 只有 `compatibility.md` 里有了新依据，固定的版本才变 |
| R11 | （仅选用 Kata 时）实验 2 的 Kata 开销指标在 Rust 运行时下可能不存在 [E11] | `kata-monitor` 不导出它 | 用别的办法测量开销，或者在这个实验里用 Go shim |
| R12 | Kata chart 里有一个浮动的镜像 tag（`quay.io/kata-containers/kubectl:latest`） | - | bootstrap 时解析成 digest 并记录下来 |
| R13 | 第一次启动要从 Hugging Face 下载约 8 GB 的权重 | 启动慢或失败 | 在 `bootstrap` 阶段预先拉取到节点缓存 |
| R14 | **11 GiB 对一个带 8192 token 上下文的副本来说太少** [L26, L27]。负责人在 2026-11-27 决定保留 8192 并测试：除非副本启动失败，否则下面的措施都不采用 | vLLM 启动时退出，说 KV cache 容纳不下 `max_model_len`；或者请求因 cache 已满而排队 | 按以下顺序，每一项都是对一个计划参数的改动，改动时要记录：(1) `--gpu-memory-utilization=0.95`，增加约 0.55 GiB 的 cache，配额里留 0.55 GiB 余量；(2) `--max-model-len=4096`，足够演示的提示词用，但改变了实验 1 的一个受控变量；(3) 把语音移出 GPU（选项 E），每个副本给 12.5 GiB；(4) `deployment-options.md` 第 7 节里的其他预算选项：一个副本（B）、更大的 GPU（C）、图像编辑走外部 API（D）。2 到 4 需要负责人决定 |
| R15 | 图像模型在它的 18 GiB 切片里放不下或跑不起来 [L8, L9] | 加载时或编辑过程中 CUDA out-of-memory；或者 vLLM-Omni 在 HAMi-core 下失败 | 更小的输出尺寸；vLLM-Omni 把文本编码器卸载到 CPU，代价是时延；然后是选项 C 或 D |
| R16 | 图像编辑抢走 LLM 副本的 GPU 时间 | 有编辑在运行时，规划调用明显变慢（实验 1 测量这一点） | 给图像 Pod 设 `nvidia.com/gpucores` 限制；或者在演示应用的队列里把编辑串行化 |
| R17 | 四个配额之和超过卡报告的容量 | 第四个 Pod 因 `nvidia.com/gpumem` 一直 `Pending` | 先读 NVML；先缩小没有测量过的配额（语音、图像），再动 LLM 的 |
| R22 | 用默认沙箱运行时 gVisor 时，演示的图像代码碰到 gVisor 没有实现的系统调用，或者运行慢很多 [M12] | 沙箱脚本在 `gvisor` 下失败或超时，在 `runc` 下通过 | 换一个图像库或构建方式；然后在有 KVM 的节点上用 `SANDBOX_RUNTIME=kata` |
| R23 | 沙箱刚报告 running 就发送的命令失败 [M8] | OpenSandbox server 返回 `BACKEND_CONNECTION_FAILED` | 演示应用重试几秒再放弃 |
| R24 | gVisor 在 x86_64 云节点上的表现与验证时在 arm64 上的不同 [M11, M19] | RuntimeClass 为 `gvisor` 的 Pod 在 `cp-0` 上启动不了，或者 containerd drop-in 没有被读取 | 检查 gVisor 针对该内核的 platform 选择及其文档写明的要求；然后用 `SANDBOX_RUNTIME=kata`，`cp-0` 能运行它，因为它仍是裸金属 |
| R25 | 沙箱出口依赖一条 `NetworkPolicy`，它现在有一个开口，通向网关的 egress 监听器 [M7, P14, P15] | 沙箱访问到集群外的地址，或者网关上 3128 以外的端口；重新部署后策略丢失；或者有人加了一条没有主机名的转发路由 | `make verify` 在每次部署时从沙箱里发三个请求（经代理到检查主机、到另一个主机、绕过代理）；virtual test 对照监听器检查该策略 [P18] |
| R26 | **每个请求一条 trace，代价是每个任务一个 harness 运行时** [P3, P5]：每个约 1 s 的启动时间和 0.55 GiB，用替身模型测过一次。而且这个机制依赖一个预发布版的 harness 原样发送静态请求头 | 并发时任务启动慢，或者演示应用的 Pod 内存耗尽；或者某个 harness 版本不再发送这个请求头 | 限制并发任务数（Local：一个）；如果请求头不再起作用，退回按时间对齐的 trace，即最初的设计 |
| R32 | harness 运行在节点上并用 cluster IP 访问网关时，harness 运行时的第一轮等了约 21 s；从 Pod 里则不会。原因没有查明 [P8] | 任务的第一次模型调用在任务开始 20 s 之后才出现 | 按设计把 harness 运行在 Pod 里；彩排时计时；如果出现，先看 MCP 客户端到网关的流 |
| R33 | （仅 `full`）**集群范围的 feature gate 没有和 HAMi、vLLM、llm-d、Kata 一起测试过** [P30]。它们只在本地验证里和网关、Jaeger、gVisor、OpenSandbox、Substrate、kagent 一起运行过 | 在 `minimal` 里正常的 Pod，在带这些 gate 启动的集群上失败；GPU 不再被通告 | 在路线图的 P0 基础设施阶段尽早做一次真实检查，赶在任何东西依赖 `full` 之前。如果原因是某个 gate，就把 kagent 从 `full` 里拿掉（它是可选的） |
| R34 | （仅 `full`）按负责人的决定，固定的是 kagent 对 Agent Substrate 的 fork v1.0.0，而不是上游的 v1.0.1 [P21, P31] | fork 和上游出现分歧 | 跟随 kagent 的发布：kagent 的要求变了，固定的版本才跟着变 |
| R35 | （仅 `full`）**一个集群上有两套沙箱系统**：演示用 OpenSandbox，kagent 用 Agent Substrate。在一个 arm64 节点上，一个沙箱加一个空闲 worker 时没有见到冲突 [P26]；在有负载时、在 x86_64 上、或有 kagent agent 在运行时的情况一无所知 | 一套系统活跃时，另一套的沙箱 Pod 失败或变慢；`cp-0` 上的 gVisor 资源不够 | 与 R33 相同的那次尽早的真实检查；如果两者不能共存，kagent 离开 `full` |
| R36 | （仅 `full`）让节点代理不上 `gpu-0`，靠的是 bootstrap 时设置的污点，因为它的 chart 没有节点选择器 [Q1, Q11] | `gpu-0` 上出现 `atelet` Pod；或者某个 GPU 工作负载因缺少 toleration 而 `Pending` | `hack/deploy-kagent.sh` 在安装前检查污点，安装后检查 Pod；virtual test 检查 toleration |
| R37 | （仅 `full`）`kagent install` 对每个 Helm release 等待五分钟，验证里第一次运行因镜像拉取慢而失败；第二次运行成功 [Q5] | 镜像还在下载时，安装因 Helm 错误而停止 | 再运行一次：它是幂等的。在 `bootstrap` 阶段预先拉取镜像 |
| R27 | 从 Cloud 集群访问不到舞台摄像头，或者它的隧道承载不了 MCP [N11] | `capture_frame` 失败，或者工具列表里没有这个工具 | 第一幕改用主讲人上传的照片继续（`demo.md` 第 12 节）。如果隧道怎么都调不通：在会场用 Local 方案 |
| R28 | 一个不应答的工具 server 会拖慢每个 agent 会话：在验证里，尽管设了 `FailOpen`，每次 `initialize` 和 `tools/list` 都多花 10 s [N10] | 摄像头所在的机器关机或隧道断开时，agent 运行启动很慢 | 给 target 设连接超时（已设置，未测试）；演示前检查，修不好就去掉这个 target |
| R29 | 在第三幕里拒绝全场点击的是公开入口，而不是网关：Quick Tunnel 的在途请求上限是 200 [L22] | 出现网关计数器上看不到的拒绝 | 演示时用命名隧道或公开的监听器；页面里限制每台手机的点击速率 |
| R30 | 静态密钥标识的是 agent，不是任务：agent 如果得知另一个任务的沙箱 id，就可以访问它 [N4, N5] | - | 沙箱 id 是随机的，存活时间短，agent 也不能列出沙箱。按任务发放凭据需要身份提供方，而负责人的约束里排除了它；演示接受这一点 |
| R31 | Jaeger 把 trace 存在内存里，按条数设上限：一次重启或一阵洪峰就会丢掉演示需要的那条 trace | 第三幕里 trace 视图是空的 | tap 路由按 2% 采样；存储上限远高于演示的量；视图会退回显示应用自己的计时 |

## 9. 留给负责人的待定事项

1. **GPU 规格和区域**。2026-11-26 时，L40S 规格没有任何区域列出。是等待、询问 Vultr，还是替换（`lax`/`lhr` 的 A40 48 GB，`ewr` 的 A100 80 GB）？所选区域还必须提供裸金属规格。
2. **裸金属规格**：`vbm-6c-32gb`（建议）或更便宜的 4 核 `vbm-4c-32gb`。`cp-0` 用裸金属这件事本身，在实验 2 跑完之前是已定的（第 10 节）。
3. **从 MacBook 访问**：确认 port-forward 作为访问路径（仍是假设），以及如何限制 `cp-0` 上的 TCP 6443。
4. **2026-11-27 已决定：MCP 经过 Agentgateway**（第 10 节，3.5a）。不再是待定事项。此前的选择是：直接到 OpenSandbox，还是经过 Agentgateway。
5. **用 vLLM v0.31.0 而不是 v0.34.0**：这遵循依据规则；请确认，或者接受一个未经测试的更新版本。（这一项里关于 harness 的那一半已经决定：SDK `0.2.2rc2`，第 10 节。）
6. **PowerContext 镜像**：自己构建带 `seekdb` extra 的镜像，偏离了 "只用官方制品"。备选：SQLite（上游默认）或用上游 chart 接 OceanBase。
7. **PowerContext 的模型**：用哪个生成模型（经网关访问集群内的 Qwen3-4B？）和哪个嵌入模型。整套栈里没有嵌入模型；没有它就没有向量检索。
8. **`external-api`**：用哪个 provider 和模型，以及是一台服务器还是两台。
9. **2026-11-28 已随 Substrate 的决定一起决定：kagent 的 PostgreSQL**。`full` profile 用的是 `kagent install` 部署在命名空间 `kagent` 里的开发数据库，与 Agent Substrate 共用，不用于生产（3.10a）。不再是待定事项。
10. **Qwen3 的 thinking 模式**：保留 `--reasoning-parser=qwen3` 并开启 thinking，还是为演示关闭 thinking。
11. **GPU 算力共享**：没有计划设 `gpucores` 限制，而现在卡上有四个 Pod，其中一个是扩散模型（风险 R16）。对实验 1 来说可以接受吗？
12. **kubeadm 回退方案固定的版本**：保留 v1.37.3（最新的补丁版本），还是与 K3s 的 v1.37.2 对齐。
13. **2026-11-28 已决定：`full` 安装 kagent 对 Agent Substrate 的 fork，版本 v1.0.0**（第 10 节，3.10a）。不再是待定事项。
14. **随之决定：`full` 用 `kagent install` 安装两者**（`hack/deploy-kagent.sh`，3.10a）。不再是待定事项。
15. **2026-11-28 已决定：Substrate 的节点代理只运行在控制节点上**（3.10a）。不再是待定事项。
16. **为了 tracer 把 vLLM-Omni 升到 v0.34.0**（变体 V3）：没有决定。见 [`observability-options.md`](observability-options.md) 第 10 节。*建议：不升，不能只为了链路追踪。*

两种部署方案和新演示带来的待定事项，列在它们出现的地方：[`deployment-options.md`](deployment-options.md) 第 10 节（图像提供方、`external-api` profile）和 [`demo.md`](demo.md) 第 8 节（公开入口、同意与隐私条款、演示应用；对第二版而言，还有那里的第 11 到 24 项：链路追踪后端、第三幕如何安排、Cloud 里的摄像头）。上面的第 3 项（从 MacBook 访问）现在只关系到操作者。第 7 项和第 10 项也影响演示。

## 10. 已记录的决定

| 日期 | 决定者 | 决定 |
| --- | --- | --- |
| 2026-11-27 | 负责人 | **两种部署方案**。(a) Local：运行在负责人的 Mac Mini 上，没有真实 GPU，作为低成本的入门方式。(b) Cloud：Vultr 加真实 GPU，即本文的设计。设计：[`deployment-options.md`](deployment-options.md)。 |
| 2026-11-27 | 负责人 | **主演示是现场的、互动的，不是聊天，也不是终端会话**。一位观众扫二维码，给会场拍照，说出或输入一条指令，编辑后的图片出现在大屏上。它取代五步的编码 agent 任务，成为有代表性的工作负载。设计：[`demo.md`](demo.md)。 |
| 2026-11-27 | 负责人 | **在 Local 里，图像编辑走外部 API，本地只运行一个小模型**。用哪个提供方仍未定。 |
| 2026-11-27 | 负责人 | **Cloud GPU 预算：选项 A**。一块 L40S 48 GB 承载两个各 11 GiB 的 LLM 副本、18 GiB 的图像编辑和 3 GiB 的语音：HAMi 配额共 43 GiB（第 6 节）。它取代两个副本各 20 GiB 的方案。这是纸面预算，没有测量过；尤其是 11 GiB 对 8192 token 的上下文可能太少（风险 R14）。其他选项（一个副本、更大的 GPU、图像编辑走外部 API、语音移出 GPU）仍然列为测量结果不符时的回退方案：[`deployment-options.md`](deployment-options.md) 第 7 节。 |
| 2026-11-27 | 负责人 | **Agent 循环：DeepSeek Harness，通过它的 SDK 嵌入，运行在集群里**。它取代了作为终端程序运行在开发者 MacBook 上的 harness；各层的表格里保留 Agent Harness 这一行（第 3.11 节，[`demo.md`](demo.md) 第 2 节）。已知的注意事项，作为风险 R18 到 R21 保持可见，要在真实硬件上检查：SDK 版本（`0.2.2rc2`）不是固定的 CLI 预发布版（`0.2.2-rc.1`）；PowerContext 插件只针对 CLI 验收过；启动时间和内存未知。记录这个决定时又加了第四条：SDK profile 自带的 shell 工具（R21）。把 kagent 放到必经路径上，以及在演示应用里写一个循环，仍然列为回退方案。 |
| 2026-11-27 | 负责人 | **11 GiB 配额下的 LLM 上下文长度：保留 `--max-model-len=8192`**。在真实硬件上测试，只有副本启动失败时才调低。依次调整的顺序仍按风险 R14，启动检查是真实验证的早期步骤（[`roadmap.md`](roadmap.md)，P0 推理路径）。在纸面上，能否放下并不确定（第 6 节）；这个决定是去弄清楚，而不是绕着它做计划。 |
| 2026-11-27 | 负责人 | **Harness 版本：统一到 SDK `deepseek-harness-sdk==0.2.2rc2`**，即请求路径上实际用到的版本，取代固定的 CLI 版本 `dsh-v0.2.2-rc.1`。随之接受，并作为明确的 Unknown 和风险保留：PowerContext 的插件只针对 CLI `0.2.2-rc.1` 验收过（`compatibility.md` G8、L17；风险 R19）。 |
| 2026-11-27 | 负责人 | **Kata Containers 不是必需的**。它是沙箱之下运行时的一个选项；如果有更轻的运行时在本地和云上都更容易部署，可以用它。Kubernetes 原生的沙箱和 OpenSandbox 都被点名为可以接受。这条记录的是方向，不是选择：运行时被做成可选择的（`kata`、`gvisor`、`runc`），当时默认仍是 `kata`。同一天被下面三个决定取代。 |
| 2026-11-27 | 负责人 | **默认沙箱运行时：gVisor，Local 和 Cloud 都是**。Kata Containers 作为可选项保留（`SANDBOX_RUNTIME=kata`），没有删除。因此 Local 默认使用已经装好的 OrbStack；只有选用 Kata 时才需要 Lima。作为未知项和风险保持可见：演示的图像处理代码能否在 gVisor 下运行 [M12, R22]；x86_64 云节点上的 gVisor，只是推断 [M11, R24]；沙箱刚创建之后需要的重试 [M8, R23]；OpenSandbox 的 egress sidecar 由 `NetworkPolicy` 替代 [M6, M7, R25]。 |
| 2026-11-27 | 负责人 | **沙箱管理器：保留 OpenSandbox**。如果 OpenSandbox 在 Kubernetes 1.37 上失败（风险 R2），`kubernetes-sigs/agent-sandbox` 是指定的第一回退方案，优先于降低 Kubernetes 版本。 |
| 2026-11-27 | 负责人 | **在实验 2（隔离）跑完之前，`cp-0` 保持裸金属**。默认运行时不再需要 KVM，但那个实验里 Kata 的一组需要。之后重新考虑：对 gVisor 来说普通实例就够了，也更便宜。 |
| 2026-11-27 | 负责人 | **缺口 G1：留在 Kubernetes 1.37**。OpenSandbox 1.2.1 声明的上限是 Kubernetes v1.34，llm-d v1.0.0 需要 1.35 或更新，所以没有一个版本同时落在两个范围之内。接受这个缺口；OpenSandbox 在 1.37 上的表现以后在真实硬件上验证，作为路线图 P0 阶段的一项早期检查。在那次测试运行之前，它保持 **Unknown** [A11]，virtual test 继续把这项范围检查报告为 SKIP。如果测试失败，回退方案是第 8 节的 R2。 |
| 2026-11-27 | 负责人 | **演示变成一场约 8 分钟的三幕现场演示**。第一幕，合影：主讲人让 agent 看一看会场；agent 调用舞台摄像头工具，取一帧画面；观众在手机上投票选主题；agent 编辑图片；大屏展示结果。第二幕，观众接管：原有的流程（扫码、上传、下指令、照片墙），并发让 GPU 共享、副本路由和沙箱创建变得可见。第三幕，护栏：全场一起点击，网关限流，看得见；一条把照片发到外部站点的指令在沙箱出口被拦下；打开一个请求的 trace，看每一跳的耗时。收尾用到记忆："让合影更有戏剧性" 从第一幕的图片接着做。原来的单一流程没有删除，它就是第二幕。设计：[`demo.md`](demo.md)。 |
| 2026-11-27 | 负责人 | **所有工具调用（MCP）都经过 Agentgateway**：舞台摄像头工具和沙箱工具。这了结了待定事项 4（第 9 节）。设计让第三个工具，即演示应用的 `edit_image`，也走同一条路，并请负责人确认（[`demo.md`](demo.md) 第 8 节第 11 项）。见第 3.5a 节和第 5 节。 |
| 2026-11-27 | 负责人 | **增加分布式链路追踪这个新组件，Local 方案可以把它关掉**，因为那里内存紧张。选定的后端：Jaeger，不用 OpenTelemetry Collector（3.4a；这个选择本身要由负责人确认，[`demo.md`](demo.md) 第 8 节第 13 项）。因此整套栈多了一个项目，"本实验环境写的代码只有演示应用" 这条原则变成 "两小段"：演示应用和摄像头工具。 |
| 2026-11-27 | 向负责人提出方案时写明的约束；本设计予以保留 | **三幕演示不增加什么**。不加视觉语言模型：L40S 的预算已经用了 48 GiB 中的 43 GiB，所以投票用手机按钮，摄像头只提供要编辑的图片。不加身份提供方：用一个静态密钥，加上 Agentgateway 本身提供的能力。不加云台摄像头、灯光或其他可操控的硬件。摄像头失败时，退回由主讲人上传一张手机照片，第一幕照样进行。设计保留这四条；没有发现任何反对它们的理由。有一个后果被记录为限制，而不是改变它们的理由：没有身份提供方，工具调用是按 agent 授权的，不是按任务（风险 R30）。 |
| 2026-11-27 | 负责人，在 pull request 4 上 | **Local 方案里的链路追踪默认关闭，需要时再打开**（`TRACING=on`）。设计原本建议默认开启；开启后 Mac Mini 的 16 GB 里只剩 0.25 GiB 空闲（[`deployment-options.md`](deployment-options.md) 第 3 节）。在 Cloud 的各 profile 里，链路追踪始终开启。 |
| 2026-11-27 | 负责人，在 pull request 4 上 | **链路追踪后端：Jaeger，已确认**。 |
| 2026-11-27 | 负责人，在 pull request 4 上 | **一个方向，还不是选择：为了更好的链路追踪和可观测性，可以替换原计划里的组件，也可以安装 agent-substrate**。"一层一个项目" 保持不变；在能改善端到端链路追踪和可观测性的地方，由哪个项目来承担某一层重新成为待定事项。各变体的对比在 [`observability-options.md`](observability-options.md)；在负责人做出选择之前，任何清单和各层表格里的任何一行都不改。 |
| 2026-11-27 | 负责人 | **可观测性变体 V1：不替换组件；链路追踪的缺口就地补上**。演示应用为每个任务创建 trace 上下文，并通过 harness 的静态请求头传下去，所以一个请求就是一条 trace；沙箱的 HTTP 出站流量经过 Agentgateway 的一个监听器，所以被拦下的出站请求是网关做出的决定，在指标里看得见，而不只是一次失败的工具结果。V2a（用 Agent Substrate 管沙箱和出口，保留 harness）作为次选记录在案，V2b 和 V3 作为评估过的选项（[`observability-options.md`](observability-options.md)）。两个机制在写进计划之前都在本地验证过（`compatibility.md` P 节）。由它带来、但不属于这个决定的后果：每个任务一个 harness 运行时，每个约 0.55 GiB（3.11，风险 R26）。见第 3.5b、3.11 和 5 节；[`demo.md`](demo.md) 第 10 节。 |
| 2026-11-27 | 负责人 | **Agent Substrate 安装在 `full` profile 里，因为 kagent 1.0.1 依赖它**。它在那里只是作为 kagent 的依赖；在每个 profile 里，演示路径上的沙箱管理器仍然是 OpenSandbox。Local 不受影响。设计固定的是 kagent 自己安装的东西，即它的 fork `kagent-dev/substrate` v1.0.0，带四个 chart，而不是这个决定所假设的上游 v1.0.1 加一个用 Go 构建的安装器；这个差别交回给负责人决定（第 9 节第 13 项）。见第 3.10a 节。 |
| 2026-11-27 | 负责人 | **没有决定：为了 tracer 把 vLLM-Omni 升到 v0.34.0**（变体 V3）。保持未定，附有建议（第 9 节第 16 项）。 |
| 2026-11-28 | 负责人 | **Local 方案一次只运行一个任务**。并发在 Cloud 方案里演示。由 local profile 的 ConfigMap `demo-limits` 强制，演示应用的队列读取它，virtual test 保证它是 1。Local 方案因此在第二幕和第三幕里展示不了什么：见 [`demo.md`](demo.md) 第 4 节。另见 [`deployment-options.md`](deployment-options.md) 第 3 节。 |
| 2026-11-28 | 负责人 | **`full` profile 里的 Agent Substrate 是 kagent 的 fork，`kagent-dev/substrate` v1.0.0**，即 kagent 1.0.1 安装的那个，而不是上游的 `agent-substrate/substrate` v1.0.1。随之保留的事实：fork 有 Helm chart，上游只有用 Go 构建的安装器；它与 kagent 共用的 PostgreSQL 是 kagent 的开发数据库，不用于生产。用 `kagent install` 安装（`hack/deploy-kagent.sh`）。见第 3.10a 节。 |
| 2026-11-28 | 负责人 | **Agent Substrate 的节点代理只运行在控制节点上，绝不在 GPU 节点上**。它的 chart 不提供节点选择器，所以在 `full` 里给 GPU 节点加污点（`nvidia.com/gpu=present:NoSchedule`），GPU 工作负载容忍这个污点。见第 3.10a 节；风险 R36。 |
| 2026-11-29 | 负责人 | **图像提供方的密钥暂时可以放在演示应用里**。这是对 "网关持有提供方的密钥；演示应用和沙箱都看不到它"（[`demo.md`](demo.md) 第 3 节）的一次有意的、临时的偏离，目的是在演示之前让真实的图像编辑跑起来。它适用于直接调用提供方自有 API 的后端（`zhipu`、`dashscope`、`ark`、`bfl`）；沙箱仍然永远看不到密钥，而图像调用此时**不是**网关的 span，不计入网关的指标，也不受网关策略约束。把它挪回去需要做什么，见 [`../apps/demo/README.md`](../apps/demo/README.md) 的 "密钥放在哪里"。提供方是阿里云百炼（往下第二行）。 |
| 2026-11-29 | 负责人 | **Local 演示的图像提供方：智谱（bigmodel.cn）。同一天被下一行取代**。它的图像模型只接受文本，所以不能编辑照片。图像这一步变成**重新想象**：智谱的一个视觉模型用文字描述会场照片，不识别任何人，`glm-image` 再根据这段描述和主题画一张新图。结果里的人不是照片里的人，每个屏幕和每份文档都这样写明；照片和结果并排展示。阿里云百炼和火山方舟能编辑照片本身，保留为可选择的替代方案；没有密钥时运行的是桩。没有发起过任何调用：当时还没有密钥。准备了一次单请求的验证，用来弄清图像端点到底接不接受输入图片；如果接受，优先用真实的编辑。见 [`../apps/demo/README.md`](../apps/demo/README.md) 的 "图像这一步"。 |
| 2026-11-29 | 负责人 | **Local 演示的图像提供方：阿里云百炼（Bailian），Qwen-Image-Edit，取代智谱**。它编辑的是照片本身，所以结果是真实的编辑，人还是原来的人。有密钥时运行的就是它；没有密钥时运行的是桩（同一天下面关于 Azure 的那一行之后不再如此：Azure 的设置齐全时运行 Azure，没有这些设置时或者 Azure 之后才是百炼）。智谱在纸面上试过后被搁置：它的图像 API 不接受输入图片，所以只能根据描述重新想象场景。它的后端和火山方舟的适配器仍可选择，但不是默认。密钥暂时放在应用里（往上第二行）。2026-11-29 经负责人许可，用他已有的百炼密钥和不含人物的图片（13 张图片）对照提供方核实过：地址、请求和应答都与读到的一致，提供方在 4 到 5 s 内应答，一个任务用时 24 到 39 s。带人物的照片还没有试过；那次彩排由负责人来做。见 [`../apps/demo/README.md`](../apps/demo/README.md) 的 "图像这一步"。 |
| 2026-11-29 | 负责人 | **一个舞台任务要在 10 秒以内完成，同时 agent 仍然自己规划，并经网关、在沙箱里、带链路追踪地调用它的工具**。改动之后测得：22 个任务用时 8.2 到 12.3 s，其中 16 个在 10 s 以内，此前是 24 到 39 s；目标多数时候达到，但不是每次。改了什么：任务的沙箱和 harness 运行时在任务之前就启动好，每个任务槽位各备一个，每个仍然只服务一个任务（运行时的 trace id 在它启动时选定，任务接手时沿用，所以 "每个任务一个运行时，带该任务自己的 traceparent" 仍然成立）；编辑与 agent 并行运行，最后一个沙箱步骤等它完成；图片在 agent 说完结束语之前就展示出来；模型服务根据上下文预测 token，并关掉了 Qwen3 的 thinking 块；图片按 0.4 兆像素请求。Local 仍然一次只运行一个任务；如果任务到来时没有备好的沙箱和运行时，要多花约 8 s。见 [`../apps/demo/README.md`](../apps/demo/README.md) 的 "一个任务有多快"。 |
| 2026-11-29 | 负责人 | **在每个主题里，人还是原来的人，变的是世界；不要封闭的宇航服**。月球主题把会场搬到月球上，每个人穿着自己的衣服，胳膊下夹着头盔：要求穿宇航服会让图像模型把人重画一遍，还会丢掉几个人。这条规则是应用加到每条提示词里的一句话，屏幕上会标明它是附加的。**负责人在 2026-11-29 接受了月球主题的这个写法**（自己的衣服，头盔夹在胳膊下，只有环境变化），并且知道这不是他最初描述的宇航服。只用手绘和合成的人物测试过；真实的人脸留给负责人的彩排。见 [`../apps/demo/README.md`](../apps/demo/README.md) 的 "人还是原来的人"。 |
| 2026-11-29 | 负责人 | **保留真正的 agent：只在真实的 agent 循环之内追求速度**。模型自己规划并选择工具调用，经网关，在沙箱里，带链路追踪；10 s 以内是目标，不是把任务写成脚本的理由。测量过一个混合方案（agent 只写提示词；测得快约 2 s）和一个脚本化的变体（没有 agent；快约 4.5 s），两者都不在代码里。见 [`../apps/demo/README.md`](../apps/demo/README.md) 的 "真正的 agent 的代价"。 |
| 2026-11-29 | 负责人 | **图像这一步改到 Azure，模型 gpt-image-2.5，用一个 Azure 账号**。在一个已有的 AI 资源上建一个 deployment（`gpt-image-2.5-flare`）；它的密钥暂时放在应用里，和百炼的一样。配置了 Azure 的设置时运行 Azure；百炼是第二提供方，没有 Azure 时使用，Azure 拒绝某张图片或失败时也使用。**代价：一个舞台任务用时 25 到 28 s，而不是 8 到 12 s**，因为从这台 Mac 调用时模型要 16 到 27 s 才应答，它的安全系统还拒绝了 19 张测试图片中的 4 张；它比百炼更能保住人物。用 Azure 时，前面那一行的 10 秒以内的目标达不到。见 [`../apps/demo/README.md`](../apps/demo/README.md) 的 "Azure"。 |
| 2026-11-29 | 负责人 | **演示本身使用 Azure，每个任务约 26 s；为此明知地放弃任务在 10 秒以内的目标**。这是他看着对比结果（Azure 25 到 28 s，百炼 8 到 12 s）做出的决定。**Azure 拒绝某张图片或失败时自动回退到百炼，这一点保持开启**。如果他改主意，整场演示用百炼仍然只需要一行（`AIL_IMAGE_BACKEND=dashscope`）。等待如实展示：一个时钟、各个步骤、图像模型用时的计数，以及一条在任务运行过程中逐步填满的 trace；试过 Azure 的中间图片，它们来得太晚，帮不上忙。见 [`runbook.md`](runbook.md) 的 "The eight minutes"。 |
| 2026-11-29 | 测量结果 | **`gpt-image-2.5-flare` 仍是图像模型；一个任务用时 20 到 26 s**。对比了同一个 Azure 资源上的另外六个图像模型：FLUX 系列快 5 到 7 s，但会丢人、把脸抹平，或者不执行主题；`gpt-image-2` 一样好，但并不更快。Azure 自己的处理要 12 到 15 s，不随尺寸或质量变化；任务开始时就打开连接，可以省下约 2 s 的网络时间；5 到 9 s 是 agent 在规划，这部分保留（已决定）。提示词现在会点明横幅，并要求保留每一排的每一个人。表格见 `apps/demo/README.md` 的 "Azure"。 |
| 2026-11-29 | 负责人 | **每次编辑同时发出三个相同的请求，采用最先返回的图片**。为现场演示而定：一个请求被拒绝或连接中断，不再让编辑失败，也不再把它交给百炼；只有三个都失败时百炼才接手。屏幕和 trace 都会写明发出了三个请求，以及每个请求的结果。在时间上大约值一秒；在空闲的 Mac 上，一个任务用时 17.5 到 21 s。`AIL_AZURE_RACE`（默认 3；设为 1 则只发一个）；deployment 的容量从每分钟 3 个请求提高到 9 个。见 `apps/demo/README.md` 的 "同时发三个请求"。 |
| 2026-11-30 | 负责人 | **删除舞台摄像头工具的配置**。这个工具在 2026-11-27 被设计为 agent 的第三个工具（[`demo.md`](demo.md) 第 3、6、11 节），在 2026-11-28 取消，当时一行代码都还没有写：会场照片从手机上传。在此之前，清单里一直保留着它的 MCP target、授权规则和为它准备的 Secret。现在它们已从每个 profile 里删除，local profile 自己的那份 MCP 清单也一并删除：一份清单，两个 target，agent 的两个工具 `sandbox_command_run` 和 `image_edit_image`。关于摄像头的设计文字保留，并标明没有构建。通过渲染和测试检查过（virtual test 的 `mcp-tools`），并在同一天在运行中的 Local 集群上验证过：`tools/list` 提供给 agent 的正是这两个工具，并且跑通了一个任务。第 3.5a 节。 |
| 2026-11-30 | 负责人，在当晚用真人照片彩排过现场演示之后 | **不做观众投票：主题由主持人选**。投票视图以及只为它存在的一切都从演示应用里移除：给手机用的页面、`/api/vote`、计票和平票规则、手机上报情况的计数器、大屏的几个视图和它们的切换、每台手机的会话，以及观众上传。[`demo.md`](demo.md) 里的第一幕仍然保留投票，那是 2026-11-27 的设计；它不再有实现。见 [`../apps/demo/README.md`](../apps/demo/README.md) 的 "谁可以做什么"。 |
| 2026-11-30 | 负责人 | **流程里不用手机：所有操作都在主持人的 MacBook 上、在一个浏览器页面里完成，这个页面同时投在大屏上**。照片就在这个页面里用浏览器的摄像头拍：页面让他选择摄像头（在 Mac 上，他的 iPhone 会作为一个摄像头出现，即连续互通相机），显示实时画面，定格一张照片，并随任务一起上传。没有摄像头时退而使用文件（拖到页面上，或者从对话框里选）。浏览器只在 HTTPS（演示时由 `tailscale serve` 提供）或 `http://127.0.0.1`（Mac Mini 本机）上把摄像头交给页面；在其他地方，页面会说明这一点并改用文件。上传上限和沙箱里的规范化不变，照片的私密程度和以前一样，甚至更高：图片和状态现在也需要主持人 token。目前只用假摄像头构建和试过；iPhone 要由负责人来试（[`runbook.md`](runbook.md) 的 "The camera"）。 |
| 2026-11-30 | 负责人 | **界面要认真设计：一个干净的主持人控制台，在投影上从会场后排也能看清**。大字号、高对比度、深色主题，在 1920x1080 和 1366x768 下是同一幅画面；每个控件都有悬停、按下、选中、忙碌和禁用的反馈；一个任务不可能被启动两次。由应用提供的普通 HTML、CSS 和 JavaScript：没有构建步骤，没有框架，不从别处加载任何东西，台上不需要互联网。少量快捷键，写在按钮上。见 [`../apps/demo/README.md`](../apps/demo/README.md) 的 "页面"。 |
| 2026-11-30 | 负责人 | **任务运行期间，观众必须看得到后端在做什么**。页面的中心是一条流水线，显示真实发生的各个步骤（上传照片、网关、agent 的一轮、经网关的工具调用、沙箱里的步骤、带竞速请求的图像模型、结果），每一步点亮时带着它的组件、几个直白的词和用时，由应用报告的内容驱动，而不是动画；原图和结果并排；还有时钟。如实的说明继续用大白话写出来：三个相同的请求竞速以及谁赢了、一次拒绝、退到第二提供方、由应用代替 agent 执行的步骤。没有发生的步骤不会显示成已完成。 |
| 2026-11-30 | 负责人 | **trace 改成一条普通技术观众也看得懂的时间线，放在同一个页面上，任务运行期间实时更新**。每一跳一行，带组件和一句直白的标签，各条共用一条时间轴，最慢的一跳有标记，嵌套的调用缩进，被限流和被拒绝的请求有标记。数据来自真实的 trace（Jaeger）；和以前一样，没有 trace 时退回应用自己的计时并加以标明。它取代原来的 trace 视图。 |
| 2026-11-30 | 负责人 | **第三幕放在同一个页面上，是两个控件：发一次突发、运行出站演练，结果就显示在原地**：通过与被拒绝的数量、网关的拒绝信息，以及演练在时间线里的那一行。 |
| 2026-11-30 | 由这次改动保持；负责人可以否决 | **没有变的东西，以及公开监听器现在还有什么用**。agent 循环是真的，工具调用经过网关，每个任务一个沙箱，主持人 token，网关的限流，上传上限，链路追踪可开可关：这些都没有动。网关的 `public` 监听器保持原样：它是从集群外进来的唯一入口，页面和它的上传都经过它，第三幕展示的就是它的限流；没有观众之后，它的名字说的比实际多了。在应用内部，原来分成对观众开放的一侧和主持人的一侧，而开放的一侧已经什么都不剩，所以做了简化，方式是收紧而不是放开：页面、它的状态、图片和 WebSocket 现在也需要 token，不带 token 只有三条路径有应答（`/healthz`，以及第三幕的两条计数路由）。随之移除的还有已经没有用户的 `AIL_AUDIENCE_UPLOADS` 和每个会话的任务数上限（`demo-limits` ConfigMap 里的 `max_jobs_per_session`），它们属于第二幕而不是投票。如果以后实现第二幕，它们会跟着回来。 |
| 2026-12-01 | 负责人 | **页面有英文和中文两个版本，可在页面上切换，默认英文；两张图片保持现在的大小（按 `F` 放大）；演示正好有三个主题：登上月球（排第一，页面打开时已选好）、羊毛毡（可爱的针毡场景，要有暖意，因为演讲在冬天）和卡通**。两个早先的主题已移除，其中一个是因为另一位讲者已经在同一个台上演示过；用它们测得的记录保留，但不写名字。每个主题的指令都写明：每个人都留下，位置和顺序不变，衣服颜色、头发和眼镜不变。见 [`../apps/demo/README.md`](../apps/demo/README.md) 的 "页面"。 |
