---
title: components/agentgateway
source_hash: c32ec911305a86f2
---

[Agentgateway](https://github.com/agentgateway/agentgateway) 是 AI 与 Agent 网关：单个网关，单副本。它接收 harness 发来的模型请求，并调用 llm-d EPP 来选择一个 vLLM 副本。三幕演示之后，它多了两项工作：

- **MCP 网关**。agent 的每一次工具调用都经过它（负责人的决定，2026-11-27）。[`manifests/mcp.yaml`](manifests/mcp.yaml) 声明一个 MCP 端点 `/mcp`，后面是三个工具 server，带一个静态 API key 和每个工具一条规则；local profile 有自己的变体，区别在于摄像头在哪里。
- **演示的公开入口**。[`manifests/gateway.yaml`](manifests/gateway.yaml) 有第二个监听器 `public`，只接受 `demo` 命名空间里的路由；路由及其限流在 [`../demo/`](../demo/) 里。

- **沙箱的出口代理**（负责人的决定，2026-11-27）。第三个监听器，端口 3128 上的 `egress`，沙箱 Pod 把它用作 HTTP 代理。[`manifests/sandbox-egress.yaml`](manifests/sandbox-egress.yaml) 给它一条兜底路由，由网关回答 `403`，还有一条检查路由；不转发任何流量。[`../opensandbox/`](../opensandbox/) 里沙箱的 `NetworkPolicy` 只允许沙箱访问这个端口。这不是作为参考的那场 keynote 里的出口网关角色，那个角色属于 agent-substrate，按身份识别沙箱；在这里，网关看到的是地址。

它的链路追踪由 [`../jaeger/`](../jaeger/) 里的一条策略开启。

状态：纸面上的配置。`values.yaml`（chart `agentgateway-crds` 和 `agentgateway` v1.7.0）、`manifests/gateway.yaml`、`manifests/mcp.yaml` 和 `manifests/sandbox-egress.yaml`。MCP 端点和各监听器在一次性的本地虚拟机里应用过，用的是替身工具 server；egress 监听器配合真实的 gVisor 沙箱验证过（`docs/compatibility.md` N 节和 P 节）。它由 `make virtual-test` 渲染并做 schema 检查，**未在真实硬件上验证**；什么都没有部署。见 [`../../docs/design.md`](../../docs/design.md)。
