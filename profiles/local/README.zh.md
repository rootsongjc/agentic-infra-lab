---
title: profiles/local
source_hash: 5e08aa35b9024f4d
---

**Local** 部署方案：把整套栈放在负责人的 Mac Mini 上（Apple M4，16 GB，没有 NVIDIA GPU），作为低成本的入门方式。一台 OrbStack 虚拟机里跑单节点 K3s；沙箱 Pod 运行在默认的沙箱运行时 gVisor 上，不需要嵌套虚拟化。选用 `SANDBOX_RUNTIME=kata` 时，沙箱 Pod 改为 Kata 虚拟机，节点就必须是带嵌套虚拟化的 Lima 虚拟机（[`../../docs/sandbox-options.md`](../../docs/sandbox-options.md)）。

## 和 `minimal` 的区别

- **没有 HAMi，没有 vLLM**。没有 NVIDIA GPU，也没有什么东西能老实地冒充它。
- **小模型运行在集群之外**，是一个 macOS 原生进程（基于 Metal 的 llama.cpp）；**图像编辑是外部 API**。两者都是 `inference-gateway` 的 `AgentgatewayModel` 后端（[`manifests/gateway.yaml`](manifests/gateway.yaml)）。
- **llm-d 路由到模拟器**。`sim-gateway` 前置一个 `InferencePool`，里面是两个 `llm-d-inference-sim` Pod（[`manifests/llm-d-sim.yaml`](manifests/llm-d-sim.yaml)）。EPP 的决策是真实的；token 和时延是合成的。
- **选用 Kata 时需要两处覆盖配置**，因为是在嵌套虚拟化之下（[`kata-values.yaml`](kata-values.yaml)）。
- **没有舞台摄像头**。设计里摄像头工具是 Mac 上的原生进程，由网关工具端点的本地变体（`manifests/mcp.yaml`）访问。这个工具已在 2026-11-28 取消，那个变体已在 2026-11-30 删除：本 profile 使用共用的 [`mcp.yaml`](../../components/agentgateway/manifests/mcp.yaml)，后面是两个工具 server。
- **链路追踪默认关闭**（负责人 2026-11-27 的决定）。`TRACING=on` 会安装存储更小的 Jaeger（[`jaeger-values.yaml`](jaeger-values.yaml)）和网关的追踪策略。
- **裁剪过的监控和资源 request**，为了放进 7 GiB 的虚拟机（[`monitoring-values.yaml`](monitoring-values.yaml)、[`llm-d-values.yaml`](llm-d-values.yaml)、[`opensandbox-values.yaml`](opensandbox-values.yaml)）。
- 唯一的节点带有标签 `agentic-infra-lab/gvisor=true`（选用 Kata 时是 `agentic-infra-lab/kata=true`）和 `agentic-infra-lab/node=cp-0`：它扮演 `cp-0` 的角色。

设计、内存预算，以及 Local 方案能演示和不能演示的内容：[`../../docs/deployment-options.md`](../../docs/deployment-options.md)。

## 状态

`PROFILE=local` 下的 `make provision`、`bootstrap`、`deploy`、`verify` 和 `destroy` 可用（[`../../hack/local/`](../../hack/local/)）；如何运行、观察到了什么，见 [`../../docs/local.md`](../../docs/local.md)。它们于 2026-11-28 在 Mac Mini 上运行过，这是 [`profile.yaml`](profile.yaml) 里的步骤第一次在同一台虚拟机里跑完，用的是 gVisor，并开启了链路追踪。**PowerContext 没有部署**：它没有公开发布的镜像，构建也没有试过，所以这一步被跳过。演示应用和 OpenSandbox MCP server 由 [`../../apps/demo`](../../apps/demo/README.md) 构建出的镜像部署；摄像头工具已取消，没有写，它的配置已在 2026-11-30 删除。配置了凭据时，图像编辑这一步由外部提供方完成；没有凭据时运行的是桩。可选的 Kata 没有自动化。可选设置：[`env.example`](env.example)。
