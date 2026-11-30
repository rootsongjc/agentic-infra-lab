---
title: 运行 Local 方案
source_hash: 12c37cc0bcaf015a
---

本页说明如何在装有 OrbStack 的 Mac 上把 Local 方案拉起来和拆掉，各个目标做了什么，以及实际运行时观察到了什么。设计和内存预算在 [`deployment-options.md`](deployment-options.md)；本页是操作手册。

![各部分运行在哪里：Local 是一台 Mac Mini，上面有 llama.cpp 和 OrbStack 虚拟机里的一个 K3s 节点；Cloud 是同一 VPC 中的两台 Vultr 服务器](assets/diagrams/topology-zh.svg)

*左半边是下面这些目标拉起来的东西：模型服务是 Mac 上的一个进程，其余都在 OrbStack 虚拟机里的一个 K3s 节点上，图像由外部服务商编辑。右半边是 Cloud 的设计，用于对照。*

## 命令

```sh
make provision PROFILE=local   # create the OrbStack machine `ail-local`
make bootstrap PROFILE=local   # K3s and gVisor in it, CRDs, the model server on the Mac
make deploy    PROFILE=local   # the deploy steps of profiles/local/profile.yaml
make verify    PROFILE=local   # one line per layer; non-zero exit on any failure
make destroy   PROFILE=local   # stop the model server, delete the machine
```

在 `deploy` 和 `verify` 上加 `TRACING=on`，会装上 Jaeger 和网关的追踪策略；这里默认关闭。每个目标都是幂等的。`SANDBOX_RUNTIME=kata` 会被拒绝：它需要 Lima 虚拟机，而这部分没有自动化。

Mac 上需要：OrbStack、`helm`、带 PyYAML 的 `python3`、`curl`。不会往系统里安装任何东西。`kubectl`、K3s、gVisor、llama.cpp 和模型文件都下载到 `.out/`（已被 git 忽略），版本和校验和以 [`versions.yaml`](../versions.yaml) 里固定的为准；校验和不一致，目标就会停下。kubeconfig 在 `.out/local/kubeconfig`。

## 每个目标做什么

| 目标 | 做什么 |
| --- | --- |
| `provision` | `orb create ubuntu:noble ail-local`。仅此而已 |
| `bootstrap` | 在虚拟机里：K3s 二进制和它的安装脚本，都校验过校验和；`runsc`、containerd shim 和 `gvisor-bin`；containerd 的 drop-in 配置；启动 K3s，关闭 Traefik、ServiceLB 和它自带的 Gateway API CRD，并打上 profile 规定的节点标签。然后执行 profile 的 bootstrap 步骤（命名空间、CRD、gVisor 的 `RuntimeClass`），并在 Mac 上启动带 Qwen3-4B 的 `llama-server`，监听 `127.0.0.1:8080`，一个 slot |
| `deploy` | 按顺序执行 profile 的 deploy 步骤：chart 用 `helm upgrade --install --wait`，清单用 server-side apply。仓库有意不保存的那些 Secret 在这里创建，值是随机的，只创建一次，并且从不打印 |
| `verify` | 下表中的各项检查 |
| `destroy` | 停掉 `llama-server`，删除虚拟机和 kubeconfig。下载的文件留在 `.out/local/cache`（`AIL_PURGE=1` 会一并删除） |

K3s 启动时不带 `HTTP_PROXY`/`HTTPS_PROXY`：带上它就起不来（`compatibility.md`，N53）。如果 OrbStack 给虚拟机配了代理，只有 containerd 会用它来拉镜像。

## 可选设置

可以写在环境变量里，也可以写在仓库根目录的 `.env.local` 里（已被 git 忽略）；完整列表见[`profiles/local/env.example`](../profiles/local/env.example)。默认情况下一个都不需要。比较重要的几个：

- **`AIL_REGISTRIES_YAML`**：一份 K3s 的 `registries.yaml`，里面配置 pull-through 缓存或镜像站，在 K3s 启动前装好；其中的主机不再走代理。默认关闭。本仓库任何地方都没有提交镜像站地址。
- **`AIL_MODEL_URL`**：从别的地方下载模型文件。无论从哪里下载，都会校验固定的 SHA-256。
- **`AIL_SKIP_STEPS`**：要跳过的步骤，给内存紧张的机器用。
- **`IMAGE_API_KEY`**：图像服务商的密钥。不设的话，Secret 里放的是占位值，不会有任何东西去调用付费 API。

## `make verify` 检查什么

| 检查项 | 通过条件 |
| --- | --- |
| node | Ready，并且 kubelet 是固定版本的 K3s |
| pods | 每个 Pod 都在运行且就绪 |
| gateways | `inference-gateway` 和 `sim-gateway` 的状态是 Programmed |
| model through gateway | 发给集群内 Agentgateway 的一次 `qwen3-4b` chat completion，由 Mac 上的 `llama-server` 应答 |
| mcp endpoint auth | 不带密钥访问 `/mcp`，返回 401 |
| sandbox | OpenSandbox 创建的沙箱与所选运行时一致：用 gVisor 时，它的内核是 gVisor 的，Pod 的 `RuntimeClass` 是 `gvisor`；用 `SANDBOX_RUNTIME=runc` 时，没有 `RuntimeClass`，内核是节点的内核（只在 gVisor 下运行过一次） |
| egress: proxy reachable | 从这个沙箱经代理访问 `http://egress-check.invalid/`：网关返回 200 |
| egress: refused by gateway | 经代理访问任何其他主机：网关返回 403 |
| egress: no way around | 绕过代理的请求会失败（`NetworkPolicy`） |
| egress refusals counted | 网关的 `agentgateway_requests_total` 里，拒绝路由有一条状态为 403 的样本 |
| simulated routing | `sim-gateway` 经 llm-d EPP 应答。后端是模拟的，不是真的推理 |
| tracing | `TRACING=on` 时：Jaeger 里有来自 `agentgateway` 的 span。否则 SKIP |
| powercontext | 未部署期间为 SKIP（见下文） |

三项出口（egress）检查，就是 [`demo.md`](demo.md) 第 10 节要求 `make verify` 运行的那三项。无法适用的检查会报 SKIP 并说明原因，绝不会报 PASS。

## 演示应用

`make deploy` 用 Mac 上的 Docker 引擎从 [`apps/demo`](../apps/demo/) 构建镜像，导入虚拟机的 containerd，再用这个镜像部署演示应用和 OpenSandbox MCP server。不会推送到任何镜像仓库。一个任务做了什么，见 [`apps/demo/README.md`](../apps/demo/README.md)。

想在 Mac 本机上试一下，把网关的公开监听器转发到 localhost：

```sh
export KUBECONFIG=.out/local/kubeconfig
kubectl -n inference port-forward svc/inference-gateway 18088:8080
kubectl -n demo get secret demo-app -o jsonpath='{.data.presenter-token}' | base64 -d
# big screen:        http://127.0.0.1:18088/screen?token=<token>
# presenter's phone: http://127.0.0.1:18088/?token=<token>
```

`make demo PROFILE=local` 先做一次健康检查，再做同样的事，并打印这些 URL。它不会触及 Mac 之外的任何东西：这里没有任何步骤会设置公开入口。从别处主持演示的做法在 `runbook.md` 里。

`make verify` 还会用一张生成的测试卡跑一个舞台任务，并报告结果，包括图像后端是不是桩。

## 还没有的部分

- **图像这一步是桩**，直到 `.env.local` 里有了凭证。配了 Azure 的三项设置，用的就是 Azure 的`gpt-image-2.5-flare`（2026-11-29 起的服务商）；只有百炼的密钥时，用的是阿里云百炼。两者都是对照片本身做编辑（[`apps/demo/README.md`](../apps/demo/README.md)，"The image step"）。两者都在 2026-11-29 用手绘和合成的人像跑过；真人照片还没有试过。使用服务商时，密钥放在应用里，这是对设计的一处有意的、临时的偏离（[`design.md`](design.md) 第 10 节）。
- **PowerContext 被跳过**。它没有公开发布的镜像，在 arm64 上构建也没有试过。`make deploy` 会略过这一步并说明，除非节点的 containerd 里已经有 `powercontext-server:1.6.0-seekdb` 这个镜像。所以没有记忆，也没有后续任务。
- **摄像头工具不存在**。会场照片从手机上传。网关的 `camera` 工具目标原先没有后端、被跳过，已在 2026-11-30 从清单里删除；用新清单时，当天在运行中的集群上调用 `tools/list`，提供给 agent 的正是它的两个工具。
- **没有从 Mac 之外进入的入口**，也没有经这样的入口运行过任何东西。
- `make benchmark` 仍然是桩。

## 观察记录

环境：负责人的 Mac Mini（Apple M4，16 GB，macOS 27.2，OrbStack 2.2.5），2026-11-28，`TRACING=on`，镜像由本地的 pull-through 缓存提供。这台 Mac 当时还在做别的事，全程有 26 GB 的 swap 在用，所以这些不是干净的测量值。

用 `make` 完整走一遍，从一台已有的虚拟机到一套验证通过的栈，然后再跑三次 `verify`：

| 阶段 | 耗时 | 说明 |
| --- | --- | --- |
| `destroy` | 22 s | |
| `provision` | 154 s | 第一次是 96 s |
| `bootstrap` | 34 s | 下载内容已有缓存。第一次是 111 s，另加 139 s 下载 2.5 GB 的模型文件 |
| `deploy` | 459 s | 其中 383 s 是监控 chart；其余合计 76 s |
| `verify` | 10 到 11 s | 三次里有两次通过，12 项检查加一项 SKIP（PowerContext）。有一次因连接错误有一项检查失败，之后没有复现；那个辅助函数现在会重试一次。创建沙箱 5 到 6 s；节点忙或正在拉镜像时 24 到 50 s |

内存，在栈空闲、链路追踪开启时读了一次：

| 项目 | 数值 |
| --- | --- |
| 所有 Pod 的内存 request | 1884 Mi |
| 所有 Pod 的内存用量（`kubectl top`） | 1303 Mi |
| `k3s-server` 常驻内存 | 1.1 GiB |
| `llama-server` 常驻内存，刚加载完模型时 | 1.9 GiB。几分钟后空闲时，macOS 几乎把它全部换出。空闲 12 分钟后，它的第一次应答很慢（读 100 个 token 用了 4 s，而不是 0.3 s）；现在只要有沙箱和运行时备好在等下一个任务，演示应用就每 40 s 把任务要走的路径走一遍，其中包括让等待中的运行时跑一轮很短的模型对话（[`apps/demo/ail_demo/worker.py`](../apps/demo/ail_demo/worker.py) 里的 `KEEP_WARM_EVERY`；这样的定时器只有这一个，模型服务没有别的保持唤醒机制） |
| macOS 看到的 OrbStack | 9.2 到 10 GiB，即它的上限。这里面包括这台 Mac 上的其他容器和页缓存，所以不是这套栈自己的数字 |

模型经 Agentgateway 返回一个六 token 的应答，用了 0.6 到 4.6 s；慢的那个数字是模型被换出后的第一次调用。

所用的 registries.yaml 指向四个本地 pull-through 缓存。运行结束后，每个缓存里都能列出 K3s 拉过的镜像仓库（docker.io 12 个，ghcr.io 4 个，registry.k8s.io 2 个，quay.io 5 个）。两个 `cr.agentgateway.dev` 的镜像没有缓存，是经代理拉下来的。

出过的问题，以及做了什么改动：

- **Prometheus 一直没有抓取网关的代理 Pod**。Agentgateway chart 的 `PodMonitor` 只在它的 release 命名空间里找，而代理运行在 `inference`，所以大屏需要的请求计数器在 Prometheus 里并不存在。改一个值就修好了：[`components/agentgateway/values.yaml`](../components/agentgateway/values.yaml) 里的`monitoring.proxy.namespaceSelector`；它对每个 profile 都生效。改完后两个代理都被抓取到了。

- **K3s 重启了一次，八个 Pod 重启**。这发生在第一次运行时：拉镜像、加载模型和第一个沙箱叠在一起，而这台 Mac 本来就已经大量使用 swap（虚拟机里的 load average 是 25；Mac 的 swap 用量从 26.5 GB 涨到 29.8 GB）。大约五分钟后它自己恢复了，之后 `verify` 通过。没有为此做任何改动。这正是 `deployment-options.md` 里 "需要专用机器" 那条提醒所预料的情况。
- **K3s 又重启了一次，这次从它的日志里读到了原因**：它的 SQLite 数据存储。十分钟内出现 65 行 `Slow SQL`，然后是 `fatal: Transaction commit failed`，systemd 把它重启了；演示的入口也随之中断。这发生在一次全新部署后的几分钟内，当时 Mac 正以大约 70 MB/s 的速度换页。在这种状态下，一个 gVisor 沙箱的启动要 30 到 60 多秒，而不是 3 到 5 s，十二个任务里有六个在 "sandbox" 这一步失败。栈本身没有为此改动；应用现在遇到慢的沙箱会再试一次。要提前足够久把栈拉起来，并且用一台不做别的事的 Mac。
- **大镜像第一次经冷缓存拉取时失败了**（Grafana，short read；OpenSandbox 的 `execd` 镜像，"not found"）。重试后两者都成功了。`deploy` 是幂等的：再跑一遍就行。
- **创建一个沙箱用了 24 到 50 s**，那是在拉镜像或节点繁忙的时候；节点空闲时是 5 到 6 s；更早的验证里看到的是大约 2 s。
- **Jaeger 的查询 API** 在 `/api/v3/`（以及 `/jaeger/api/`），不在 `/api/`，这是用仓库里的 values 时的情况。
- OrbStack 的内存上限保持在当前的 10 GiB 没有动。预算里的 6.5 GiB 上限是整个 OrbStack 的设置，和这台 Mac 上的其他容器共用，所以 `provision` 只报告这个值，不去修改。
