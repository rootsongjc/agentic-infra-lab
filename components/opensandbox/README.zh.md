---
title: components/opensandbox
source_hash: 4d224a881bbb0b48
---

[OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) 是沙箱管理层。它按需创建沙箱，供 agent 经 MCP 运行代码。agent 经 Agentgateway 访问它的 MCP server（`opensandbox-mcp` 1.2.1，Streamable HTTP），Agentgateway 只让它调用该 server 21 个工具中的一个（[`../agentgateway/manifests/mcp.yaml`](../agentgateway/manifests/mcp.yaml)）。上游没有为 MCP server 发布镜像，所以它从演示应用的镜像运行，目前只在 `local` profile 里（[`../demo/`](../demo/)）。沙箱 Pod 用哪种容器运行时是可选择的：gVisor（默认）、Kata Containers（可选）或 runc。`values.yaml` 三者共用；`runtime-kata.yaml`、`runtime-gvisor.yaml` 和 `runtime-runc.yaml` 中正好有一个叠加在它上面，带有 server 的配置文件。不管用哪种运行时，`manifests/sandbox-network-policy.yaml` 都封闭沙箱 Pod 的网络出口，只留一个端口：Agentgateway 的 `egress` 监听器，即沙箱的 HTTP 代理，它拒绝不被允许的请求（[`../agentgateway/`](../agentgateway/)）。见 [`../../docs/sandbox-options.md`](../../docs/sandbox-options.md)。

状态：纸面上的配置。`values.yaml`（仓库内的 chart `opensandbox` 1.2.1，tag `release-1.2.1`）。它由 `make virtual-test` 渲染并做 schema 检查，**未在真实硬件上验证**；什么都没有部署。见 [`../../docs/design.md`](../../docs/design.md)。
