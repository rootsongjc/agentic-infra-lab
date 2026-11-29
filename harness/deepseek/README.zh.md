---
title: harness/deepseek
source_hash: c26921c7cd2719ea
---

[DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) 的配置：模型端点（Agentgateway）、用于沙箱内执行的 MCP server（OpenSandbox）、PowerContext 插件，以及演示任务的提示词。

上游目前只有预发布版。`versions.yaml` 固定的是 Python SDK `deepseek-harness-sdk==0.2.2rc2` 及其自带的运行时（负责人的决定，2026-11-27）：这是请求路径上实际用到的版本。它不是最新的预发布版，也**不是** PowerContext v1.6.0 文档里插件验收所针对的版本，那是 CLI `0.2.2-rc.1`，即此前固定的版本（见 [`../../docs/compatibility.md`](../../docs/compatibility.md)，G8 和 L17 行）。这个不一致已被接受，并作为风险保留。

## 位置：在集群里，通过 SDK

负责人 2026-11-27 决定。演示应用导入 Python SDK（`deepseek-harness-sdk==0.2.2rc2`），SDK 在应用的 Pod 里把自带的 `dsh` 运行时作为子进程启动，并通过 stdio 上的 JSON-RPC 驱动它。这个目录里将要放的东西：SDK 的 profile patch（模型端点指向 Agentgateway；一个 MCP server，即 Agentgateway 的 `/mcp` 端点，带一个静态密钥，后面是 agent 的三个工具；没有 shell 或文件工具；关闭会话日志上传）、PowerContext 插件的设置，以及 agent 的系统提示词。在三幕演示的设计之前，harness 配置了两个 MCP server，并直接访问它们。

**每个任务一个运行时，带该任务的 trace 上下文**（负责人对可观测性变体 V1 的决定，2026-11-27）。patch 按任务生成：模型 provider 和 MCP server 各得到一个 `traceparent` 请求头，运行时原样发送它，网关接着它往下传。请求头的值在运行时启动时就固定了，所以每个任务有它自己的运行时（`docs/compatibility.md`，P1 到 P6）。对它的验证不得不用什么，以及这对 patch 意味着什么：要用 profile `sdk`，因为接受 base URL 和请求头的 provider（`llm-pi-ai`）不在 `sdk-minimal` 里；`sdk` 给模型提供 34 个工具，其中包括 harness 自带的 shell，所以去掉它们是这份待写的 patch 的一部分（P7）。

随决定记下的注意事项，要在真实硬件上检查（[`../../docs/demo.md`](../../docs/demo.md) 第 2 节；[`../../docs/design.md`](../../docs/design.md) 的风险 R18 到 R21）：

- 运行时 `0.2.2rc2` 是从 tag `dsh-v0.2.2-rc.2` 构建的（读的是这个 tag 的文档），这一点是推断（`compatibility.md`，L31、L34）。
- PowerContext 插件只针对 CLI `0.2.2-rc.1` 验收过（G8）；没有任何依据覆盖固定的 SDK 运行时（L17）。运行之前未知。
- 运行时的启动时间和内存未知（L32）。
- SDK 的 minimal profile 包含一个有完全访问权限的 shell 工具；能否去掉未知（L33）。
- harness 不产生 trace span，也不把 trace 上下文传下去（N44），所以它的模型调用和工具调用在网关处是各自独立的 trace。
- 它能否按网关给出的名字找到它的工具，还没有运行过（N16）。

下面这一节描述的是早先的设计，那时由人在 MacBook 的终端里驱动 harness。它作为那份设计的记录保留下来。

## 访问集群

MacBook 用 `kubectl` 访问集群，使用从 K3s server 取回的 kubeconfig。管理操作经过 Kubernetes API，`minimal` profile 没有公开的 LoadBalancer 或 ingress。kubeconfig 文件已被 git 忽略，绝不能提交。

**这是假设，不是已确认的决定**：harness 通过 `kubectl port-forward` 访问 Agentgateway、PowerContext 和 OpenSandbox API，所以它的端点是 `localhost` 端口。这是从 "kubectl 访问" 推出来的，没有确认，也没有测试过。见 [`../../docs/architecture.md`](../../docs/architecture.md)。

状态：计划中。还没有配置。
