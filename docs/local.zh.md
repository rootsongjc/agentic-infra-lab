---
title: 本地部署
---

# 本地部署

在 Apple 芯片 Mac 上安装 OrbStack、Helm、带 PyYAML 的 Python 3 和 curl。保持 OrbStack 运行。首次安装需要网络和磁盘空间，以下载固定版本的工具、模型和镜像。机器相关的设置见 [env.example](../profiles/local/env.example)。

## 命令

在仓库根目录运行：

```sh
make provision PROFILE=local
make bootstrap PROFILE=local
make deploy PROFILE=local
make verify PROFILE=local
make demo PROFILE=local
```

| 命令 | 作用 |
| --- | --- |
| `provision` | 创建 OrbStack 虚拟机，默认名为 `ail-local`。 |
| `bootstrap` | 安装 K3s 和 gVisor，应用 profile 的 bootstrap 对象，在 macOS 上启动加载 Qwen3-4B 的 llama.cpp。 |
| `deploy` | 按 [Local profile](../profiles/local/profile.yaml) 应用 Chart 和清单，构建并导入演示镜像，配置部署所需的 Secret。 |
| `verify` | 检查运行条件并提交示例照片任务。 |
| `demo` | 打开网关回环入口并打印目录页地址，默认为 `http://127.0.0.1:8088/`。保持进程运行。 |
| `destroy` | 停止模型、删除虚拟机和 kubeconfig。下载缓存保留在 `.out/local/cache`，设置 `AIL_PURGE=1` 时一并清除。 |

下载版本和校验和见 [versions.yaml](../versions.yaml)。照片应用可以使用本地占位后端。若要实际编辑照片，在 `.env.local` 配置付费服务后重新部署。浏览器提交的任务和 `verify` 运行的示例都可能计费。[图像配置](../apps/demo/README.zh.md#图像步骤)

如需 Jaeger，执行 `make deploy PROFILE=local TRACING=on` 和 `make verify PROFILE=local TRACING=on`。

## 安装发布演示

基础环境通过检查后，执行 `hack/local/release-demo.sh deploy`。刷新目录，打开 `/demos/release/`。脚本首次运行时创建带就绪故障的 checkout 工作负载，重复安装时保留已有 Deployment。

基础环境的检查覆盖所有命名空间的 Pod 就绪状态，checkout 故障尚未修复时，检查可能失败。再次运行 `make verify` 前，先在演示中修复 checkout。发布诊断和修复的验证步骤见[演示操作](demo.zh.md#kubernetes-发布故障排查)。

## make verify 检查内容

脚本检查固定版本的 K3s 节点、Pod 就绪状态、Gateway 配置、经 Agentgateway 访问本地模型、MCP 认证、沙箱创建和运行时、沙箱出站策略及拒绝指标。它还会运行一个示例照片任务，并在启用 Jaeger 时验证 span。profile 中独立的检查会各自报告状态。跳过的检查会打印原因。

## 从 macOS 访问 K3s

在仓库根目录运行。如果 PATH 中没有 `kubectl`，使用 `.out/bin/` 下已下载的固定版本。

```sh
export KUBECONFIG="$PWD/.out/local/kubeconfig"
kubectl get nodes -o wide
kubectl get pods -A
kubectl get gateways,httproutes -A
kubectl get events -A --sort-by=.lastTimestamp
```

使用 `orb -m ail-local` 进入虚拟机。在虚拟机内执行 `sudo systemctl status k3s --no-pager` 和 `sudo journalctl -u k3s -n 100 -f` 查看 K3s 的服务状态及近期日志。

## 使用本地模型

在运行实验的 Mac 上打开 [llama.cpp 聊天页面](http://127.0.0.1:8080/)。OpenAI 兼容客户端的 Base URL 可设为 `http://127.0.0.1:8080/v1`，模型填 `qwen3-4b`。本地服务监听回环地址，无需 API key。在仓库根目录执行 `hack/local/llama.sh status` 可检查状态，需要时用 `hack/local/llama.sh start` 启动。

```sh
curl -fsS http://127.0.0.1:8080/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen3-4b","messages":[{"role":"user","content":"用一句话解释 TTFT。"}],"max_tokens":64}' \
  | python3 -m json.tool
```

响应中的 `usage` 提供 token 计数，`timings.prompt_ms` 是预填充耗时，`timings.predicted_per_second` 是生成速率。要查看 SSE，可用 `curl -N` 并在请求里加上 `"stream":true` 和 `"stream_options":{"include_usage":true}`。用量事件在流的末尾返回。流式客户端从发出请求到收到第一个含模型输出的事件，测得 TTFT。

要通过 Agentgateway 请求模型，使用实验 kubeconfig 在另一个终端执行以下命令，然后将上面请求的端口改为 `18080`：

```sh
kubectl -n inference port-forward svc/inference-gateway 18080:80
```

## 追踪和指标

在任一[演示页面](demo.zh.md#agent-模型用量)打开 **Agent 模型用量**，可查看逐轮数据和任务合计，关闭追踪时也能使用。Agentgateway 向 Prometheus 暴露聚合直方图，包括 `agentgateway_gen_ai_client_token_usage` 和 `agentgateway_gen_ai_server_time_to_first_token`。开启 Jaeger 后，可按 trace ID 查看模型 span 的 `gen_ai.usage.input_tokens`、`gen_ai.usage.output_tokens` 等属性。llama.cpp 的 `/metrics` 是独立端点，启动时需要传入 `--metrics`。

使用实验环境的 kubeconfig，在不同终端运行端口转发：

```sh
kubectl -n tracing port-forward svc/jaeger 16686:16686
kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80
```

部署追踪后，Jaeger 页面位于 `http://127.0.0.1:16686`。Grafana 位于 `http://127.0.0.1:3000`，安装发布演示后包含 **Release drill** 仪表盘。

演练、访问检查和实测记录见[运行手册](runbook.md)。
