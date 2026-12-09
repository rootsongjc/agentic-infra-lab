---
source_hash: 674bbb3e4b6f6f06
title: 组件
---

# 组件

[Local profile](../profiles/local/profile.yaml)负责应用命名空间和网关对象，安装 Agentgateway、监控、OpenSandbox 和照片应用。默认选择 gVisor，启用追踪时安装 Jaeger。独立的[发布清单](release-demo/manifests.yaml)定义 Kubernetes 发布演示。

- [网关与 MCP 路由](agentgateway/README.md)
- [OpenSandbox](opensandbox/README.md) 和 [gVisor](gvisor/README.md)
- [指标](monitoring/README.md)和[追踪](jaeger/README.md)
- [演示部署](demo/README.md)

为实验和后续部署保留的配置见[未来计划](../docs/roadmap.md)。
