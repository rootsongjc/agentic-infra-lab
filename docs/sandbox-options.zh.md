---
title: 沙箱选型：沙箱之下的运行时，以及沙箱管理器
source_hash: 9b58ecfaba380552
---

状态：**对比，并且已经决定**。负责人在 2026-11-27 表示 Kata Containers 不是必选，读过这份对比之后，当天做了决定（[`design.md`](design.md) 第 10 节）：

1. **gVisor 是默认的沙箱运行时，Local 和 Cloud 都是**。Kata 保留为可选项（`SANDBOX_RUNTIME=kata`）。
2. **OpenSandbox 仍是沙箱管理器**。如果 OpenSandbox 在 Kubernetes 1.37 上失败，`kubernetes-sigs/agent-sandbox` 是指定的第一后备。
3. **`cp-0` 在实验 2 跑完之前保持裸金属**，之后再重新考虑。

下面的对比保留下来，作为这些决定的依据。其中没有任何内容是在云上目标环境里测得的。

方括号里的 ID，如 [M5]，指向 [`compatibility.md`](compatibility.md) 里的行。"Local probe" 的行于 2026-11-27 在负责人的 Mac Mini 上执行过一次，在一台事后已删除的一次性 OrbStack 虚拟机里。在一台 arm64 机器上跑一次，是可行性的证据，不是验证，其中的耗时也不是基准测试结果。

这里有**两个独立的问题**，分属两层：

| | 问题 | 层 | 现状 |
| --- | --- | --- | --- |
| (a) | 靠什么把沙箱 Pod 和节点隔离开？ | 沙箱之下的容器运行时 | 默认 gVisor；Kata 为可选项（此前：只有 Kata） |
| (b) | 靠什么创建沙箱、在里面运行命令、删除沙箱？ | 沙箱管理 | OpenSandbox |

两者互不相关：任何一个管理器都可以使用任何一种运行时，因为运行时是通过 Pod 上的 Kubernetes `RuntimeClass` 选择的。

自三幕演示（2026-11-27）起，两者前面多了第三样东西，它对两者都没有改变：agent 经 Agentgateway 访问管理器的 MCP server，由 Agentgateway 决定 agent 可以调用其中的哪些工具（[`demo.md`](demo.md) 第 3 节）。自负责人 2026-11-27 决定采用可观测性方案 V1 起，沙箱的 HTTP 出站经过同一个网关的一个监听器，由它拒绝；下文的 `NetworkPolicy` 开了一个口子，通向这个监听器；其余的一切仍由策略封闭（[`demo.md`](demo.md) 第 10 节）[P10 到 P15]。本文下面说到出口由 `NetworkPolicy` 封闭的地方，都要连同这个口子一起理解。

![agent 的工具调用经 Agentgateway 和 OpenSandbox 到达沙箱 Pod；Pod 可以使用的三种运行时：runc、gVisor（默认）和 Kata Containers（可选）；以及沙箱的两条出站路径](assets/diagrams/sandbox-runtimes.svg)

*一张图里的两层：管理器（上排）、沙箱之下的运行时（中间），以及出站路径，它在三种运行时下都一样。（图中文字为英文。）*

## 1. (a) 沙箱之下的运行时

沙箱里运行的是什么：agent 写的图像处理代码，处理的是观众上传的照片。代码和文件都来自外部。

| | **runc** | **gVisor**（`runsc`） | **Kata Containers**（QEMU） |
| --- | --- | --- | --- |
| 靠什么隔离 | 命名空间和 cgroup；共用节点的内核 | 每个沙箱一个用户态内核，应答工作负载的系统调用；工作负载不直接调用节点的内核 | 每个沙箱一台虚拟机，有自己的 Linux 内核，运行在 KVM 之下 |
| OpenSandbox 1.2.1 | 默认：不配 `[secure_runtime]` | 支持，并有文档：`type = "gvisor"` [M1] | 支持，并有文档：`type = "kata"` [M1]（还有 `firecracker`，没有看过） |
| OpenSandbox 文档里写明的限制 | 无 | **每个沙箱的 egress sidecar 不能用**；带网络策略的请求会被拒绝 [M6]。并非每个系统调用都已实现 | 需要硬件虚拟化 |
| 在 K3s 上安装 | 什么都不用装 | 没有 chart。节点上要有三样东西：发布包里的二进制（`runsc`、containerd shim，以及它们旁边的 `gvisor-bin` 目录）、一份 containerd 的 drop-in 配置，以及一个 `RuntimeClass`。K3s 不会自己注册 `runsc` [M3, M9] | Helm chart `kata-deploy` 4.4.0；节点上需要 KVM |
| Apple Silicon 上的本地虚拟机 | 哪里都能跑 | **在 OrbStack 里就能跑，不需要嵌套虚拟化** [M3] | 需要嵌套虚拟化：只有 Lima 可以，并且要两处覆盖配置 [K4, K7, K8] |
| 云上节点 | 任意 | 任意 Linux 节点；不需要 KVM，所以**不要求裸金属服务器** [M11] | 裸金属，因为要 KVM [E1, E2] |
| 冷启动，从创建 Pod 到 Ready | 1.1 s（OrbStack），0.6 s（Lima）[M4, K9] | **约 1 s**：0.9、0.9、1.1 s [M4] | Mac 上嵌套虚拟化之下**约 20 s** [K9]；裸金属上没有测过，上游自己给的数字是约 0.5 s 的额外开销 [M2] |
| OpenSandbox 创建调用到运行中 | 没有测 | 镜像已在节点上时 2.0 到 2.2 s [M5] | 没有单独测 |
| 工作负载之外每个沙箱的内存 | 无 | 观察到约 60 MiB [M4] | 观察到 QEMU 进程 0.36 GiB；RuntimeClass 声明的 overhead 为 320 Mi [K21] |
| 面对源自观众输入的代码时的强度 | **弱**。从容器里够得着的内核漏洞，就等于节点被攻破 | **强，但不是虚拟机**。工作负载只能通过 gVisor 自己那一小组宿主机系统调用接触节点的内核 [M21] | **三者中最强**。有硬件虚拟化的边界；在 Local 里，这个边界是桌面操作系统上的嵌套虚拟化，不作为安全边界来声明（`deployment-options.md` 第 4 节） |
| 维护 | K3s 的一部分 | Google 的开源项目，每周发布；二进制要由我们自己放到每个节点上并更新，和 NVIDIA toolkit 一样 | CNCF 托管的项目，有 chart；要保持客户机内核和镜像是新的；出故障时牵涉的部件更多（见 [K7]） |
| 本仓库里的证据 | 各次验证里的基线 | 验证：K3s v1.37.2，OpenSandbox 的创建、命令、删除；出口由 `NetworkPolicy` 拦截 [M3 到 M8] | 验证：同样的流程，在 Lima 下 [K6 到 K10] |

没有比较的：经 Kata 使用的 Firecracker（同样需要 KVM），以及 OpenSandbox 文档里没有的任何东西。

### gVisor 验证里发现的事

- **发布包里的 `gvisor-bin` 目录是必需的**，要放在 `runsc` 旁边。只装了 `runsc` 和 shim 时，Pod 会失败，报 `sidecar "gvisor_sentry" not usable` [M3]。OpenSandbox 的指南只提到那两个二进制。
- **出口必须用别的办法封闭**。OpenSandbox 在 gVisor 下拒绝网络策略 [M6]。在验证里，沙箱命名空间里一条普通的 Kubernetes `NetworkPolicy` 就够了，由 K3s 内置的控制器执行：有它时，沙箱里发往互联网的请求失败；没有它时，同样的请求成功；经 OpenSandbox server 的命令始终可用 [M7]。这条策略现在是每个 profile 的一部分，并且不依赖运行时（[`sandbox-network-policy.yaml`](../components/opensandbox/manifests/sandbox-network-policy.yaml)）。
- **刚到 "running" 就立刻发出的命令可能失败**，报 `BACKEND_CONNECTION_FAILED`；过几秒就正常了 [M8]。演示应用必须重试。就目前所知，这不是 gVisor 特有的。

### 关于 gVisor，这里还不知道的

- 演示的图像处理代码（图像库以及它们的原生代码）能否在 gVisor 的系统调用覆盖范围内运行 [M12]。只运行过 `uname` 和 `curl`。
- 云上目标环境里的一切：x86_64、Ubuntu 24.04、裸金属或虚拟机 [M11]。
- 带负载时或长时间运行时的表现。

### (a) 的结论

**按建议决定：两种方案都以 gVisor 为默认运行时；Kata 为可选项；runc 只作为实验 2 的基线**。理由，用负责人的话说就是 "更轻，在本地和云上都更容易部署"：

- 它是唯一既有隔离、又到处都能装的选择：Mac 上已经装好的 OrbStack 里可以，任何云上节点也可以。
- 它去掉了 Local 演示里最大的一项时延：约 20 s 的沙箱启动变成约 2 s，所以不再需要预热池。
- 它是 OpenSandbox 支持并有文档的运行时之一。
- 这样 Local 和 Cloud 运行的是同一种运行时，而 Kata 没法老实地做到这一点。

代价是：在节点上手工安装，而不是用 chart；egress sidecar 换成了 `NetworkPolicy`；隔离靠的是用户态内核，不是虚拟机；演示代码的兼容性还没有验证。

没有建议把 runc 作为默认：它最省事，但它把节点的内核交给了源自观众输入的代码。

## 2. (b) 沙箱管理器

"Kubernetes 原生的沙箱" 指的是 [`kubernetes-sigs/agent-sandbox`](https://github.com/kubernetes-sigs/agent-sandbox)：一个 Kubernetes SIG 项目（Apache-2.0），增加了 `Sandbox` 自定义资源和一个控制器 [M13]。OpenSandbox 是阿里巴巴的开源项目，也是本实验环境现在用的。

| | **OpenSandbox** 1.2.1（现用） | **agent-sandbox** v1.0.12 |
| --- | --- | --- |
| 发布状态 | 已发布；server、SDK、MCP server、chart 和镜像统一版本号 [F1] | 已发布：v1.0.12 发布于 2026-11-20，大约每周一个版本。API 组是 `agents.x-k8s.io/v1beta1`：仍是实验性（`x-k8s.io`）组里的 beta API [M13] |
| Kubernetes 1.37 | **在它声明的范围之外**（最高 v1.34）：即已接受的缺口 G1 [A11]。在两次本地验证里，它在 1.37.2 上能工作 [K10, M5] | **没有声明上限**。要求 1.25 或更高；针对 `client-go` v0.37.1 构建，即 1.37 的 API [M14]。在验证里跑在了 K3s v1.37.2 上 [M15]。**它绕开了 G1** |
| 如何创建沙箱 | 生命周期 server 上的 HTTP API（`POST /v1/sandboxes`），带 API 密钥 | 一个 Kubernetes 对象：`Sandbox`，或者用扩展里的 `SandboxTemplate`、`SandboxClaim`、`SandboxWarmPool`。没有自己的 server；访问控制靠 Kubernetes RBAC [M17] |
| 运行命令、传文件 | 内置：server 把 `execd` 注入每个沙箱，并代理到它；任何镜像都可以 | 不内置：SDK 和一个运行时 server 通信，而**沙箱镜像里必须带着它**，可以直连，也可以经一个单独的 `sandbox-router` Deployment [M17] |
| SDK | Python 等，`opensandbox==1.2.1` [F1] | Python（PyPI 上的 `k8s-agent-sandbox` 1.0.12）、Go、TypeScript [M17] |
| MCP server | `opensandbox-mcp==1.2.1`，设计里用的就是它 [F4] | 仓库里有一个（`clients/integrations/mcp-server`）：从预热池创建、运行命令、上传、下载、列出、删除 [M17] |
| 运行时的选择 | 每个 server 一种运行时，写在它的配置文件里 [M1] | 每个沙箱可选：Pod 模板里的 `runtimeClassName`。验证里一个 gVisor 沙箱 1.6 s 就 Ready 了 [M15] |
| 预热池 | 本实验环境启用的部分里没有 | 扩展里的 `SandboxWarmPool` [M17] |
| arm64 镜像 | 有 [K18] | 有：controller 和 router 的 v1.0.12 都发布了 arm64 和 amd64 版本。router 自带的部署清单引用了一个不存在的 `latest` tag [M16] |
| 能否与 DeepSeek Harness 配合 | 对 CLI 是推断 [F5]；经 SDK 没有试过 | 未知 [M18] |
| 本实验环境已经写好并验证过的 | values、命名空间、创建/命令/删除、两种运行时 | 一次验证里的一个 `Sandbox` 对象 |

### (b) 的结论

**按建议决定：保留 OpenSandbox**。演示需要的东西，它开箱即有的更多：生命周期 API、在任意镜像里执行命令、配套的 MCP server。本实验环境的设计、values 和两次验证都建立在它之上，而且两次验证里它都跑在了 Kubernetes 1.37 上。

agent-sandbox 在其中两条标准上更强：它没有 Kubernetes 版本缺口，并且它是 Kubernetes SIG 自己的 API。但它会让本实验环境付出这些代价：一个内含运行时 server 的沙箱镜像、router，以及重写设计里的执行路径。**如果 OpenSandbox 在 1.37 上的真实检查在云上集群失败（风险 R2），agent-sandbox 就是第一后备**，这是负责人的决定，优先于降低 Kubernetes 版本。

## 3. 仓库现在的安排

运行时是一个**可插拔、带默认值的选项**，不是固定的一层。没有删掉任何东西：Kata 的 values、它的 Local 覆盖配置和它的监控都还在。

- 每个 profile 都列出 `sandbox_runtimes: [gvisor, kata, runc]`。第一个是默认值：**gVisor**。`make <target> SANDBOX_RUNTIME=kata` 选择可选项。
- 属于某一种运行时的步骤带有 `runtime: [...]`：`kata` 步骤（`kata-deploy` chart）和 `gvisor` 步骤（它的 `RuntimeClass`）。runc 不需要任何步骤。
- OpenSandbox 的运行时来自叠加在共用 values 之上的三个小文件之一：[`runtime-kata.yaml`](../components/opensandbox/runtime-kata.yaml)、[`runtime-gvisor.yaml`](../components/opensandbox/runtime-gvisor.yaml)、[`runtime-runc.yaml`](../components/opensandbox/runtime-runc.yaml)。
- gVisor 在节点一侧的内容在 [`components/gvisor/`](../components/gvisor/)：节点上要放什么、containerd 的 drop-in 配置、`RuntimeClass`。
- 在 Local 里，默认路线是一台 OrbStack 虚拟机；选用 Kata 时需要 Lima 虚拟机（[`deployment-options.md`](deployment-options.md) 第 3 节）。
- `make virtual-test` 对每个 profile 按每种运行时各渲染一次（12 个变体），并检查：OpenSandbox 的配置写的是所选的运行时；它引用的 `RuntimeClass` 由更早的步骤创建；三个运行时文件除此之外没有任何差别 [M20]。它检查不了节点上有没有 `runsc`。

## 4. 已经决定的，以及仍然未定的

| # | 问题 | 决定（负责人，2026-11-27） | 带来的变化 |
| --- | --- | --- | --- |
| 1 | 默认的沙箱运行时 | **gVisor**，两种方案都是 | Local 运行在 OrbStack 里，不需要 Lima，也不需要 Kata 的覆盖配置；沙箱启动约 2 s，而不是约 20 s，预热池也不要了；Local 的内存预算少了约 0.9 GiB 的 request。在 Cloud 里，默认路径不需要 KVM，节点准备多了一步 gVisor 安装。演示里的说法是 "由用户态内核隔离"，而不是 "虚拟机隔离" |
| 2 | Kata | **保留为可选项**，不删除 | 实验 2 仍然有它的虚拟机一组；只要有 KVM，谁都可以选它 |
| 3 | `cp-0` | **在实验 2 跑完之前保持裸金属；之后重新考虑** | Kata 这一组仍有一个能运行它的节点。对 gVisor 来说，普通实例就够了，也更便宜；这正是之后要回头看的问题 |
| 4 | 沙箱管理器 | **OpenSandbox**；agent-sandbox 是指定的第一后备 | 现在没有变化。G1 在云上集群测试之前仍是已接受的缺口；如果测试失败，执行路径就在 agent-sandbox 上重做 |

本文里已经没有未定的决定。仍然**未知**、并作为风险记在 `design.md` 里的有：

| 未知项 | 行 | 风险 | 由什么给出答案 |
| --- | --- | --- | --- |
| 演示的图像处理代码能否在 gVisor 下运行 | M12 | R22 | 在 gVisor 沙箱里运行演示的两个沙箱脚本；在 Local 里就能做 |
| x86_64 云上节点上的 gVisor：只是从 arm64 的验证推断而来 | M11, M19 | R24 | 在 `cp-0` 上尽早做的 OpenSandbox 检查（`roadmap.md`） |
| 沙箱刚创建就发出的命令可能失败，所以客户端必须重试 | M8 | R23 | 演示应用；然后是带负载的运行 |
| 沙箱出口依靠 `NetworkPolicy`，因为 OpenSandbox 的 egress sidecar 在 gVisor 下不能用 | M6, M7 | R25 | `make verify` 里的出站测试，每次部署后都做 |
| 经 OrbStack 从 Agentgateway 到 Mac 上的模型，以及 OrbStack 在内存上限时的表现 | M23 | - | 在 OrbStack 里把 `local` profile 拉起来 |
