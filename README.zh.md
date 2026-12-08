---
title: Agentic Infra Lab
source_hash: 941233013a34fc8e
---

# Agentic Infra Lab

[English](README.md) · [文档站](https://agentic-infra-lab.jimmysong.io/zh/)

在一台 Apple 芯片 Mac 上跑一个 AI Agent，跟着一次照片任务看模型、网关、沙箱和工具怎样协作。**Local** 配置已在 Mac mini（Apple M4，16 GB）上运行，无需 NVIDIA GPU。

给照片换个风格，直接调用图像 API 就够了。这个实验用照片任务来演示：当 Agent 可以选择调用哪些工具时，网关放行哪些请求、工具代码在哪里执行，以及出问题后能看到什么记录。

## 用本地 Agent 排查 Kubernetes 发布

这个可选演练使用 Qwen3-4B 排查真实的就绪探针故障，确认后修复，再通过 Service 验证恢复。无需照片或图像服务凭证。

部署 Local 环境后，在仓库根目录运行：

```sh
hack/local/release-demo.sh deploy
make demo PROFILE=local
```

打开[本地演示目录](http://127.0.0.1:8088/)即可运行两个 Demo。通过 Tailscale 访问时，打开该主机的 HTTPS 域名就是目录。图片生成的路径是 `/demos/image/`，发布排障的路径是 `/demos/release/`。能访问入口的人都可以操作演示。页面默认使用英文，右上角的 **EN / 中文** 可以切换两个演示共用的语言。进入「Kubernetes 发布排障」，先点击**引入就绪探针故障**，再诊断、查看修复预览并确认。恢复标准为 **1/1 副本就绪、EndpointSlice 有就绪端点、实际 HTTP 返回 200**。也可继续诊断健康的发布。在「执行调用链」里展开工具调用，可以看到耗时和返回结果。沿时间线往下看，可以跟到沙箱验证、人工批准和服务检查。开启追踪后还会显示每次模型请求。在运行演示的 Mac 上，可通过本地 16686 端口转发打开 Jaeger。Grafana 中有 **Release drill** 仪表盘。

## 在 Mac 上试一次

需要 Apple 芯片 Mac、OrbStack、Helm、带 PyYAML 的 Python 3 和 curl。启动 OrbStack。首次搭建会下载固定版本的二进制文件、镜像和模型，需要联网并留出磁盘空间。[本地运行手册](docs/local.md)

在仓库根目录依次运行：

```sh
make provision PROFILE=local
make bootstrap PROFILE=local
make deploy PROFILE=local
make verify PROFILE=local
make demo PROFILE=local
```

打开最后一条命令打印的 **Lab demos** 地址并进入「图片生成」，保持该终端运行。验证会检查部署并跑一次样例任务。要看 Jaeger 链路，在 `deploy` 和 `verify` 两条命令上都加 `TRACING=on`。

**无图像服务凭证也能体验。** Agent、语言模型、网关和沙箱在本机运行，图片由带明确标记的本地替代步骤（stub）处理。**需要真实改图时**，在部署前配置受支持的图像服务。应用会把照片发给该服务，验证和演示任务都可能产生费用。[配置图像后端](apps/demo/README.zh.md)

默认每个任务只向 Azure 提交一次图像编辑。编辑失败且配置了阿里云百炼时，由百炼接手。

## 跟着一次任务走

1. 按 **P** 导入照片，选「登月」，按 **Enter** 开始。看任务状态逐步变化，再按 **F** 对比原图和结果。
2. 按 **B** 运行内置限流演练，查看哪些请求收到 HTTP 429。
3. 按 **D** 运行内置沙箱出口检查。检查使用生成的测试卡，显示代理拒绝和接收端收到的数量。
4. 切到 **Job**，按 **T** 放大时间线。启用追踪后可以查看网关 span。缺少 Trace 时，页面会标明显示的是应用计时。

## 各部分在哪里运行

| 位置 | 负责什么 |
| --- | --- |
| **macOS** | llama.cpp 运行 Qwen3-4B，供 Agent 决定调用哪些工具。 |
| **OrbStack 里的单节点 K3s** | Demo 应用运行 DeepSeek Harness。Agentgateway 处理入口、模型和工具流量。OpenSandbox 给每个任务提供 gVisor 沙箱。 |
| **K3s 里的观测组件** | Prometheus 采集指标，Grafana 提供查询界面，可选的 Jaeger 接收 Trace。 |
| **可选的外部图像服务** | 需要真实改图时，由 Demo 应用把照片提交给配置的服务。 |

用实验环境自己的 kubeconfig 查看实际部署和运行状态：

```sh
export KUBECONFIG="$PWD/.out/local/kubeconfig"
kubectl get nodes
kubectl get deployments,statefulsets,daemonsets,pods,services -A
kubectl get gateways,httproutes -A
kubectl get pods -n opensandbox -w
```

如果 PATH 上没有 `kubectl`，可用 `.out/bin/` 下下载好的固定版本。在开始任务前打开沙箱 Pod 的 watch，便于观察预热和回收。启用追踪后，用 `kubectl -n tracing port-forward svc/jaeger 16686:16686` 打开本机入口，再访问 `http://127.0.0.1:16686`。[部署与服务检查](docs/local.zh.md) · [请求路径](site/how-it-works.zh.md)

## 当前状态

| 能力 | 状态 |
| --- | --- |
| Local 部署 | 已在 Apple 芯片 Mac 上用 OrbStack 和 gVisor 运行。 |
| 照片任务与护栏演练 | 可在 Local 运行。没有图像服务凭证时使用本地替代步骤。 |
| llm-d 路由 | 独立连接模拟后端。照片任务使用宿主机上的真实模型。 |
| 记忆、观众上传 | 计划中。 |
| 云上配置 | 已完成设计和离线检查，尚未在两台 Vultr 服务器和一块 L40S 48 GB GPU 的目标环境验证。 |

历史彩排记录：2026 年 11 月 29 日在空闲 Mac 上用合成测试图跑了 8 个任务，耗时 17.5 至 21 秒，中位数 18.4 秒。该 Azure 配置并发发出三个相同请求，采用最先返回的结果。[彩排记录](docs/runbook.md)

## 清理

`make destroy PROFILE=local` 会停止本机模型服务并删除实验虚拟机。下载的文件会保留，便于下次搭建。

[本地运行手册](docs/local.md) · [设计](docs/design.md) · [路线图](docs/roadmap.md) · [Apache 2.0 许可证](LICENSE)
