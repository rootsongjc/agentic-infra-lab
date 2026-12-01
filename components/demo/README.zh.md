---
title: components/demo
source_hash: 5876b98dd52aa22b
---

不是整套栈的组件：这里是演示应用的**集群一侧**，与 [`../../apps/demo`](../../apps/demo/) 里的应用代码分开存放（[`../../docs/demo.md`](../../docs/demo.md) 第 6 节）。

[`manifests/demo-entry.yaml`](manifests/demo-entry.yaml)，命名空间 `demo`：

- 应用在 Gateway 的 `public` 监听器上的路由，这是从集群外唯一能访问到的监听器（自 2026-11-30 起只有主持人的页面访问它；按设计观众也走这里）；
- 演示第三幕在 `/api/tap` 上展示的限流（整个入口每秒 20 个请求），以及对新任务的一个常设限制；
- 一条 `NetworkPolicy`：只有网关的代理 Pod 和 Prometheus 可以连接应用。

[`manifests/demo-limits.yaml`](manifests/demo-limits.yaml)：应用的队列读取的各项限额，首先是同时运行多少个任务。Cloud：4。local profile 有自己的一份，值为 **1**（负责人的决定，2026-11-28）；如果渲染出的数字不是 profile 声明的那个，virtual test 就失败。

[`manifests/demo-app.yaml`](manifests/demo-app.yaml)：应用本身和 OpenSandbox MCP server，两者都来自 [`../../apps/demo`](../../apps/demo/) 构建出的镜像。目前只有 `local` profile 部署它；其他 profile 仍然把 Service `demo-app` 声明为 `unbuilt`，`make virtual-test` 就是靠这一点接受这个引用的。agent 的工具端点不在这里：它在内部监听器上，见 [`../agentgateway/manifests/mcp.yaml`](../agentgateway/manifests/mcp.yaml)。

状态：纸面上的配置，由 `make virtual-test` 渲染并做 schema 检查。路由和点击限流在一台一次性的本地虚拟机里应用过一次，应用用替身代替：同时发出的 120 个请求里，40 个通过，80 个得到 429（`docs/compatibility.md`，N18、N19、N23 行）。**未在真实硬件上验证**。
