---
source_hash: c3c577ccec931264
title: Agentgateway
---

# Agentgateway

[本地 Gateway](../../profiles/local/manifests/gateway.yaml)提供演示入口、内部模型与工具监听器、沙箱出站监听器。模型路由指向 Mac 上的 llama.cpp。

[照片 MCP 路由](manifests/mcp.yaml)提供沙箱和图像工具。[发布演示安装](../release-demo/manifests.yaml)为只读工具添加独立的 MCP 路由。照片和发布页面共用[演示入口](../demo/manifests/demo-entry.yaml)。

[沙箱出站](manifests/sandbox-egress.yaml)定义 HTTP 代理的检查路由和拒绝路由。[OpenSandbox NetworkPolicy](../opensandbox/manifests/sandbox-network-policy.yaml)限制直连出站。调用路径见[本地架构](../../docs/architecture.md)。
